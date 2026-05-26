"""MySQL storage backend — same interface as storage.py, but goes to MySQL.

Use Navicat to browse: connect to localhost:3306, database=quant_pred
"""

import sys
from datetime import date, datetime

try:
    import pymysql
    pymysql.install_as_MySQLdb()
except ImportError:
    pymysql = None

from config import (
    MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DATABASE,
)


def _get_conn():
    """Get MySQL connection (auto-create DB if needed)."""
    if pymysql is None:
        raise ImportError("pymysql not installed. Run: pip install pymysql")

    # First connect without DB to create it
    try:
        conn = pymysql.connect(
            host=MYSQL_HOST, port=MYSQL_PORT,
            user=MYSQL_USER, password=MYSQL_PASSWORD,
            charset="utf8mb4",
        )
        with conn.cursor() as cur:
            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{MYSQL_DATABASE}` "
                        f"CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[MySQL] Warning: Could not create database: {e}")

    conn = pymysql.connect(
        host=MYSQL_HOST, port=MYSQL_PORT,
        user=MYSQL_USER, password=MYSQL_PASSWORD,
        database=MYSQL_DATABASE, charset="utf8mb4",
    )
    return conn


def _ensure_tables():
    """Create all tables if they don't exist."""
    conn = _get_conn()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS signals (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            date DATE NOT NULL,
            code VARCHAR(10) NOT NULL,
            name VARCHAR(50) DEFAULT '',
            close DECIMAL(10,2),
            prob DECIMAL(8,6),
            direction VARCHAR(10),
            action VARCHAR(20),
            threshold DECIMAL(6,4),
            regime VARCHAR(20) DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_signals_date (date),
            INDEX idx_signals_code (code),
            INDEX idx_signals_date_code (date, code)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS trades (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            date DATE NOT NULL,
            code VARCHAR(10) NOT NULL,
            action VARCHAR(10) NOT NULL,
            shares INT NOT NULL,
            price DECIMAL(10,2) NOT NULL,
            amount DECIMAL(14,2) NOT NULL,
            note VARCHAR(200) DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_trades_date (date),
            INDEX idx_trades_code (code)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS top50 (
            id INT AUTO_INCREMENT PRIMARY KEY,
            date DATE NOT NULL,
            `rank` INT NOT NULL,
            code VARCHAR(10),
            name VARCHAR(50),
            score FLOAT,
            direction VARCHAR(20),
            close FLOAT,
            rsi FLOAT,
            vs_ma20_pct FLOAT,
            vol_ratio FLOAT,
            prob FLOAT DEFAULT NULL,
            action VARCHAR(20) DEFAULT '',
            mode VARCHAR(10) DEFAULT 'quick',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_top50_date (date),
            INDEX idx_top50_rank (`rank`)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)
    # Add new columns to existing table (safe to fail if already exist)
    for col, col_def in [("prob", "FLOAT DEFAULT NULL"), ("action", "VARCHAR(20) DEFAULT ''"), ("mode", "VARCHAR(10) DEFAULT 'quick'"), ("pred_return", "FLOAT DEFAULT NULL")]:
        try:
            cur.execute(f"ALTER TABLE top50 ADD COLUMN {col} {col_def}")
        except Exception:
            pass

    cur.execute("""
        CREATE TABLE IF NOT EXISTS auc_history (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            date DATE NOT NULL,
            code VARCHAR(10) NOT NULL,
            auc DECIMAL(6,4) NOT NULL,
            n_train INT,
            n_test INT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_auc_date (date),
            INDEX idx_auc_code (code)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)

    conn.commit()
    conn.close()


# ═══════════════════════════════════════════════════
#  Signals
# ═══════════════════════════════════════════════════

def log_signal(code, name, close, prob, direction, action, threshold, regime=""):
    conn = _get_conn()
    today = date.today().strftime("%Y-%m-%d")
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO signals (date, code, name, close, prob, direction, action, threshold, regime) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (today, code, name, close, prob, direction, action, threshold, regime),
        )
    conn.commit()
    conn.close()


def query_history(code=None, days=30):
    conn = _get_conn()
    with conn.cursor() as cur:
        if code:
            cur.execute(
                "SELECT date, code, name, close, prob, direction, action, threshold, regime "
                "FROM signals WHERE code=%s ORDER BY date DESC LIMIT %s",
                (code, days),
            )
        else:
            cur.execute(
                "SELECT date, code, name, close, prob, direction, action, threshold, regime "
                "FROM signals ORDER BY date DESC LIMIT %s",
                (days,),
            )
        rows = cur.fetchall()
    conn.close()
    cols = ["date", "code", "name", "close", "prob", "direction", "action", "threshold", "regime"]
    return [dict(zip(cols, [str(v) if isinstance(v, date) else v for v in r])) for r in rows]


# ═══════════════════════════════════════════════════
#  Trades
# ═══════════════════════════════════════════════════

def log_trade(action, code, shares, price, note=""):
    conn = _get_conn()
    today = date.today().strftime("%Y-%m-%d")
    amount = shares * price
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO trades (date, code, action, shares, price, amount, note) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s)",
            (today, code, action, shares, price, amount, note),
        )
    conn.commit()
    conn.close()


def query_trades(days=30):
    conn = _get_conn()
    with conn.cursor() as cur:
        cur.execute(
            "SELECT date, code, action, shares, price, amount, note "
            "FROM trades ORDER BY date DESC LIMIT %s",
            (days * 10,),
        )
        rows = cur.fetchall()
    conn.close()
    cols = ["date", "code", "action", "shares", "price", "amount", "note"]
    return [dict(zip(cols, [str(v) if isinstance(v, date) else v for v in r])) for r in rows]


def trade_stats():
    conn = _get_conn()
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM trades")
        total = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM trades WHERE action='buy'")
        buys = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM trades WHERE action='sell'")
        sells = cur.fetchone()[0]
        cur.execute("SELECT COALESCE(SUM(amount),0) FROM trades WHERE action='buy'")
        buy_amt = cur.fetchone()[0]
        cur.execute("SELECT COALESCE(SUM(amount),0) FROM trades WHERE action='sell'")
        sell_amt = cur.fetchone()[0]
    conn.close()
    return {
        "total": total, "buys": buys, "sells": sells,
        "buy_amount": float(buy_amt), "sell_amount": float(sell_amt),
        "net": float(sell_amt) - float(buy_amt),
    }


# ═══════════════════════════════════════════════════
#  AUC tracking
# ═══════════════════════════════════════════════════

def log_auc(code, auc, n_train, n_test):
    conn = _get_conn()
    today = date.today().strftime("%Y-%m-%d")
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO auc_history (date, code, auc, n_train, n_test) VALUES (%s,%s,%s,%s,%s)",
            (today, code, auc, n_train, n_test),
        )
    conn.commit()
    conn.close()


def get_auc_trend(code=None, days=90):
    conn = _get_conn()
    with conn.cursor() as cur:
        if code:
            cur.execute(
                "SELECT date, code, auc, n_train, n_test FROM auc_history "
                "WHERE code=%s AND date >= DATE_SUB(NOW(), INTERVAL %s DAY) ORDER BY date",
                (code, days),
            )
        else:
            cur.execute(
                "SELECT date, code, auc, n_train, n_test FROM auc_history "
                "WHERE date >= DATE_SUB(NOW(), INTERVAL %s DAY) ORDER BY date, code",
                (days,),
            )
        rows = cur.fetchall()
    conn.close()
    return [{"date": str(r[0]), "code": r[1], "auc": float(r[2]), "n_train": r[3], "n_test": r[4]} for r in rows]


# ═══════════════════════════════════════════════════
#  Init on import
# ═══════════════════════════════════════════════════

def test_connection():
    """Test MySQL connection, print status."""
    try:
        conn = _get_conn()
        conn.ping()
        conn.close()
        print(f"[MySQL] Connected: {MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DATABASE}")
        _ensure_tables()
        return True
    except Exception as e:
        print(f"[MySQL] Connection failed: {e}")
        return False


def cleanup_old_signals(retention_days=90):
    """Delete signal records older than retention_days."""
    conn = _get_conn()
    with conn.cursor() as cur:
        cur.execute(
            "DELETE FROM signals WHERE date < DATE_SUB(NOW(), INTERVAL %s DAY)",
            (retention_days,),
        )
        deleted = cur.rowcount
    conn.commit()
    conn.close()
    if deleted:
        print(f"[MySQL] Cleaned {deleted} old signal records (>{retention_days}d)")
    return deleted


# ═══════════════════════════════════════════════════
#  Daily Top 50
# ═══════════════════════════════════════════════════

def log_top50(rows: list[dict]):
    """Replace today's top-50 with fresh results."""
    import math
    conn = _get_conn()
    today = date.today().strftime("%Y-%m-%d")
    with conn.cursor() as cur:
        # Only delete records of the same mode, so quick and full can coexist
        first_mode = rows[0].get("mode", "quick") if rows else "quick"
        cur.execute("DELETE FROM top50 WHERE date = %s AND mode = %s", (today, first_mode))
        for r in rows:
            # Sanitize all float values: NaN → None for MySQL compatibility
            r = dict(r)
            for k in list(r.keys()):
                v = r[k]
                if isinstance(v, float) and math.isnan(v):
                    r[k] = None
            prob = r.get("prob")
            cur.execute(
                "INSERT INTO top50 (date, `rank`, code, name, score, direction, close, rsi, vs_ma20_pct, vol_ratio, prob, action, mode, pred_return) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (today, r["rank"], r["code"], r["name"], r.get("score", 0),
                 r.get("direction", ""), r.get("close", 0),
                 r.get("rsi", 0), r.get("vs_ma20_pct", 0), r.get("vol_ratio", 0),
                 r.get("prob"), r.get("action", ""), r.get("mode", "quick"),
                 r.get("pred_return")),
            )
    conn.commit()
    conn.close()
    print(f"[MySQL] Top50 saved: {len(rows)} stocks for {today}")


def query_top50(date_str: str = "", mode: str = ""):
    """Query top-50 for a given date (default today), optionally filtered by mode (quick/full)."""
    conn = _get_conn()
    target = date_str or date.today().strftime("%Y-%m-%d")
    with conn.cursor() as cur:
        if mode:
            cur.execute(
                "SELECT date, rank, code, name, score, direction, close, rsi, vs_ma20_pct, vol_ratio, prob, action, mode, pred_return "
                "FROM top50 WHERE date = %s AND mode = %s ORDER BY `rank`",
                (target, mode),
            )
        else:
            cur.execute(
                "SELECT date, rank, code, name, score, direction, close, rsi, vs_ma20_pct, vol_ratio, prob, action, mode, pred_return "
                "FROM top50 WHERE date = %s ORDER BY `rank`",
                (target,),
            )
        rows = cur.fetchall()
    conn.close()
    return [{"date": str(r[0]), "rank": r[1], "code": r[2], "name": r[3],
             "score": r[4], "direction": r[5], "close": float(r[6] or 0),
             "rsi": float(r[7] or 0), "vs_ma20_pct": float(r[8] or 0),
             "vol_ratio": float(r[9] or 0), "prob": float(r[10]) if r[10] else None,
             "action": r[11] or "", "mode": r[12] or "quick",
             "pred_return": float(r[13]) if r[13] else None} for r in rows]


def cleanup_old_top50(retention_days: int = 90):
    """Delete top50 records older than retention_days."""
    conn = _get_conn()
    with conn.cursor() as cur:
        cur.execute(
            "DELETE FROM top50 WHERE date < DATE_SUB(NOW(), INTERVAL %s DAY)",
            (retention_days,),
        )
        deleted = cur.rowcount
    conn.commit()
    conn.close()
    if deleted:
        print(f"[MySQL] Cleaned {deleted} old top50 records (>{retention_days}d)")
    return deleted


if __name__ == "__main__":
    if test_connection():
        _ensure_tables()
        print("[MySQL] Tables created/verified.")
        print("  signals, trades, auc_history ready.")
