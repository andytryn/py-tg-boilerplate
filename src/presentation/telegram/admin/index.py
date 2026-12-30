from collections.abc import Awaitable, Callable
from typing import Any

from src.presentation.telegram.admin.bot_handlers import register_bot_handlers
from src.presentation.telegram.admin.catalog_handlers import register_catalog_handlers
from src.presentation.telegram.admin.catalog_input import (
    cancel_pending_admin_input,
    register_catalog_input_handler,
)
from src.presentation.telegram.admin.home_handlers import register_admin_home_handlers
from src.presentation.telegram.admin.user_handlers import register_user_handlers

__all__ = ["cancel_pending_admin_input", "register_admin_menu"]


def register_admin_menu(
    application: Any,
    users: Any,
    on_restart: Callable[[], Awaitable[None]],
    on_shutdown: Callable[[], Awaitable[None]],
) -> None:
    register_catalog_input_handler(application, users)
    register_admin_home_handlers(application, users)
    register_user_handlers(application, users)
    register_catalog_handlers(application, users)
    register_bot_handlers(application, users, on_restart, on_shutdown)
