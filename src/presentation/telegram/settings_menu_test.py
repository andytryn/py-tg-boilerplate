from src.presentation.telegram.settings_menu import (
    admin_settings_keyboard,
    language_keyboard,
    settings_menu_callbacks,
    time_zone_keyboard,
)


def rows(markup: object) -> list[list[tuple[str, str | None]]]:
    return [
        [(button.text, button.callback_data) for button in row]
        for row in markup.inline_keyboard  # type: ignore[attr-defined]
    ]


def test_places_back_and_main_menu_in_one_row_on_admin_panel_menu() -> None:
    keyboard = admin_settings_keyboard(
        "id", {"users": True, "roles": True, "permissions": True, "bot": True}
    )
    assert [callback for _, callback in rows(keyboard.build())[-1]] == [
        "settings:open",
        "menu:home",
    ]


def test_orders_language_choices_before_navigation() -> None:
    assert rows(language_keyboard("id").build()) == [
        [("🇮🇩 Bahasa Indonesia", "language:set:id")],
        [("🇬🇧 English", "language:set:en")],
        [("⬅️ Kembali", "settings:open"), ("🏠 Menu Utama", "menu:home")],
    ]


def test_orders_time_zone_navigation_after_custom_zone_option() -> None:
    assert rows(time_zone_keyboard("Asia/Jakarta", "id").build()) == [
        [
            ("✅ Asia/Jakarta", "timezone:set:Asia/Jakarta"),
            ("UTC", "timezone:set:UTC"),
        ],
        [
            ("Asia/Singapore", "timezone:set:Asia/Singapore"),
            ("Asia/Tokyo", "timezone:set:Asia/Tokyo"),
        ],
        [("✍️ Masukkan zona waktu lain", "settings:timezone:custom")],
        [("⬅️ Kembali", "settings:open"), ("🏠 Menu Utama", "menu:home")],
    ]


def test_shows_only_independently_authorized_settings_menu_entries() -> None:
    assert settings_menu_callbacks(
        {"settings": True, "timezone": False, "language": True, "admin": False}
    ) == ["settings:language", "menu:home"]
    assert (
        settings_menu_callbacks(
            {"settings": False, "timezone": True, "language": True, "admin": True}
        )
        == []
    )
    assert settings_menu_callbacks(
        {"settings": True, "timezone": True, "language": True, "admin": True}
    ) == ["settings:timezone", "settings:language", "settings:admin", "menu:home"]
