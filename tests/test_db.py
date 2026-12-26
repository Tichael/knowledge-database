from pathlib import Path

from app.db import Database


def test_initialize_creates_wal_database_and_schema(tmp_path: Path):
    database = Database(tmp_path / "state" / "knowledge.db")

    database.initialize()

    assert database.path.is_file()
    with database.connection() as connection:
        journal_mode = connection.execute("PRAGMA journal_mode").fetchone()[0]
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        columns = {row[1] for row in connection.execute("PRAGMA table_info(items)")}

    assert journal_mode.lower() == "wal"
    assert "items" in tables
    assert {"id", "slug", "metadata_json", "file_path"} <= columns


def test_connections_can_be_used_for_future_index_writes(tmp_path: Path):
    database = Database(tmp_path / "knowledge.db")
    database.initialize()

    with database.connection() as connection:
        connection.execute(
            """
            INSERT INTO items (id, slug, file_path, metadata_json)
            VALUES (?, ?, ?, ?)
            """,
            ("note-id", "note-id", "/originals/note-id", "{}"),
        )

    with database.connection() as connection:
        row = connection.execute("SELECT id, slug FROM items").fetchone()
        assert tuple(row) == ("note-id", "note-id")
