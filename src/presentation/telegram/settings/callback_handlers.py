from typing import Any

from aiogram import Router
from aiogram.types import CallbackQuery

from src.application.user_service import UserService
from src.domain.user import Language
from src.presentation.telegram.callback_registration import add_callback_handler
from src.presentation.telegram.i18n import t
from src.presentation.telegram.settings.keyboards import language_keyboard
from src.presentation.telegram.settings.screens import show_settings_menu, show_time_zone_menu
from src.presentation.telegram.shared import (
    callback_message,
    edit_callback_message,
    is_private_callback,
)


def register_settings_callback_handlers(router: Router, users: UserService) -> None:
    async def open_settings(query: CallbackQuery, match: Any) -> None:
        if not is_private_callback(query) or not users.can_access_settings_menu(query.from_user.id):
            await query.answer(
                text=t(users.get_language(query.from_user.id), "accessDenied"), show_alert=True
            )
            return
        await show_settings_menu(query, users)

    async def open_time_zone(query: CallbackQuery, match: Any) -> None:
        await show_time_zone_menu(query, users)

    async def open_language(query: CallbackQuery, match: Any) -> None:
        if not is_private_callback(query):
            await query.answer(
                text=t(users.get_language(query.from_user.id), "settingsPrivate"), show_alert=True
            )
            return
        if not users.can_access_settings_menu(
            query.from_user.id
        ) or not users.can_access_language_menu(query.from_user.id):
            await query.answer(
                text=t(users.get_language(query.from_user.id), "accessDenied"), show_alert=True
            )
            return
        language = users.get_language(query.from_user.id)
        if callback_message(query) is None:
            await query.answer()
            return
        await edit_callback_message(
            query,
            t(language, "languagePrompt"),
            reply_markup=language_keyboard(language).build(),
        )
        await query.answer()

    async def set_language(query: CallbackQuery, match: Any) -> None:
        if (
            not is_private_callback(query)
            or not users.can_access_settings_menu(query.from_user.id)
            or not users.can_access_language_menu(query.from_user.id)
        ):
            await query.answer(
                text=t(users.get_language(query.from_user.id), "accessDenied"), show_alert=True
            )
            return
        language: Language = match.group(1)
        users.set_language(query.from_user.id, language)
        await show_settings_menu(query, users, False)
        await query.answer(text=t(language, "languageChanged"))

    async def set_time_zone(query: CallbackQuery, match: Any) -> None:
        if not is_private_callback(query):
            await query.answer(
                text=t(users.get_language(query.from_user.id), "settingsPrivate"), show_alert=True
            )
            return
        if not users.can_access_settings_menu(
            query.from_user.id
        ) or not users.can_access_time_zone_menu(query.from_user.id):
            await query.answer(
                text=t(users.get_language(query.from_user.id), "accessDenied"), show_alert=True
            )
            return
        try:
            zone = str(match.group(1))
            users.set_time_zone(query.from_user.id, zone)
            await show_time_zone_menu(query, users, False)
            language = users.get_language(query.from_user.id)
            await query.answer(text=t(language, "timezoneSaved", {"zone": zone}))
        except Exception:
            await query.answer(
                text=t(users.get_language(query.from_user.id), "timezoneInvalid"), show_alert=True
            )

    add_callback_handler(router, "settings:open", open_settings)
    add_callback_handler(router, "settings:timezone", open_time_zone)
    add_callback_handler(router, "settings:language", open_language)
    add_callback_handler(router, r"^language:set:(id|en)$", set_language)
    add_callback_handler(router, r"^timezone:set:(.+)$", set_time_zone)
