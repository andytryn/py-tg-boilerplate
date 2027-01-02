from pathlib import Path

import pytest

from src.infrastructure.sqlite.backup import (
    DatabaseBackupError,
    export_database,
    import_database,
    reset_database,
    validate_database_file,
)
from src.infrastructure.sqlite.connection import open_connection
from src.infrastructure.sqlite.migration_runner import apply_migrations

MIGRATIONS_PATH = Path(__file__).resolve().parents[3] / "db" / "migrations"


def test_exports_and_imports_database_round_trip(tmp_path: Path) -> None:
    source_path = tmp_path / "source.sqlite"
    target_path = tmp_path / "target.sqlite"
    backup_path = tmp_path / "backup.sqlite"

    source = open_connection(source_path)
    target = open_connection(target_path)
    try:
        apply_migrations(source, MIGRATIONS_PATH)
        source.execute(
            "INSERT INTO users (telegram_id, username, first_name, status) "
            "VALUES (101, 'source_user', 'Source', 'verified')"
        )
        export_database(source, backup_path)
        validate_database_file(backup_path)

        apply_migrations(target, MIGRATIONS_PATH)
        target.execute(
            "INSERT INTO users (telegram_id, username, first_name, status) "
            "VALUES (202, 'old_user', 'Old', 'verified')"
        )
        import_database(target, backup_path, MIGRATIONS_PATH)

        rows = target.execute("SELECT telegram_id, username FROM users").fetchall()
        assert [(row["telegram_id"], row["username"]) for row in rows] == [(101, "source_user")]
    finally:
        source.close()
        target.close()


def test_resets_database_to_empty_schema(tmp_path: Path) -> None:
    target_path = tmp_path / "target.sqlite"
    target = open_connection(target_path)
    try:
        apply_migrations(target, MIGRATIONS_PATH)
        target.execute(
            "INSERT INTO users (telegram_id, username, first_name, status) "
            "VALUES (404, 'old_user', 'Old', 'verified')"
        )
        reset_database(target, MIGRATIONS_PATH)
        user_count = target.execute("SELECT COUNT(*) AS count FROM users").fetchone()
        migration_count = target.execute(
            "SELECT COUNT(*) AS count FROM schema_migrations"
        ).fetchone()
        assert user_count is not None and user_count["count"] == 0
        assert migration_count is not None and migration_count["count"] > 0
    finally:
        target.close()


def test_rejects_invalid_database_without_overwriting_existing_data(tmp_path: Path) -> None:
    target_path = tmp_path / "target.sqlite"
    invalid_path = tmp_path / "invalid.sqlite"
    invalid_path.write_text("not a database", encoding="utf-8")

    target = open_connection(target_path)
    try:
        apply_migrations(target, MIGRATIONS_PATH)
        target.execute(
            "INSERT INTO users (telegram_id, username, first_name, status) "
            "VALUES (303, 'keep_user', 'Keep', 'verified')"
        )
        with pytest.raises(DatabaseBackupError):
            import_database(target, invalid_path, MIGRATIONS_PATH)
        row = target.execute("SELECT username FROM users WHERE telegram_id = 303").fetchone()
        assert row is not None
        assert row["username"] == "keep_user"
    finally:
        target.close()
