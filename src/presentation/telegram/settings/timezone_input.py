from dataclasses import dataclass
from typing import Any

from aiogram import Router
from aiogram.filters import Filter
from aiogram.types import CallbackQuery, ForceReply, Message

from src.application.user_service import UserService
from src.presentation.telegram.callback_registration import add_callback_handler
from src.presentation.telegram.i18n import t
from src.presentation.telegram.settings.keyboards import time_zone_keyboard
from src.presentation.telegram.shared import (
    callback_message,
    is_private_callback,
    is_private_message,
)


@dataclass(frozen=True)
class PendingTimeZoneInput:
    chat_id: int
    message_id: int


pending_time_zone_inputs: dict[int, PendingTimeZoneInput] = {}


def cancel_pending_time_zone_input(telegram_id: int) -> bool:
    return pending_time_zone_inputs.pop(telegram_id, None) is not None


class PendingTimeZoneInputFilter(Filter):
    async def __call__(self, message: Message) -> bool:
        if message.from_user is None or message.text is None or message.text.startswith("/"):
            return False
        return is_private_message(message) and message.from_user.id in pending_time_zone_inputs


def register_time_zone_input_handlers(router: Router, users: UserService) -> None:
    async def request_custom(query: CallbackQuery, match: Any) -> None:
        if (
            not is_private_callback(query)
            or not users.can_access_settings_menu(query.from_user.id)
            or not users.can_access_time_zone_menu(query.from_user.id)
        ):
            await query.answer(
                text=t(users.get_language(query.from_user.id), "accessDenied"), show_alert=True
            )
            return
        message = callback_message(query)
        if message is None:
            await query.answer(show_alert=True)
            return
        pending_time_zone_inputs[query.from_user.id] = PendingTimeZoneInput(
            chat_id=message.chat.id, message_id=message.message_id
        )
        language = users.get_language(query.from_user.id)
        await message.reply(
            t(language, "timeZoneInputPrompt"),
            reply_markup=ForceReply(selective=True),
        )
        await query.answer()

    async def receive_text(message: Message, bot: Any) -> None:
        if message.from_user is None or message.text is None:
            return
        pending = pending_time_zone_inputs.get(message.from_user.id)
        if pending is None:
            return

        language = users.get_language(message.from_user.id)
        if not users.can_access_settings_menu(
            message.from_user.id
        ) or not users.can_access_time_zone_menu(message.from_user.id):
            pending_time_zone_inputs.pop(message.from_user.id, None)
            await message.answer(t(language, "accessDenied"))
            return
        try:
            users.set_time_zone(message.from_user.id, message.text.strip())
        except Exception:
            await message.answer(t(language, "timeZoneInputInvalid"))
            return
        pending_time_zone_inputs.pop(message.from_user.id, None)
        zone = users.get_time_zone(message.from_user.id)
        await bot.edit_message_text(
            chat_id=pending.chat_id,
            message_id=pending.message_id,
            text=t(language, "timeZoneText", {"zone": zone}),
            reply_markup=time_zone_keyboard(zone, language).build(),
        )
        await message.answer(t(language, "timezoneSaved", {"zone": zone}))

    add_callback_handler(router, "settings:timezone:custom", request_custom)
    router.message.register(receive_text, PendingTimeZoneInputFilter())
