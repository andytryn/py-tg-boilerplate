import sqlite3
from pathlib import Path

from src.infrastructure.sqlite.migration_runner import apply_migrations

SQLITE_HEADER = b"SQLite format 3\x00"
REQUIRED_TABLES = frozenset({"schema_migrations", "users"})


class DatabaseBackupError(Exception):
    pass


def export_database(source: sqlite3.Connection, destination: Path) -> None:
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        target = sqlite3.connect(str(destination))
        try:
            source.backup(target)
        finally:
            target.close()
    except (OSError, sqlite3.Error) as error:
        raise DatabaseBackupError("Gagal mengekspor database.") from error


def validate_database_file(path: Path) -> None:
    try:
        if not path.is_file() or path.stat().st_size == 0:
            raise DatabaseBackupError("File database kosong atau tidak ditemukan.")
        with path.open("rb") as file:
            header = file.read(len(SQLITE_HEADER))
    except OSError as error:
        raise DatabaseBackupError("File database tidak dapat dibaca.") from error
    if header != SQLITE_HEADER:
        raise DatabaseBackupError("File bukan database SQLite yang valid.")
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            integrity = connection.execute("PRAGMA integrity_check").fetchone()
            if integrity is None or integrity[0] != "ok":
                raise DatabaseBackupError("Integritas database tidak valid.")
            tables = {
                row[0]
                for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
            }
            if not REQUIRED_TABLES.issubset(tables):
                raise DatabaseBackupError("Struktur tabel database tidak dikenali.")
            if connection.execute("PRAGMA foreign_key_check").fetchall():
                raise DatabaseBackupError("Relasi antar tabel database tidak valid.")
        finally:
            connection.close()
    except sqlite3.DatabaseError as error:
        raise DatabaseBackupError("File bukan database SQLite yang valid.") from error


def import_database(
    target: sqlite3.Connection,
    source_path: Path,
    migrations_path: Path,
) -> None:
    validate_database_file(source_path)
    try:
        source = sqlite3.connect(str(source_path))
        try:
            source.backup(target)
        finally:
            source.close()
        target.execute("PRAGMA journal_mode = WAL")
        apply_migrations(target, migrations_path)
    except sqlite3.Error as error:
        raise DatabaseBackupError("Gagal mengimpor database.") from error


def reset_database(target: sqlite3.Connection, migrations_path: Path) -> None:
    import tempfile

    try:
        with tempfile.TemporaryDirectory() as directory:
            fresh_path = Path(directory) / "fresh.sqlite"
            fresh = sqlite3.connect(str(fresh_path))
            try:
                apply_migrations(fresh, migrations_path)
            finally:
                fresh.close()
            source = sqlite3.connect(str(fresh_path))
            try:
                source.backup(target)
            finally:
                source.close()
        target.execute("PRAGMA journal_mode = WAL")
    except (OSError, sqlite3.Error) as error:
        raise DatabaseBackupError("Gagal install ulang database.") from error
