from src.infrastructure.sqlite.connection import open_connection
from src.infrastructure.sqlite.user_settings_repository import SqliteUserSettingsRepository


def test_reads_defaults_and_persists_preferences_independently() -> None:
    database = open_connection(":memory:")
    database.execute(
        """CREATE TABLE user_settings (
             telegram_id INTEGER NOT NULL,
             key TEXT NOT NULL,
             value TEXT NOT NULL,
             updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
             PRIMARY KEY (telegram_id, key)
           )"""
    )
    settings = SqliteUserSettingsRepository(database)
    assert settings.get_language(100) == "id"
    assert settings.get_time_zone(100) == "Asia/Jakarta"

    settings.set_language(100, "en")
    settings.set_time_zone(100, "Europe/London")
    assert settings.get_language(100) == "en"
    assert settings.get_time_zone(100) == "Europe/London"

    settings.set_language(100, "id")
    assert settings.get_language(100) == "id"
    assert settings.get_time_zone(100) == "Europe/London"
    database.close()


def test_normalizes_unsupported_stored_language_to_indonesian() -> None:
    database = open_connection(":memory:")
    database.execute(
        """CREATE TABLE user_settings (
             telegram_id INTEGER NOT NULL,
             key TEXT NOT NULL,
             value TEXT NOT NULL,
             PRIMARY KEY (telegram_id, key)
           )"""
    )
    database.execute(
        "INSERT INTO user_settings (telegram_id, key, value) VALUES (100, 'language', 'fr')"
    )
    settings = SqliteUserSettingsRepository(database)
    assert settings.get_language(100) == "id"
    database.close()
