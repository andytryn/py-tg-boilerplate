from collections.abc import Awaitable, Callable

from aiogram import Router

from src.application.user_service import UserService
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
    router: Router,
    users: UserService,
    on_restart: Callable[[], Awaitable[None]],
    on_shutdown: Callable[[], Awaitable[None]],
) -> None:
    register_catalog_input_handler(router, users)
    register_admin_home_handlers(router, users)
    register_user_handlers(router, users)
    register_catalog_handlers(router, users)
    register_bot_handlers(router, users, on_restart, on_shutdown)
