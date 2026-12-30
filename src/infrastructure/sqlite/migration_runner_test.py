import sqlite3
from pathlib import Path

import pytest

from src.infrastructure.sqlite.connection import open_connection
from src.infrastructure.sqlite.migration_runner import apply_migration_file, apply_migrations


def test_applies_per_table_sections_once_and_reruns_safely(tmp_path: Path) -> None:
    (tmp_path / "20261202000000_create_schema_migrations.sql").write_text(
        """-- migration: 001-create-table
CREATE TABLE schema_migrations (
  version TEXT PRIMARY KEY,
  applied_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
""",
        encoding="utf-8",
    )
    (tmp_path / "20261202000001_create_test_records.sql").write_text(
        """-- migration: 001-create-table
CREATE TABLE test_records (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL
);

-- migration: 002-add-description
ALTER TABLE test_records ADD COLUMN description TEXT NOT NULL DEFAULT '';
""",
        encoding="utf-8",
    )
    database = open_connection(":memory:")
    try:
        apply_migrations(database, tmp_path)
        database.execute("INSERT INTO test_records (name) VALUES (?)", ("legacy row",))
        apply_migrations(database, tmp_path)

        rows = database.execute("SELECT name, description FROM test_records").fetchall()
        assert [dict(row) for row in rows] == [{"name": "legacy row", "description": ""}]
        count = database.execute("SELECT COUNT(*) AS count FROM schema_migrations").fetchone()
        assert count["count"] == 3
    finally:
        database.close()


def test_applies_new_section_to_legacy_table_preserving_rows(tmp_path: Path) -> None:
    migration_file = tmp_path / "20261202000001_create_test_records.sql"
    migration_file.write_text(
        """-- migration: 001-create-table
CREATE TABLE test_records (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL
);

-- migration: 002-add-description
ALTER TABLE test_records ADD COLUMN description TEXT NOT NULL DEFAULT '';
""",
        encoding="utf-8",
    )
    database = open_connection(":memory:")
    database.executescript(
        """
        CREATE TABLE schema_migrations (
          version TEXT PRIMARY KEY,
          applied_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
        );
        CREATE TABLE test_records (id INTEGER PRIMARY KEY, name TEXT NOT NULL);
        INSERT INTO schema_migrations (version)
          VALUES ('20261202000001_create_test_records:001-create-table');
        INSERT INTO test_records (name) VALUES ('existing account');
        """
    )
    try:
        apply_migration_file(database, migration_file)
        rows = database.execute("SELECT name, description FROM test_records").fetchall()
        assert [dict(row) for row in rows] == [{"name": "existing account", "description": ""}]
        applied = database.execute(
            "SELECT 1 FROM schema_migrations WHERE version = ?",
            ("20261202000001_create_test_records:002-add-description",),
        ).fetchone()
        assert applied is not None
    finally:
        database.close()


def test_does_not_record_failed_section_as_applied(tmp_path: Path) -> None:
    migration_file = tmp_path / "20261202000001_create_test_records.sql"
    migration_file.write_text(
        """-- migration: 001-create-table
CREATE TABLE test_records (id INTEGER PRIMARY KEY);

-- migration: 002-invalid-change
ALTER TABLE table_that_does_not_exist ADD COLUMN value TEXT;
""",
        encoding="utf-8",
    )
    database = open_connection(":memory:")
    database.executescript(
        """
        CREATE TABLE schema_migrations (
          version TEXT PRIMARY KEY,
          applied_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
        );
        INSERT INTO schema_migrations (version)
          VALUES ('20261202000001_create_test_records:001-create-table');
        """
    )
    try:
        with pytest.raises(sqlite3.OperationalError):
            apply_migration_file(database, migration_file)
        applied = database.execute(
            "SELECT 1 FROM schema_migrations WHERE version = ?",
            ("20261202000001_create_test_records:002-invalid-change",),
        ).fetchone()
        assert applied is None
    finally:
        database.close()
