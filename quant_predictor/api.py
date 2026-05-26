"""FastAPI backend: wraps the quant pipeline as REST endpoints for the React frontend.

Usage: uvicorn api:app --host 0.0.0.0 --port 8000 --reload
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd
from datetime import date
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from config import (
    STOCK_CODE, START_DATE, TEST_SIZE, RANDOM_STATE, CACHE_DIR,
    PROB_THRESHOLD, INITIAL_CAPITAL, get_stock_name, STOCK_UNIVERSE,
)
from data_fetcher import fetch_stock_data, fetch_index_data
from features import generate_features
from model import train_model, predict_proba
from backtest import run_backtest
from evaluator import calculate_metrics
from storage import query_history, get_stats as db_stats
from trading_advice import generate_advice
from portfolio_manager import analyze_portfolio
from auto_retrain import check_health as model_health
from storage import get_auc_trend

app = FastAPI(title="A股量化预测 API", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.on_event("startup")
def startup_scheduler():
    """Start daily signal scheduler in background + cleanup old records."""
    try:
        from storage import cleanup_old_signals, cleanup_old_top50
        from config import SIGNAL_RETENTION_DAYS
        cleanup_old_signals(SIGNAL_RETENTION_DAYS)
        cleanup_old_top50(SIGNAL_RETENTION_DAYS)
    except Exception as e:
        print(f"[API] Cleanup skipped: {e}")

    try:
        from scheduler import start_scheduler
        start_scheduler(run_immediately=False)
        print("[API] Background scheduler started (daily at 15:30)")
    except Exception as e:
        print(f"[API] Scheduler not started: {e}")


# ═══════════════════════════════════════════════════
#  Schemas
# ═══════════════════════════════════════════════════

class AnalyzeRequest(BaseModel):
    code: str = "000001"
    start_date: str = "20150101"
    end_date: str = date.today().strftime("%Y%m%d")
    threshold: float = 0.55
    do_universe: bool = True
    do_optimize: bool = False
    extra_codes: str = ""  # comma-separated additional stock codes for training


class HoldingItem(BaseModel):
    code: str
    shares: int
    avg_cost: float


class PortfolioRequest(BaseModel):
    cash: float
    holdings: list[HoldingItem] = []
    watch_codes: list[str] = []


# ═══════════════════════════════════════════════════
#  Endpoints
# ═══════════════════════════════════════════════════

@app.get("/api/version")
def version():
    """System version and key metrics summary."""
    from config import MODEL_TYPE, STOCK_UNIVERSE
    return {
        "version": "2.0",
        "model": MODEL_TYPE,
        "features": 37,
        "universe_size": len(STOCK_UNIVERSE),
        "calibration": "isotonic",
        "frontend": "React + Vite",
        "storage": "SQLite",
    }


@app.get("/api/health")
def health():
    """Quick CSI 300 health check."""
    try:
        ed = date.today().strftime("%Y%m%d")
        idx = fetch_index_data(START_DATE, ed, cache_dir=CACHE_DIR)
        if idx.empty or len(idx) < 60:
            return {"status": "unknown", "message": "Index data unavailable"}
        close = idx["close"].values
        ma20 = float(np.mean(close[-20:]))
        ma60 = float(np.mean(close[-60:]))
        current = float(close[-1])
        vs_ma20 = round((current / ma20 - 1) * 100, 2)
        vs_ma60 = round((current / ma60 - 1) * 100, 2)
        label = "healthy" if vs_ma20 > 2 else ("weak" if vs_ma20 < -2 else "neutral")
        return {
            "status": label,
            "index_close": current,
            "vs_ma20_pct": vs_ma20,
            "vs_ma60_pct": vs_ma60,
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.get("/api/scan")
def scan_stocks_api(mode: str = "quick", n: int = 10):
    """Trend scan for stock recommendations."""
    from stock_scanner import scan_stocks
    try:
        df = scan_stocks(None, mode=mode, n_display=n)
        results = []
        for _, row in df.iterrows():
            c = row.get("code", "")
            results.append({
                "code": c,
                "name": get_stock_name(c),
                "score": float(row.get("score", 0)),
                "direction": row.get("direction", ""),
                "close": float(row.get("close", 0)),
                "rsi": float(row.get("rsi", 0)),
                "vs_ma20_pct": float(row.get("vs_ma20_pct", 0)),
                "vol_ratio": float(row.get("vol_ratio", 0)),
            })
        return {"status": "ok", "data": results}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.get("/api/signals")
def signals_api(codes: str = "000001"):
    """Latest prediction signals for given stock codes."""
    from live_signal import generate_signal
    results = []
    for code in codes.split(","):
        code = code.strip()
        try:
            s = generate_signal(code, do_notify=False)
            s["name"] = get_stock_name(code)
            # s already contains "advice" from generate_signal
            # Clean up for JSON (remove raw data fields if present)
            results.append({k: v for k, v in s.items() if not k.startswith("_")})
        except Exception as e:
            results.append({"code": code.strip(), "error": str(e)})
        except Exception as e:
            results.append({"code": code, "error": str(e)})
    return {"status": "ok", "data": results}


@app.post("/api/analyze")
def analyze(req: AnalyzeRequest):
    """Full analysis pipeline for a single stock."""
    try:
        import config as cfg
        cfg.PROB_THRESHOLD = req.threshold

        # Apply extra_codes for training
        extra_list = [c.strip() for c in req.extra_codes.split(",") if c.strip()] if req.extra_codes else []
        df_raw = fetch_stock_data(req.code, req.start_date, req.end_date, cache_dir=CACHE_DIR)
        idx_raw = fetch_index_data(req.start_date, req.end_date, cache_dir=CACHE_DIR)
        df_feat = generate_features(df_raw, idx_raw)

        if len(df_feat) < 200:
            return {"status": "error", "message": f"仅 {len(df_feat)} 行有效数据，需 ≥200"}

        target_col = "target"
        feature_cols = [c for c in df_feat.columns if c != target_col]
        X_all = df_feat[feature_cols].values
        y_all = df_feat[target_col].values

        split_idx = int(len(y_all) * (1 - TEST_SIZE))
        split_idx = max(50, min(split_idx, len(y_all) - 50))
        X_train, X_test = X_all[:split_idx], X_all[split_idx:]
        y_train, y_test = y_all[:split_idx], y_all[split_idx:]

        # Multi-stock sector training
        if req.do_universe:
            from config import get_sector_peers
            train_parts_X, train_parts_y = [X_train], [y_train]
            peer_codes = list(set(get_sector_peers(req.code) + extra_list))
            for sc in peer_codes:
                try:
                    df_r2 = fetch_stock_data(sc, req.start_date, req.end_date, cache_dir=CACHE_DIR)
                    idx_r2 = fetch_index_data(req.start_date, req.end_date, cache_dir=CACHE_DIR)
                    df_f2 = generate_features(df_r2, idx_r2)
                    X_u = df_f2[feature_cols].values
                    y_u = df_f2[target_col].values
                    s_idx = int(len(y_u) * (1 - TEST_SIZE))
                    s_idx = max(100, min(s_idx, len(y_u) - 50))
                    if len(y_u[:s_idx]) > 100:
                        train_parts_X.append(X_u[:s_idx])
                        train_parts_y.append(y_u[:s_idx])
                except Exception:
                    pass
            X_train = np.concatenate(train_parts_X)
            y_train = np.concatenate(train_parts_y)

        np.random.seed(RANDOM_STATE)
        model = train_model(X_train, y_train, X_test, y_test)
        probs = predict_proba(model, X_test)

        from sklearn.metrics import roc_auc_score
        test_auc = float(roc_auc_score(y_test, probs))

        # Backtest
        df_feat_test = df_feat.iloc[split_idx:]
        bt_dates = df_raw["date"].iloc[df_feat_test.index].values
        _ti = df_feat_test.index
        df_bt = pd.DataFrame({
            "open": df_raw["open"].iloc[_ti].values,
            "high": df_raw["high"].iloc[_ti].values,
            "low": df_raw["low"].iloc[_ti].values,
            "close": df_raw["close"].iloc[_ti].values,
        }, index=pd.to_datetime(bt_dates))
        bt_result = run_backtest(df_bt, probs)
        metrics = calculate_metrics(bt_result)

        # Forward prediction (larger validation set for robust calibration)
        np.random.seed(RANDOM_STATE)
        vsz = max(200, min(300, len(X_all) // 5))
        model_full = train_model(X_all[:-vsz], y_all[:-vsz], X_all[-vsz:], y_all[-vsz:])
        forward_prob = float(predict_proba(model_full, X_all[-1:])[0])

        # Feature importance
        importance = getattr(model, "feature_importances_", None)
        imp_list = []
        if importance is not None:
            imp_df = pd.DataFrame({"feature": feature_cols, "importance": importance})
            imp_df = imp_df.sort_values("importance", ascending=False).head(15)
            imp_list = [{"feature": r["feature"], "importance": float(r["importance"])}
                        for _, r in imp_df.iterrows()]

        # Trading advice
        advice = generate_advice(req.code, float(df_raw["close"].iloc[-1]), forward_prob, df_raw)

        last_close = float(df_raw["close"].iloc[-1])
        last_date = str(df_raw["date"].iloc[-1])

        # Capital curve (sampled for chart)
        cap_curve = [
            {"date": str(d), "strategy": float(bt_result["strategy_capital"].loc[d]),
             "buy_hold": float(bt_result["buy_hold_capital"].loc[d])}
            for d in bt_result.index[::max(1, len(bt_result) // 200)]
        ]

        return {
            "status": "ok",
            "code": req.code,
            "name": get_stock_name(req.code),
            "last_date": last_date,
            "last_close": last_close,
            "forward_prob": round(forward_prob, 4),
            "advice": advice,
            "test_auc": round(test_auc, 4),
            "n_features": len(feature_cols),
            "n_rows": len(df_feat),
            "metrics": {k: v for k, v in metrics.items()},
            "feature_importance": imp_list,
            "capital_curve": cap_curve,
        }

    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"status": "error", "message": str(e)}


@app.get("/api/status")
def status_api():
    """System status check: dependencies, cache, database."""
    import os
    checks = {}

    # Database
    try:
        from storage import get_stats
        s = get_stats(days=0)
        checks["database"] = f"OK ({s['total_signals']} records)"
    except Exception as e:
        checks["database"] = f"ERROR: {e}"

    # Cache
    try:
        cache_dir = os.path.join(os.path.dirname(__file__), "cache")
        if os.path.isdir(cache_dir):
            csv_count = len([f for f in os.listdir(cache_dir) if f.endswith(".csv")])
            checks["cache"] = f"OK ({csv_count} files)"
        else:
            checks["cache"] = "no cache dir"
    except Exception as e:
        checks["cache"] = f"ERROR: {e}"

    # Dependencies
    deps = {}
    for pkg in ["numpy", "pandas", "sklearn", "xgboost", "lightgbm", "akshare"]:
        try:
            __import__(pkg)
            deps[pkg] = "OK"
        except ImportError:
            deps[pkg] = "MISSING"
    checks["dependencies"] = deps

    return {"status": "ok", "checks": checks}


@app.post("/api/portfolio-advice")
def portfolio_advice_api(req: PortfolioRequest):
    """Generate trade advice based on user's actual holdings."""
    try:
        holdings_dict = [{"code": h.code, "shares": h.shares, "avg_cost": h.avg_cost} for h in req.holdings]
        result = analyze_portfolio(req.cash, holdings_dict, req.watch_codes if req.watch_codes else None)
        return {"status": "ok", **result}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"status": "error", "message": str(e)}


