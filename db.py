import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "bot.db"
DB_PATH.parent.mkdir(exist_ok=True)


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            geo TEXT NOT NULL,
            vertical TEXT NOT NULL,
            result TEXT NOT NULL,  -- 'зашла' | 'не зашла'
            created_at TEXT DEFAULT (datetime('now'))
        )
    """)
    conn.commit()
    conn.close()


def add_feedback(chat_id: int, name: str, geo: str, vertical: str, result: str):
    conn = get_conn()
    conn.execute(
        """INSERT INTO feedback (chat_id, name, geo, vertical, result)
           VALUES (?, ?, ?, ?, ?)""",
        (chat_id, name, geo, vertical, result),
    )
    conn.commit()
    conn.close()


def get_feedback_history(chat_id: int, geo: str, vertical: str) -> list[sqlite3.Row]:
    conn = get_conn()
    rows = conn.execute(
        """SELECT name, result, created_at FROM feedback
           WHERE chat_id = ? AND geo = ? AND vertical = ?
           ORDER BY created_at DESC""",
        (chat_id, geo, vertical),
    ).fetchall()
    conn.close()
    return rows
