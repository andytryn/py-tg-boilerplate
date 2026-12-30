from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import Router
from aiogram.types import CallbackQuery

from src.application.user_service import UserService
from src.presentation.telegram.admin.bot_controls import (
    register_confirm_action,
    show_bot_settings,
)
from src.presentation.telegram.callback_registration import add_callback_handler


def register_bot_handlers(
    router: Router,
    users: UserService,
    on_restart: Callable[[], Awaitable[None]],
    on_shutdown: Callable[[], Awaitable[None]],
) -> None:
    async def bot_settings(query: CallbackQuery, match: Any) -> None:
        await show_bot_settings(query, users)

    add_callback_handler(router, "admin:bot", bot_settings)
    register_confirm_action(router, users, "restart", on_restart)
    register_confirm_action(router, users, "shutdown", on_shutdown)
