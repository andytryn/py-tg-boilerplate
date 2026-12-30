from aiogram.types import CallbackQuery

from src.application.user_service import UserService
from src.presentation.telegram.i18n import t
from src.presentation.telegram.keyboard import InlineKeyboard
from src.presentation.telegram.settings.keyboards import (
    settings_menu_callbacks,
    time_zone_keyboard,
)
from src.presentation.telegram.shared import (
    callback_message,
    edit_callback_message,
    is_private_callback,
    language_for_callback,
)


async def show_settings_menu(
    query: CallbackQuery,
    users: UserService,
    answer_callback: bool = True,
) -> None:
    if callback_message(query) is None:
        await query.answer()
        return
    if not is_private_callback(query):
        await query.answer(
            text=t(language_for_callback(query, users), "settingsPrivate"), show_alert=True
        )
        return
    if not users.can_access_settings_menu(query.from_user.id):
        await query.answer(
            text=t(users.get_language(query.from_user.id), "accessDenied"), show_alert=True
        )
        return

    language = users.get_language(query.from_user.id)
    keyboard = InlineKeyboard()
    menu_callbacks = settings_menu_callbacks(
        {
            "settings": users.can_access_settings_menu(query.from_user.id),
            "timezone": users.can_access_time_zone_menu(query.from_user.id),
            "language": users.can_access_language_menu(query.from_user.id),
            "admin": users.can_access_admin_panel(query.from_user.id),
        }
    )
    if "settings:timezone" in menu_callbacks:
        keyboard.text(t(language, "timezone"), "settings:timezone")
    if "settings:language" in menu_callbacks:
        keyboard.text(t(language, "language"), "settings:language")
    if "settings:admin" in menu_callbacks:
        keyboard.row().text(t(language, "admin"), "settings:admin")
    keyboard.row().text(t(language, "home"), "menu:home")

    await edit_callback_message(query, t(language, "settings"), reply_markup=keyboard.build())
    if answer_callback:
        await query.answer()


async def show_time_zone_menu(
    query: CallbackQuery,
    users: UserService,
    answer_callback: bool = True,
) -> None:
    if callback_message(query) is None:
        await query.answer()
        return
    if not is_private_callback(query):
        await query.answer(
            text=t(language_for_callback(query, users), "settingsPrivate"), show_alert=True
        )
        return
    if not users.can_access_settings_menu(
        query.from_user.id
    ) or not users.can_access_time_zone_menu(query.from_user.id):
        await query.answer(
            text=t(users.get_language(query.from_user.id), "accessDenied"), show_alert=True
        )
        return
    current = users.get_time_zone(query.from_user.id)
    language = users.get_language(query.from_user.id)
    await edit_callback_message(
        query,
        t(language, "timeZoneText", {"zone": current}),
        reply_markup=time_zone_keyboard(current, language).build(),
    )
    if answer_callback:
        await query.answer()
