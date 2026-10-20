"""Local JSON key/value memory. Standard library only; no model or network calls."""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock

from .base import Memory

class SQLiteMemoryStore:
    """One connection per instance; a lock serializes threads, SQLite serializes writers.

    Use a dedicated database, never an existing memory-rag/Hermes database.
    Values must be JSON serializable. put replaces an existing namespaced key.
    """

    def __init__(self, path: str | Path):
        self._lock = RLock()
        self._closed = False
        self._db = sqlite3.connect(str(path), timeout=10, check_same_thread=False)
        try:
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.execute("PRAGMA synchronous=FULL")
            with self._db:
                self._db.execute("""CREATE TABLE IF NOT EXISTS swarm_memory_v1 (
                    namespace TEXT NOT NULL,
                    key TEXT NOT NULL,
                    value_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (namespace, key)
                )""")
        except Exception:
            self._db.close()
            raise

    @staticmethod
    def _text(value, name):
        if not isinstance(value, str) or not value.strip() or len(value) > 512:
            raise ValueError(f"{name} must be a nonblank string of at most 512 characters")

    def _ensure_open(self):
        if self._closed:
            raise RuntimeError("Memory store is closed")

    @staticmethod
    def _memory(row):
        return Memory(row[0], row[1], json.loads(row[2]), row[3])

    def put(self, namespace, key, value):
        self._text(namespace, "namespace")
        self._text(key, "key")
        # Validate before acquiring a transaction; disallow NaN and Infinity.
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False)
        stamp = datetime.now(timezone.utc).isoformat()
        with self._lock:
            self._ensure_open()
            with self._db:
                self._db.execute(
                    """INSERT INTO swarm_memory_v1 VALUES (?, ?, ?, ?)
                    ON CONFLICT(namespace, key) DO UPDATE SET
                    value_json=excluded.value_json, updated_at=excluded.updated_at""",
                    (namespace, key, encoded, stamp),
                )
        return Memory(namespace, key, json.loads(encoded), stamp)

    def get(self, namespace, key):
        self._text(namespace, "namespace")
        self._text(key, "key")
        with self._lock:
            self._ensure_open()
            row = self._db.execute(
                "SELECT * FROM swarm_memory_v1 WHERE namespace=? AND key=?",
                (namespace, key),
            ).fetchone()
        return None if row is None else self._memory(row)

    def list(self, namespace, *, limit=100, offset=0):
        self._text(namespace, "namespace")
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("limit must be an integer from 1 to 1000")
        if type(offset) is not int or offset < 0:
            raise ValueError("offset must be a nonnegative integer")
        with self._lock:
            self._ensure_open()
            rows = self._db.execute(
                """SELECT * FROM swarm_memory_v1 WHERE namespace=?
                ORDER BY key LIMIT ? OFFSET ?""", (namespace, limit, offset)
            ).fetchall()
        return [self._memory(row) for row in rows]

    def delete(self, namespace, key):
        self._text(namespace, "namespace")
        self._text(key, "key")
        with self._lock:
            self._ensure_open()
            with self._db:
                changed = self._db.execute(
                    "DELETE FROM swarm_memory_v1 WHERE namespace=? AND key=?",
                    (namespace, key),
                ).rowcount
        return changed == 1

    def close(self):
        with self._lock:
            if not self._closed:
                self._db.close()
                self._closed = True

    def __enter__(self):
        self._ensure_open()
        return self

    def __exit__(self, *exc):
        self.close()
