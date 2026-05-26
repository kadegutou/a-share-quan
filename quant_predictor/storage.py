"""SQLite storage for signal logs, replacing CSV with queryable history."""

import sqlite3
import os
from datetime import date
from config import LIVE_LOG_FILE, DB_BACKEND


# ── Backend dispatch: try MySQL first, fall back to SQLite ──
if DB_BACKEND == "mysql":
    _mysql_ok = False
    try:
        from storage_mysql import test_connection, _ensure_tables
        if test_connection():
            _ensure_tables()
            import storage_mysql as _mysql
            log_signal = _mysql.log_signal
            query_history = _mysql.query_history
            log_auc = _mysql.log_auc
            get_auc_trend = _mysql.get_auc_trend
            cleanup_old_signals = _mysql.cleanup_old_signals
            cleanup_old_top50 = _mysql.cleanup_old_top50
            log_top50 = _mysql.log_top50
            query_top50 = _mysql.query_top50
            _mysql_ok = True
            print("[storage] Using MySQL backend")
    except Exception:
        pass

    if not _mysql_ok:
        print("[storage] MySQL unavailable, falling back to SQLite")

DB_PATH = "results/signals.db"


def _get_conn() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS signals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            code TEXT NOT NULL,
            name TEXT DEFAULT '',
            close REAL,
            prob REAL,
            direction TEXT,
            action TEXT,
            threshold REAL,
            regime TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now'))
        )
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_signals_date ON signals(date);
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_signals_code ON signals(code);
    """)
    conn.commit()
    return conn


def log_signal(code: str, name: str, close: float, prob: float,
               direction: str, action: str, threshold: float, regime: str = "") -> None:
    """Insert a signal record."""
    conn = _get_conn()
    today = date.today().strftime("%Y-%m-%d")
    conn.execute(
        "INSERT INTO signals (date, code, name, close, prob, direction, action, threshold, regime) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (today, code, name, close, prob, direction, action, threshold, regime),
    )
    conn.commit()
    conn.close()


def query_history(code: str | None = None, days: int = 30) -> list[dict]:
    """Query recent signals, optionally filtered by code."""
    conn = _get_conn()
    if code:
        rows = conn.execute(
            "SELECT * FROM signals WHERE code=? ORDER BY date DESC LIMIT ?",
            (code, days),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM signals ORDER BY date DESC LIMIT ?",
            (days,),
        ).fetchall()
    conn.close()

    cols = ["id", "date", "code", "name", "close", "prob", "direction", "action", "threshold", "regime", "created_at"]
    return [dict(zip(cols, r)) for r in rows]


def get_stats(code: str | None = None, days: int = 60) -> dict:
    """Get aggregate stats: total signals, accuracy, etc."""
    conn = _get_conn()
    conditions = []
    if code:
        conditions.append(f"code='{code}'")
    if days > 0:
        conditions.append(f"date >= date('now', '-{days} days')")
    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

    total = conn.execute(f"SELECT COUNT(*) FROM signals {where}").fetchone()[0]
    buys = conn.execute(
        f"SELECT COUNT(*) FROM signals {where} {'AND' if conditions else 'WHERE'} action LIKE '%买入%'"
    ).fetchone()[0]
    conn.close()

    return {"total_signals": total, "buy_signals": buys, "hold_signals": total - buys}


# ── Migration: import existing CSV ──

# ── Model AUC tracking ──

def log_auc(code: str, auc: float, n_train: int, n_test: int) -> None:
    """Record a model AUC measurement."""
    conn = _get_conn()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS auc_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            code TEXT NOT NULL,
            auc REAL NOT NULL,
            n_train INTEGER,
            n_test INTEGER,
            created_at TEXT DEFAULT (datetime('now'))
        )
    """)
    conn.commit()
    today = __import__('datetime').date.today().strftime("%Y-%m-%d")
    conn.execute(
        "INSERT INTO auc_history (date, code, auc, n_train, n_test) VALUES (?,?,?,?,?)",
        (today, code, auc, n_train, n_test),
    )
    conn.commit()
    conn.close()


def get_auc_trend(code: str | None = None, days: int = 90) -> list[dict]:
    """Query AUC history, optionally filtered by code."""
    conn = _get_conn()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS auc_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL, code TEXT NOT NULL, auc REAL NOT NULL,
            n_train INTEGER, n_test INTEGER, created_at TEXT DEFAULT (datetime('now'))
        )
    """)
    conn.commit()
    if code:
        rows = conn.execute(
            "SELECT date, code, auc, n_train, n_test FROM auc_history WHERE code=? AND date >= date('now', ?) ORDER BY date",
            (code, f"-{days} days"),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT date, code, auc, n_train, n_test FROM auc_history WHERE date >= date('now', ?) ORDER BY date, code",
            (f"-{days} days",),
        ).fetchall()
    conn.close()
    return [{"date": r[0], "code": r[1], "auc": r[2], "n_train": r[3], "n_test": r[4]} for r in rows]


def migrate_csv_to_db() -> int:
    """Import existing signal_log.csv into SQLite. Returns number of rows imported."""
    import pandas as pd
    try:
        df = pd.read_csv(LIVE_LOG_FILE)
        if df.empty:
            return 0
    except (FileNotFoundError, pd.errors.EmptyDataError):
        return 0

    conn = _get_conn()
    count = 0
    for _, row in df.iterrows():
        try:
            conn.execute(
                "INSERT OR IGNORE INTO signals (date, code, close, prob, direction, action) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (str(row.get("date", "")), str(row.get("code", "")),
                 float(row.get("close", 0)), float(row.get("prob", 0)),
                 str(row.get("direction", "")), str(row.get("action", ""))),
            )
            count += 1
        except Exception:
            pass
    conn.commit()
    conn.close()
    return count
