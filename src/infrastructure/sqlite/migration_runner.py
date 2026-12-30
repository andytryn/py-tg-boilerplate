import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

SECTION_HEADER = re.compile(r"^-- migration: ([a-zA-Z0-9_-]+)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class MigrationSection:
    id: str
    sql: str


def parse_migration_sections(content: str, file_name: str) -> list[MigrationSection]:
    headers = list(SECTION_HEADER.finditer(content))
    if not headers:
        raise ValueError(f"Migration file {file_name} has no migration sections.")

    seen_ids: set[str] = set()
    sections: list[MigrationSection] = []
    for index, header in enumerate(headers):
        section_id = header.group(1)
        if section_id in seen_ids:
            raise ValueError(f"Duplicate migration ID {section_id} in {file_name}.")
        seen_ids.add(section_id)
        start = header.end()
        end = headers[index + 1].start() if index + 1 < len(headers) else len(content)
        sql = content[start:end].strip()
        if not sql:
            raise ValueError(f"Migration {section_id} in {file_name} is empty.")
        sections.append(MigrationSection(section_id, sql))
    return sections


def apply_migration_file(database: sqlite3.Connection, file_path: str | Path) -> None:
    path = Path(file_path)
    file_name = path.name
    sections = parse_migration_sections(path.read_text(encoding="utf-8"), file_name)
    has_migration_table = (
        database.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'schema_migrations'"
        ).fetchone()
        is not None
    )

    for section in sections:
        version = f"{file_name.removesuffix('.sql')}:{section.id}"
        already_applied = (
            database.execute(
                "SELECT 1 FROM schema_migrations WHERE version = ?", (version,)
            ).fetchone()
            if has_migration_table
            else None
        )
        if already_applied is not None:
            continue

        escaped_version = version.replace("'", "''")
        try:
            database.executescript(
                "BEGIN IMMEDIATE;\n"
                f"{section.sql}\n"
                f"INSERT INTO schema_migrations (version) VALUES ('{escaped_version}');\n"
                "COMMIT;"
            )
        except BaseException:
            if database.in_transaction:
                database.execute("ROLLBACK")
            raise
        has_migration_table = True


def apply_migrations(database: sqlite3.Connection, migrations_path: str | Path) -> None:
    directory = Path(migrations_path)
    migration_files = sorted(
        file_name
        for file_name in (item.name for item in directory.iterdir())
        if file_name.endswith(".sql")
    )
    for file_name in migration_files:
        apply_migration_file(database, directory / file_name)
