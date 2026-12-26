"""SQLite HTTP 缓存（zlib 压缩）。"""

from __future__ import annotations

import sqlite3
import threading
import time
import zlib

from .config import CACHE_DB, CACHE_DIR

_lock = threading.Lock()


def _conn() -> sqlite3.Connection:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(CACHE_DB, timeout=30, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS http_cache ("
        " key TEXT PRIMARY KEY, status INTEGER, content_type TEXT, "
        " body BLOB, fetched_at REAL)"
    )
    return conn


def cache_get(key: str, ttl: float) -> tuple[int, str, bytes, float] | None:
    if ttl <= 0:
        return None
    with _lock:
        conn = _conn()
        try:
            row = conn.execute(
                "SELECT status, content_type, body, fetched_at FROM http_cache WHERE key=?",
                (key,),
            ).fetchone()
        finally:
            conn.close()
    if not row:
        return None
    status, content_type, body, fetched_at = row
    if time.time() - fetched_at > ttl:
        return None
    try:
        body = zlib.decompress(body)
    except Exception:
        pass
    return status, content_type or "", body or b"", fetched_at


def cache_put(key: str, status: int, content_type: str, body: bytes) -> None:
    with _lock:
        conn = _conn()
        try:
            conn.execute(
                "INSERT OR REPLACE INTO http_cache (key, status, content_type, body, fetched_at) "
                "VALUES (?,?,?,?,?)",
                (key, status, content_type, zlib.compress(body), time.time()),
            )
            conn.commit()
        finally:
            conn.close()


def cache_clear(prefix: str | None = None) -> int:
    with _lock:
        conn = _conn()
        try:
            if prefix:
                cur = conn.execute("DELETE FROM http_cache WHERE key LIKE ?", (prefix + "%",))
            else:
                cur = conn.execute("DELETE FROM http_cache")
            conn.commit()
            return cur.rowcount
        finally:
            conn.close()