@app.get("/api/history")
def history_api(code: str = "", days: int = 30):
    """Query historical signals."""
    try:
        c = code if code else None
        data = query_history(code=c, days=days)
        stats = db_stats(code=c, days=days)
        return {"status": "ok", "data": data, "stats": stats}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.get("/api/compare")
def compare_api(codes: str = "000001,600519", mode: str = "quick"):
    """Side-by-side comparison of key metrics for multiple stocks."""
    from stock_scanner import scan_stocks
    stock_list = [c.strip() for c in codes.split(",") if c.strip()]
    try:
        df = scan_stocks(stock_list, mode=mode, n_display=len(stock_list), max_workers=len(stock_list))
        results = []
        for _, row in df.iterrows():
            c = row.get("code", "")
            results.append({
                "code": c, "name": get_stock_name(c),
                "score": float(row.get("score", 0)),
                "direction": row.get("direction", ""),
                "close": float(row.get("close", 0)),
                "rsi": float(row.get("rsi", 0)),
                "atr_pct": float(row.get("atr_pct", 0)),
                "vs_ma20_pct": float(row.get("vs_ma20_pct", 0)),
                "vol_ratio": float(row.get("vol_ratio", 0)),
                "trend_score": float(row.get("trend_score", 0)),
                "momentum_score": float(row.get("momentum_score", 0)),
            })
        return {"status": "ok", "data": results}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.get("/api/model-health")
