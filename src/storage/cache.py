from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from pathlib import Path
from typing import Any, Optional, Union


class Cache:
    """SQLite-backed key->value cache with TTL.

    Used by :class:`NewsAPISource` to avoid burning the NewsAPI quota on
    repeated identical searches, and by :class:`GenericScraper` to avoid
    re-fetching the same article HTML multiple times.

    Values must be JSON-serializable (dicts, lists, strings, numbers).
    """

    SCHEMA = """
    CREATE TABLE IF NOT EXISTS cache (
        key        TEXT PRIMARY KEY,
        value      TEXT NOT NULL,
        expires_at REAL NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_expires ON cache(expires_at);
    """

    def __init__(
        self,
        db_path: Union[str, Path] = "cache.db",
        default_ttl: int = 3600,
    ) -> None:
        self._db_path = str(db_path)
        self._default_ttl = int(default_ttl)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._db_path)

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(self.SCHEMA)

    @staticmethod
    def make_key(*parts: Any) -> str:
        serialized = json.dumps(parts, sort_keys=True, default=str)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    def get(self, key: str) -> Optional[Any]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT value, expires_at FROM cache WHERE key = ?", (key,)
            ).fetchone()
        if row is None:
            return None
        value, expires_at = row
        if expires_at < time.time():
            return None
        try:
            return json.loads(value)
        except (TypeError, json.JSONDecodeError):
            return None

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        ttl_value = self._default_ttl if ttl is None else int(ttl)
        expires_at = time.time() + ttl_value
        payload = json.dumps(value, default=str)
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO cache (key, value, expires_at) VALUES (?, ?, ?)",
                (key, payload, expires_at),
            )

    def delete(self, key: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM cache WHERE key = ?", (key,))

    def clear(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM cache")

    def purge_expired(self) -> int:
        with self._connect() as conn:
            cursor = conn.execute(
                "DELETE FROM cache WHERE expires_at < ?", (time.time(),)
            )
            return cursor.rowcount

    def size(self) -> int:
        with self._connect() as conn:
            return conn.execute("SELECT COUNT(*) FROM cache").fetchone()[0]
