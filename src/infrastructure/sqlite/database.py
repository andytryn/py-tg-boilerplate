from pathlib import Path

from src.config.env import env
from src.infrastructure.sqlite.connection import open_connection
from src.infrastructure.sqlite.migration_runner import apply_migrations
from src.infrastructure.sqlite.user_repository import SqliteUserRepository

database_path = Path(env.database_path).resolve()
database_path.parent.mkdir(parents=True, exist_ok=True)

database = open_connection(database_path)
database.execute("PRAGMA journal_mode = WAL")

apply_migrations(database, Path("db/migrations").resolve())

user_repository = SqliteUserRepository(database)
