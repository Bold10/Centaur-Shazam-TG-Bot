import sqlite3
import time
from .config import DB_PATH

_conn = sqlite3.connect(DB_PATH, check_same_thread=False)
_conn.row_factory = sqlite3.Row


def init():
    _conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS groups (chat_id INTEGER PRIMARY KEY, auto INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS checks (ts INTEGER, chat_id INTEGER, symbol TEXT, verdict TEXT);
        """
    )
    _conn.commit()


def set_auto(chat_id, on):
    _conn.execute(
        "INSERT INTO groups (chat_id, auto) VALUES (?, ?) "
        "ON CONFLICT(chat_id) DO UPDATE SET auto=excluded.auto",
        (chat_id, 1 if on else 0),
    )
    _conn.commit()


def auto_on(chat_id):
    row = _conn.execute("SELECT auto FROM groups WHERE chat_id=?", (chat_id,)).fetchone()
    return bool(row and row["auto"])


def log_check(chat_id, symbol, verdict):
    _conn.execute("INSERT INTO checks VALUES (?,?,?,?)", (int(time.time()), chat_id, symbol, verdict))
    _conn.commit()


def stats():
    total = _conn.execute("SELECT COUNT(*) c FROM checks").fetchone()["c"]
    top = _conn.execute(
        "SELECT symbol, COUNT(*) c FROM checks GROUP BY symbol ORDER BY c DESC LIMIT 5"
    ).fetchall()
    return total, [(r["symbol"], r["c"]) for r in top]
