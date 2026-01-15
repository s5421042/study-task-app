import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).with_name("app.db")
SCHEMA_PATH = Path(__file__).with_name("schema.sql")

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    # 外部キー制約を有効化（SQLiteはデフォでOFF）
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def init_db():
    with get_conn() as conn:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