def model_health_api(code: str = "000001", days: int = 90):
    """Check model AUC trend and health status."""
    try:
        health = model_health(code, days=days)
        trend = get_auc_trend(code, days=days)
        return {"status": "ok", "health": health, "trend": trend}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.get("/api/dashboard")
def dashboard_api(mode: str = "full"):
    """Multi-stock overview for the dashboard page. Uses cached Top50 if available.

    Args:
        mode: 'quick' for technical scores, 'full' for model predictions (default)
    """
    try:
        from storage import query_top50
        top = query_top50(mode=mode)
        if top and len(top) >= 10:
            return {"status": "ok", "data": top[:20]}
    except Exception:
        pass

    # Fallback: quick scan of a small subset
    from stock_scanner import scan_stocks
    try:
        subset = list(STOCK_UNIVERSE)[:50]  # only scan 50 stocks as fallback
        df = scan_stocks(subset, mode="quick", n_display=20)
        results = []
        for _, row in df.iterrows():
            c = row.get("code", "")
            results.append({
                "code": c,
                "name": get_stock_name(c),
                "score": float(row.get("score", 0)),
                "direction": row.get("direction", ""),
                "close": float(row.get("close", 0)),
                "rsi": float(row.get("rsi", 0)),
                "vs_ma20_pct": float(row.get("vs_ma20_pct", 0)),
            })
        return {"status": "ok", "data": results}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.get("/api/top50")
def top50_api(date: str = "", mode: str = ""):
    """Return today's top 50 stocks (or specify date).

    Args:
        date: query date (default today)
        mode: 'quick' for technical scores, 'full' for model predictions, '' for all
    """
    try:
        from storage import query_top50
        data = query_top50(date if date else "", mode=mode)
        return {"status": "ok", "data": data}
    except Exception as e:
        return {"status": "error", "message": str(e)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
