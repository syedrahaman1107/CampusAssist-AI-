"""SQLite storage for users, login tokens, chat sessions, messages and feedback (PRD 12 / 16).

Create a staff account: python -m campusassist.db create-staff "Name" email@example.edu
"""
import getpass
import hashlib
import hmac
import os
import secrets
import sqlite3
import sys
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from campusassist.config import DATA_DIR

DB_PATH = os.getenv("CAMPUSASSIST_DB", str(DATA_DIR / "campusassist.db"))
TOKEN_DAYS = 7

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    role TEXT NOT NULL CHECK (role IN ('student', 'staff')),
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tokens (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chat_sessions (
    session_id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,
    title TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'chat' CHECK (kind IN ('chat', 'compare')),
    start_time TEXT NOT NULL,
    end_time TEXT
);
CREATE TABLE IF NOT EXISTS messages (
    message_id INTEGER PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES chat_sessions ON DELETE CASCADE,
    sender TEXT NOT NULL CHECK (sender IN ('user', 'bot')),
    model TEXT,
    source TEXT,
    text TEXT NOT NULL,
    timestamp TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS evaluations (
    evaluation_id INTEGER PRIMARY KEY,
    message_id INTEGER NOT NULL REFERENCES messages ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,
    model TEXT,
    source TEXT,
    human_rating INTEGER NOT NULL CHECK (human_rating BETWEEN 1 AND 5),
    feedback TEXT,
    created_at TEXT NOT NULL,
    UNIQUE (message_id, user_id)
);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages (session_id);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON chat_sessions (user_id);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connect():
    """One connection per unit of work; commits on success, rolls back on error."""
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init():
    with connect() as c:
        c.executescript(SCHEMA)


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    return salt.hex() + ":" + hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1).hex()


def verify_password(password: str, stored: str) -> bool:
    salt, digest = stored.split(":")
    candidate = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1).hex()
    return hmac.compare_digest(candidate, digest)


def create_user(c, name: str, email: str, password: str, role: str = "student") -> int:
    cur = c.execute("INSERT INTO users (name, email, role, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
                    (name, email.lower(), role, hash_password(password), now()))
    return cur.lastrowid


def issue_token(c, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    expires = (datetime.now(timezone.utc) + timedelta(days=TOKEN_DAYS)).isoformat(timespec="seconds")
    c.execute("INSERT INTO tokens (token, user_id, expires_at) VALUES (?, ?, ?)", (token, user_id, expires))
    return token


def user_for_token(c, token: str):
    return c.execute("""SELECT u.user_id, u.name, u.email, u.role FROM tokens t JOIN users u USING (user_id)
                        WHERE t.token = ? AND t.expires_at > ?""", (token, now())).fetchone()


def main(argv):
    if len(argv) == 4 and argv[1] == "create-staff":
        init()
        password = getpass.getpass("Password (min 8 chars): ")
        if len(password) < 8:
            sys.exit("Password too short.")
        with connect() as c:
            create_user(c, argv[2], argv[3], password, role="staff")
        print(f"Staff account created for {argv[3]}")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
