"""Background scheduler: run daily signal generation at market close (15:30 CST).

Usage:
    python scheduler.py           # standalone, runs once now + daily at 15:30
    python scheduler.py --once    # run once and exit

Can also be imported by api.py to run alongside the FastAPI server.
"""

import sys
import time
import threading
from datetime import datetime, timedelta


def _time_until(target_hour: int = 15, target_min: int = 30) -> float:
    """Seconds until next occurrence of target_hour:target_min."""
    now = datetime.now()
    target = now.replace(hour=target_hour, minute=target_min, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return (target - now).total_seconds()


def run_daily_job() -> None:
    """Generate signals for all watch-list stocks and log to SQLite + advice log."""
    now = datetime.now()
    log_path = f"results/daily_advice_{now.strftime('%Y%m%d')}.txt"
    print(f"\n[Scheduler] Running daily signal job at {now.strftime('%H:%M')} ...")

    report_lines = [
        f"A股量化预测 - 每日交易建议",
        f"生成时间: {now.strftime('%Y-%m-%d %H:%M:%S')}",
        "=" * 60,
        "",
    ]

    # Weekly retrain on Saturday
    if datetime.now().weekday() == 5:  # Saturday
        try:
            from auto_retrain import retrain_stock
            from config import LIVE_WATCH_LIST
            print("[Scheduler] Saturday: running model retraining...")
            for code in LIVE_WATCH_LIST:
                try:
                    r = retrain_stock(code)
                    if "auc" in r:
                        print(f"  [{code}] AUC={r['auc']:.4f}")
                except Exception as e:
                    print(f"  [{code}] retrain error: {e}")
        except Exception as e:
            print(f"[Scheduler] Retrain failed: {e}")

    try:
        from live_signal import generate_signal
        from config import LIVE_WATCH_LIST
        from trading_advice import format_advice_report

        for code in LIVE_WATCH_LIST:
            try:
                s = generate_signal(code, do_notify=False)
                if "error" in s:
                    print(f"  [{code}] {s['error']}")
                    report_lines.append(f"[{code}] ERROR: {s['error']}\n")
                else:
                    print(f"  [{code}] prob={s['prob']:.4f}  {s['action']}")
                    if "advice" in s:
                        report_lines.append(format_advice_report(s["advice"]))
            except Exception as e:
                print(f"  [{code}] ERROR: {e}")
                report_lines.append(f"[{code}] ERROR: {e}\n")

        # ── Daily Top 50 scan (batched quick + full model prediction) ──
        try:
            from stock_scanner import scan_stocks
            from config import STOCK_UNIVERSE
            from storage import log_top50
            all_codes = list(STOCK_UNIVERSE)
            print(f"[Scheduler] Pass 1/2: batched quick scan {len(all_codes)} stocks...")
            all_scored = []
            batch_size = 100
            for b in range(0, len(all_codes), batch_size):
                batch = all_codes[b:b + batch_size]
                df_b = scan_stocks(batch, mode="quick", n_display=batch_size, max_workers=6)
                all_scored.append(df_b)
                print(f"  Batch {b // batch_size + 1} done ({min(b + batch_size, len(all_codes))}/{len(all_codes)})")
            import pandas as pd
            df_all = pd.concat(all_scored, ignore_index=True)
            df_all = df_all.sort_values("score", ascending=False).reset_index(drop=True)
            # Save quick top50 (technical scores only)
            quick_rows = []
            for i, (_, row) in enumerate(df_all.head(50).iterrows()):
                quick_rows.append({
                    "rank": i + 1, "code": row.get("code", ""), "name": row.get("name", ""),
                    "score": float(row.get("score", 0)), "direction": row.get("direction", ""),
                    "close": float(row.get("close", 0)), "rsi": float(row.get("rsi", 0)),
                    "vs_ma20_pct": float(row.get("vs_ma20_pct", 0)), "vol_ratio": float(row.get("vol_ratio", 0)),
                    "prob": None, "action": "", "mode": "quick",
                })
            log_top50(quick_rows)
            print(f"[Scheduler] Quick Top50 saved ({len(quick_rows)} stocks)")
            # Pass 2: full model scan ALL stocks, rank by model prob (independent of quick)
            print(f"[Scheduler] Pass 2/2: full model prediction on all {len(all_codes)} stocks...")
            df = scan_stocks(all_codes, mode="full", n_display=50, max_workers=6, pure_model=True)
            full_rows = []
            for i, (_, row) in enumerate(df.iterrows()):
                full_rows.append({
                    "rank": i + 1, "code": row.get("code", ""), "name": row.get("name", ""),
                    "score": float(row.get("score", 0)), "direction": row.get("direction", ""),
                    "close": float(row.get("close", 0)), "rsi": float(row.get("rsi", 0)),
                    "vs_ma20_pct": float(row.get("vs_ma20_pct", 0)), "vol_ratio": float(row.get("vol_ratio", 0)),
                    "prob": float(row.get("prob", 0)) if row.get("prob") is not None else None,
                    "action": row.get("action", ""), "mode": "full",
                    "pred_return": float(row.get("pred_return", 0)) if row.get("pred_return") is not None else None,
                })
            log_top50(full_rows)
            report_lines.append(f"\n🏆 今日Top50已保存 (技术面{len(quick_rows)}只 + 模型预测{len(full_rows)}只)")
            report_lines.append(f"   模型最看好前5: {', '.join(r['code'] for r in full_rows[:5])}")
        except Exception as e:
            print(f"[Scheduler] Top50 scan failed: {e}")

        report_lines.append(f"\n{'=' * 60}")
        report_lines.append("⚠ 以上建议仅供参考，不构成投资建议。")

        # Write to log file
        import os
        os.makedirs("results", exist_ok=True)
        with open(log_path, "w", encoding="utf-8") as f:
            f.write("\n".join(report_lines))
        print(f"[Scheduler] Advice report saved to {log_path}")

    except Exception as e:
        print(f"[Scheduler] Job failed: {e}")

    print(f"[Scheduler] Job complete at {datetime.now().strftime('%H:%M')}")


def start_scheduler(run_immediately: bool = True) -> threading.Thread:
    """Start a background thread that runs daily at 15:30 CST.

    Returns the thread object (daemon=True, so it exits with the main process).
    """
    def _loop():
        if run_immediately:
            run_daily_job()

        while True:
            wait = _time_until(15, 30)
            print(f"[Scheduler] Next job in {wait / 3600:.1f} hours "
                  f"(at {(datetime.now() + timedelta(seconds=wait)).strftime('%Y-%m-%d %H:%M')})")
            time.sleep(wait)
            run_daily_job()

    t = threading.Thread(target=_loop, daemon=True, name="quant-scheduler")
    t.start()
    return t


if __name__ == "__main__":
    if "--once" in sys.argv:
        run_daily_job()
    else:
        print("[Scheduler] Starting daily signal scheduler (15:30 CST)")
        t = start_scheduler(run_immediately=False)
        try:
            while t.is_alive():
                t.join(60)
        except KeyboardInterrupt:
            print("\n[Scheduler] Stopped.")
