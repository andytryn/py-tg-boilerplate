import sqlite3

from src.domain.user import Language


class SqliteUserSettingsRepository:
    def __init__(self, database: sqlite3.Connection) -> None:
        self.database = database

    def get_language(self, telegram_id: int) -> Language:
        row = self.database.execute(
            "SELECT value FROM user_settings WHERE telegram_id = ? AND key = 'language'",
            (telegram_id,),
        ).fetchone()
        return "en" if row is not None and row["value"] == "en" else "id"

    def set_language(self, telegram_id: int, language: Language) -> None:
        self.database.execute(
            """INSERT INTO user_settings (telegram_id, key, value) VALUES (?, 'language', ?)
               ON CONFLICT(telegram_id, key) DO UPDATE SET
                 value = excluded.value,
                 updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')""",
            (telegram_id, language),
        )

    def get_time_zone(self, telegram_id: int) -> str:
        row = self.database.execute(
            "SELECT value FROM user_settings WHERE telegram_id = ? AND key = 'display_time_zone'",
            (telegram_id,),
        ).fetchone()
        return str(row["value"]) if row is not None else "Asia/Jakarta"

    def set_time_zone(self, telegram_id: int, time_zone: str) -> None:
        self.database.execute(
            """INSERT INTO user_settings (telegram_id, key, value)
               VALUES (?, 'display_time_zone', ?)
               ON CONFLICT(telegram_id, key) DO UPDATE SET
                 value = excluded.value,
                 updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')""",
            (telegram_id, time_zone),
        )
