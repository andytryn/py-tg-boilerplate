from typing import Any

from src.presentation.telegram.admin.bot_controls import bot_settings_keyboard


def rows(markup: Any) -> list[list[tuple[str, str | None]]]:
    return [
        [(button.text, button.callback_data) for button in row] for row in markup.inline_keyboard
    ]


def test_bot_settings_keyboard_contains_all_management_actions() -> None:
    markup = bot_settings_keyboard(
        "id",
        can_restart=True,
        can_shutdown=True,
        can_manage=True,
    )
    assert rows(markup.build()) == [
        [("🔄 Mulai Ulang", "admin:restart"), ("⏻ Matikan", "admin:shutdown")],
        [("🔄 Perbarui", "admin:update"), ("🗄️ Basis Data", "admin:database")],
        [("♻️ Pasang Ulang", "admin:database:reset")],
        [("🖥️ Terminal", "admin:terminal")],
        [("❌ Hapus Bot", "admin:uninstall")],
        [("⬅️ Kembali", "admin:home"), ("🏠 Menu Utama", "menu:home")],
    ]


def test_bot_settings_keyboard_respects_action_permissions() -> None:
    markup = bot_settings_keyboard(
        "id",
        can_restart=False,
        can_shutdown=True,
        can_manage=False,
    )
    assert rows(markup.build()) == [
        [("⏻ Matikan", "admin:shutdown")],
        [("⬅️ Kembali", "admin:home"), ("🏠 Menu Utama", "menu:home")],
    ]
