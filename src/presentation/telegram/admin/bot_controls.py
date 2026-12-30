import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import Router
from aiogram.types import CallbackQuery

from src.application.user_service import UserService
from src.presentation.telegram.admin.shared import add_main_menu_button
from src.presentation.telegram.callback_registration import add_callback_handler
from src.presentation.telegram.i18n import t
from src.presentation.telegram.keyboard import InlineKeyboard
from src.presentation.telegram.shared import (
    callback_message,
    edit_callback_message,
    is_private_callback,
)


async def show_bot_settings(query: CallbackQuery, users: UserService) -> None:
    if (
        not is_private_callback(query)
        or callback_message(query) is None
        or not users.can_access_bot_menu(query.from_user.id)
    ):
        await query.answer(
            text=t(users.get_language(query.from_user.id), "onlySuperAdmin"), show_alert=True
        )
        return
    language = users.get_language(query.from_user.id)
    keyboard = InlineKeyboard()
    if users.has_permission(query.from_user.id, "bot:restart"):
        keyboard.text(t(language, "restart"), "admin:restart")
    if users.has_permission(query.from_user.id, "bot:shutdown"):
        keyboard.text(t(language, "shutdown"), "admin:shutdown")
    keyboard.row().text(t(language, "back"), "admin:home")
    add_main_menu_button(keyboard, language)
    await edit_callback_message(
        query, t(language, "botSettingsTitle"), reply_markup=keyboard.build()
    )
    await query.answer()


def register_confirm_action(
    router: Router,
    users: UserService,
    action: str,
    callback: Callable[[], Awaitable[None]],
) -> None:
    def can_perform_action(telegram_id: int) -> bool:
        try:
            users.require_bot_action(telegram_id, action)
            return True
        except Exception:
            return False

    async def request_confirmation(query: CallbackQuery, match: Any) -> None:
        if (
            not is_private_callback(query)
            or callback_message(query) is None
            or not can_perform_action(query.from_user.id)
        ):
            await query.answer(
                text=t(users.get_language(query.from_user.id), "onlySuperAdmin"), show_alert=True
            )
            return
        language = users.get_language(query.from_user.id)
        is_restart = action == "restart"
        keyboard = (
            InlineKeyboard()
            .text(
                t(language, "confirmRestart" if is_restart else "confirmShutdown"),
                f"admin:{action}:confirm",
            )
            .row()
            .text(t(language, "back"), "admin:bot")
        )
        add_main_menu_button(keyboard, language)
        await edit_callback_message(
            query,
            t(language, "confirm" if is_restart else "confirmStop"),
            reply_markup=keyboard.build(),
        )
        await query.answer()

    async def confirm(query: CallbackQuery, match: Any) -> None:
        if (
            not is_private_callback(query)
            or callback_message(query) is None
            or not can_perform_action(query.from_user.id)
        ):
            await query.answer(
                text=t(users.get_language(query.from_user.id), "onlySuperAdmin"), show_alert=True
            )
            return
        language = users.get_language(query.from_user.id)
        await edit_callback_message(
            query, t(language, "restarting" if action == "restart" else "shuttingDown")
        )
        await query.answer()

        async def run_later() -> None:
            await asyncio.sleep(0.1)
            await callback()

        asyncio.create_task(run_later())

    add_callback_handler(router, f"admin:{action}", request_confirmation)
    add_callback_handler(router, f"admin:{action}:confirm", confirm)
