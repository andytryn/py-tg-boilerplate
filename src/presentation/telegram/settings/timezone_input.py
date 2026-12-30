from dataclasses import dataclass
from typing import Any

from telegram import ForceReply
from telegram.ext import MessageHandler, filters

from src.presentation.telegram.callback_registration import add_callback_handler
from src.presentation.telegram.i18n import t
from src.presentation.telegram.settings.keyboards import time_zone_keyboard
from src.presentation.telegram.shared import is_private_chat


@dataclass(frozen=True)
class PendingTimeZoneInput:
    chat_id: int
    message_id: int


pending_time_zone_inputs: dict[int, PendingTimeZoneInput] = {}


def cancel_pending_time_zone_input(telegram_id: int) -> bool:
    return pending_time_zone_inputs.pop(telegram_id, None) is not None


def register_time_zone_input_handlers(application: Any, users: Any) -> None:
    async def request_custom(update: Any, context: Any) -> None:
        query = update.callback_query
        user = update.effective_user
        if (
            user is None
            or not is_private_chat(update)
            or not users.can_access_settings_menu(user.id)
            or not users.can_access_time_zone_menu(user.id)
        ):
            language = users.get_language(user.id) if user is not None else "id"
            await query.answer(text=t(language, "accessDenied"), show_alert=True)
            return
        message = query.message
        if message is None:
            await query.answer(show_alert=True)
            return
        pending_time_zone_inputs[user.id] = PendingTimeZoneInput(
            chat_id=message.chat.id, message_id=message.message_id
        )
        language = users.get_language(user.id)
        await message.reply_text(
            t(language, "timeZoneInputPrompt"),
            reply_markup=ForceReply(selective=True),
        )
        await query.answer()

    async def receive_text(update: Any, context: Any) -> None:
        message = update.message
        user = update.effective_user
        if message is None or user is None or not is_private_chat(update):
            return
        pending = pending_time_zone_inputs.get(user.id)
        if pending is None:
            return
        if message.text is None or message.text.startswith("/"):
            return

        language = users.get_language(user.id)
        if not users.can_access_settings_menu(user.id) or not users.can_access_time_zone_menu(
            user.id
        ):
            pending_time_zone_inputs.pop(user.id, None)
            await message.reply_text(t(language, "accessDenied"))
            return
        try:
            users.set_time_zone(user.id, message.text.strip())
        except Exception:
            await message.reply_text(t(language, "timeZoneInputInvalid"))
            return
        pending_time_zone_inputs.pop(user.id, None)
        zone = users.get_time_zone(user.id)
        await context.bot.edit_message_text(
            chat_id=pending.chat_id,
            message_id=pending.message_id,
            text=t(language, "timeZoneText", {"zone": zone}),
            reply_markup=time_zone_keyboard(zone, language).build(),
        )
        await message.reply_text(t(language, "timezoneSaved", {"zone": zone}))

    add_callback_handler(application, "settings:timezone:custom", request_custom)
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, receive_text), group=1)
