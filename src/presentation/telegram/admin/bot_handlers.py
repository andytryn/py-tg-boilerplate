from collections.abc import Awaitable, Callable
from typing import Any

from src.presentation.telegram.admin.bot_controls import (
    register_confirm_action,
    show_bot_settings,
)
from src.presentation.telegram.callback_registration import add_callback_handler


def register_bot_handlers(
    application: Any,
    users: Any,
    on_restart: Callable[[], Awaitable[None]],
    on_shutdown: Callable[[], Awaitable[None]],
) -> None:
    async def bot_settings(update: Any, context: Any) -> None:
        await show_bot_settings(update, users)

    add_callback_handler(application, "admin:bot", bot_settings)
    register_confirm_action(application, users, "restart", on_restart)
    register_confirm_action(application, users, "shutdown", on_shutdown)
