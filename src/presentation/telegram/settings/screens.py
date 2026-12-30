from typing import Any

from src.application.user_service import UserService
from src.presentation.telegram.i18n import t
from src.presentation.telegram.keyboard import InlineKeyboard
from src.presentation.telegram.settings.keyboards import (
    settings_menu_callbacks,
    time_zone_keyboard,
)
from src.presentation.telegram.shared import language_for_update


async def show_settings_menu(
    update: Any,
    users: UserService,
    answer_callback: bool = True,
) -> None:
    query = update.callback_query
    user = update.effective_user
    if query is None:
        return
    if user is None or update.effective_chat is None or update.effective_chat.type != "private":
        await query.answer(
            text=t(language_for_update(update, users), "settingsPrivate"), show_alert=True
        )
        return
    if not users.can_access_settings_menu(user.id):
        await query.answer(text=t(users.get_language(user.id), "accessDenied"), show_alert=True)
        return

    language = users.get_language(user.id)
    keyboard = InlineKeyboard()
    menu_callbacks = settings_menu_callbacks(
        {
            "settings": users.can_access_settings_menu(user.id),
            "timezone": users.can_access_time_zone_menu(user.id),
            "language": users.can_access_language_menu(user.id),
            "admin": users.can_access_admin_panel(user.id),
        }
    )
    if "settings:timezone" in menu_callbacks:
        keyboard.text(t(language, "timezone"), "settings:timezone")
    if "settings:language" in menu_callbacks:
        keyboard.text(t(language, "language"), "settings:language")
    if "settings:admin" in menu_callbacks:
        keyboard.row().text(t(language, "admin"), "settings:admin")
    keyboard.row().text(t(language, "home"), "menu:home")

    await query.edit_message_text(t(language, "settings"), reply_markup=keyboard.build())
    if answer_callback:
        await query.answer()


async def show_time_zone_menu(
    update: Any,
    users: UserService,
    answer_callback: bool = True,
) -> None:
    query = update.callback_query
    user = update.effective_user
    if query is None:
        return
    if user is None or update.effective_chat is None or update.effective_chat.type != "private":
        await query.answer(
            text=t(language_for_update(update, users), "settingsPrivate"), show_alert=True
        )
        return
    if not users.can_access_settings_menu(user.id) or not users.can_access_time_zone_menu(user.id):
        await query.answer(text=t(users.get_language(user.id), "accessDenied"), show_alert=True)
        return
    current = users.get_time_zone(user.id)
    language = users.get_language(user.id)
    await query.edit_message_text(
        t(language, "timeZoneText", {"zone": current}),
        reply_markup=time_zone_keyboard(current, language).build(),
    )
    if answer_callback:
        await query.answer()
