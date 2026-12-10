"""Camada de acesso ao banco SQLite."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

DATA_DIR = Path(os.environ.get("NEWS_DATA_DIR", Path(__file__).resolve().parent.parent / "data"))
DB_PATH = Path(os.environ.get("NEWS_DB_PATH", DATA_DIR / "news.db"))

_lock = threading.RLock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE,
    type TEXT NOT NULL DEFAULT 'rss',          -- rss | youtube | site
    group_name TEXT NOT NULL DEFAULT 'Outros',  -- Labs e Empresas, Referências, Notícias...
    category TEXT,                              -- categoria padrão dos itens
    language TEXT DEFAULT 'en',
    enabled INTEGER NOT NULL DEFAULT 1,
    max_items INTEGER NOT NULL DEFAULT 20,
    notes TEXT DEFAULT '',
    last_fetched TEXT,
    last_status TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER REFERENCES sources(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE,
    author TEXT,
    published TEXT,
    fetched_at TEXT NOT NULL,
    content TEXT,
    summary TEXT,
    summary_ai INTEGER NOT NULL DEFAULT 0,
    category TEXT,
    tags TEXT DEFAULT '[]',
    is_read INTEGER NOT NULL DEFAULT 0,
    starred INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_items_published ON items(published);
CREATE INDEX IF NOT EXISTS idx_items_category ON items(category);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trigger TEXT,
    started_at TEXT,
    finished_at TEXT,
    new_items INTEGER DEFAULT 0,
    errors INTEGER DEFAULT 0,
    log TEXT
);
"""

DEFAULT_SETTINGS = {
    "schedule_enabled": "true",
    "schedule_hours": "6",
    "ai_summaries": "false",
    "anthropic_api_key": "",
    "anthropic_model": "claude-haiku-5-5",
    "ai_max_per_run": "40",
    "retention_days": "120",
}


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@contextmanager
def get_conn():
    with _lock:
        conn = connect()
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()


def init_db(seed: bool = True) -> None:
    with get_conn() as conn:
        conn.executescript(SCHEMA)
        for k, v in DEFAULT_SETTINGS.items():
            conn.execute("INSERT OR IGNORE INTO settings(key, value) VALUES (?, ?)", (k, v))
        if seed:
            count = conn.execute("SELECT COUNT(*) FROM sources").fetchone()[0]
            seeded = conn.execute("SELECT value FROM settings WHERE key='seeded'").fetchone()
            if count == 0 and not seeded:
                from .sources_seed import SEED_SOURCES

                for s in SEED_SOURCES:
                    insert_source(conn, s)
                conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES ('seeded', 'true')")


def insert_source(conn: sqlite3.Connection, s: dict) -> int:
    cur = conn.execute(
        """INSERT OR IGNORE INTO sources(name, url, type, group_name, category, language, enabled, max_items, notes, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (
            s["name"].strip(),
            s["url"].strip(),
            s.get("type", "rss"),
            s.get("group_name", "Outros"),
            s.get("category"),
            s.get("language", "en"),
            1 if s.get("enabled", True) else 0,
            int(s.get("max_items", 20)),
            s.get("notes", ""),
            now_iso(),
        ),
    )
    return cur.lastrowid


def get_settings() -> dict:
    with get_conn() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    data = {**DEFAULT_SETTINGS, **{r["key"]: r["value"] for r in rows}}
    env_key = os.environ.get("ANTHROPIC_API_KEY")
    if env_key and not data.get("anthropic_api_key"):
        data["anthropic_api_key"] = env_key
    return data


def save_settings(values: dict) -> None:
    with get_conn() as conn:
        for k, v in values.items():
            if k not in DEFAULT_SETTINGS:
                continue
            conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES (?, ?)", (k, str(v)))


def row_to_item(r: sqlite3.Row) -> dict:
    d = dict(r)
    d["tags"] = json.loads(d.get("tags") or "[]")
    d["is_read"] = bool(d.get("is_read"))
    d["starred"] = bool(d.get("starred"))
    d["summary_ai"] = bool(d.get("summary_ai"))
    return d
