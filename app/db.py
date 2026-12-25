"""SQLite connection management and the initial rebuildable schema."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id TEXT PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    title TEXT,
    type TEXT,
    tags_json TEXT NOT NULL DEFAULT '[]',
    summary TEXT,
    author TEXT,
    archived INTEGER NOT NULL DEFAULT 0 CHECK (archived IN (0, 1)),
    created_at TEXT,
    updated_at TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    file_path TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_items_title ON items (title);
"""


class Database:
    """A small SQLite helper; all connections are short-lived."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 30000")
        # WAL allows readers while a future writer is active. This is persistent
        # for file-backed databases, but setting it here also covers new files.
        connection.execute("PRAGMA journal_mode = WAL")
        return connection

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        connection = self.connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        """Create the app-state directory, database, and initial schema."""

        with self.connection() as connection:
            connection.executescript(SCHEMA)
