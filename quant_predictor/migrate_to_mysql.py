"""Migrate existing SQLite data to MySQL.

Usage:
    # 1. First edit config.py: DB_BACKEND = "mysql", set MYSQL_PASSWORD
    # 2. Run: python migrate_to_mysql.py
"""

import sys
sys.stdout.reconfigure(encoding="utf-8")

import sqlite3
from datetime import date
from config import DB_BACKEND, MYSQL_HOST, MYSQL_PORT, MYSQL_DATABASE

if DB_BACKEND != "mysql":
    print("请先在 config.py 中设置 DB_BACKEND='mysql' 并配置 MYSQL_PASSWORD")
    sys.exit(1)

try:
    import pymysql
except ImportError:
    print("请先安装 pymysql: pip install pymysql")
    sys.exit(1)

# Connect MySQL
try:
    mysql = pymysql.connect(
        host=MYSQL_HOST, port=MYSQL_PORT,
        user="root", password="",
        database=MYSQL_DATABASE, charset="utf8mb4",
    )
    print(f"[OK] MySQL connected: {MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DATABASE}")
except Exception as e:
    print(f"[FAIL] MySQL connection: {e}")
    print("请检查 config.py 中的 MYSQL_HOST, MYSQL_USER, MYSQL_PASSWORD")
    sys.exit(1)

# Ensure tables
from storage_mysql import _ensure_tables
_ensure_tables()


def migrate_table(sqlite_path, table_name, columns, mysql_table):
    """Copy rows from SQLite to MySQL."""
    try:
        sqlite = sqlite3.connect(sqlite_path)
        rows = sqlite.execute(f"SELECT {','.join(columns)} FROM {table_name}").fetchall()
        sqlite.close()
    except Exception:
        print(f"  [SKIP] {table_name}: SQLite table not found or empty")
        return 0

    if not rows:
        print(f"  [SKIP] {table_name}: 0 rows")
        return 0

    placeholders = ",".join(["%s"] * len(columns))
    col_names = ",".join(columns)
    inserted = 0

    with mysql.cursor() as cur:
        for row in rows:
            try:
                cur.execute(
                    f"INSERT IGNORE INTO {mysql_table} ({col_names}) VALUES ({placeholders})",
                    row,
                )
                inserted += 1
            except Exception:
                pass
    mysql.commit()

    print(f"  [OK] {table_name} → {mysql_table}: {inserted}/{len(rows)} rows")
    return inserted


print("\nMigrating data to MySQL...\n")

total = 0
total += migrate_table("results/signals.db", "signals",
                        ["date", "code", "name", "close", "prob", "direction", "action", "threshold", "regime"],
                        "signals")

total += migrate_table("results/signals.db", "auc_history",
                        ["date", "code", "auc", "n_train", "n_test"],
                        "auc_history")

total += migrate_table("results/trade_log.db", "trades",
                        ["date", "code", "action", "shares", "price", "amount", "note"],
                        "trades")

mysql.close()
print(f"\n✅ 迁移完成，共 {total} 行。可以用 Navicat 连接查看了。")
print(f"   连接信息: {MYSQL_HOST}:{MYSQL_PORT} / {MYSQL_DATABASE}")
