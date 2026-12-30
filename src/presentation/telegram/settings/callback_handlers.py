from typing import Any, cast

from src.domain.user import Language
from src.presentation.telegram.callback_registration import add_callback_handler
from src.presentation.telegram.i18n import t
from src.presentation.telegram.settings.keyboards import language_keyboard
from src.presentation.telegram.settings.screens import show_settings_menu, show_time_zone_menu


def register_settings_callback_handlers(application: Any, users: Any) -> None:
    async def open_settings(update: Any, context: Any) -> None:
        user = update.effective_user
        if (
            user is None
            or update.effective_chat is None
            or update.effective_chat.type != "private"
            or not users.can_access_settings_menu(user.id)
        ):
            language = users.get_language(user.id) if user is not None else "id"
            await update.callback_query.answer(text=t(language, "accessDenied"), show_alert=True)
            return
        await show_settings_menu(update, users)

    async def open_time_zone(update: Any, context: Any) -> None:
        await show_time_zone_menu(update, users)

    async def open_language(update: Any, context: Any) -> None:
        query = update.callback_query
        user = update.effective_user
        if user is None or update.effective_chat is None or update.effective_chat.type != "private":
            language = users.get_language(user.id) if user is not None else "id"
            await query.answer(text=t(language, "settingsPrivate"), show_alert=True)
            return
        if not users.can_access_settings_menu(user.id) or not users.can_access_language_menu(
            user.id
        ):
            await query.answer(text=t(users.get_language(user.id), "accessDenied"), show_alert=True)
            return
        language = users.get_language(user.id)
        await query.edit_message_text(
            t(language, "languagePrompt"),
            reply_markup=language_keyboard(language).build(),
        )
        await query.answer()

    async def set_language(update: Any, context: Any) -> None:
        query = update.callback_query
        user = update.effective_user
        if (
            user is None
            or update.effective_chat is None
            or update.effective_chat.type != "private"
            or not users.can_access_settings_menu(user.id)
            or not users.can_access_language_menu(user.id)
        ):
            language = users.get_language(user.id) if user is not None else "id"
            await query.answer(text=t(language, "accessDenied"), show_alert=True)
            return
        language = cast(Language, str(context.match.group(1)))  # type: ignore[union-attr]
        users.set_language(user.id, language)
        await show_settings_menu(update, users, False)
        await query.answer(text=t(language, "languageChanged"))

    async def set_time_zone(update: Any, context: Any) -> None:
        query = update.callback_query
        user = update.effective_user
        if user is None or update.effective_chat is None or update.effective_chat.type != "private":
            language = users.get_language(user.id) if user is not None else "id"
            await query.answer(text=t(language, "settingsPrivate"), show_alert=True)
            return
        if not users.can_access_settings_menu(user.id) or not users.can_access_time_zone_menu(
            user.id
        ):
            await query.answer(text=t(users.get_language(user.id), "accessDenied"), show_alert=True)
            return
        try:
            zone = str(context.match.group(1))  # type: ignore[union-attr]
            users.set_time_zone(user.id, zone)
            await show_time_zone_menu(update, users, False)
            language = users.get_language(user.id)
            await query.answer(text=t(language, "timezoneSaved", {"zone": zone}))
        except Exception:
            await query.answer(
                text=t(users.get_language(user.id), "timezoneInvalid"), show_alert=True
            )

    add_callback_handler(application, "settings:open", open_settings)
    add_callback_handler(application, "settings:timezone", open_time_zone)
    add_callback_handler(application, "settings:language", open_language)
    add_callback_handler(application, r"^language:set:(id|en)$", set_language)
    add_callback_handler(application, r"^timezone:set:(.+)$", set_time_zone)
