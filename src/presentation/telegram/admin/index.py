from collections.abc import Awaitable, Callable

from aiogram import Router

from src.application.user_service import UserService
from src.presentation.telegram.admin.bot_handlers import register_bot_handlers
from src.presentation.telegram.admin.catalog_handlers import register_catalog_handlers
from src.presentation.telegram.admin.catalog_input import (
    cancel_pending_admin_input as cancel_pending_catalog_input,
)
from src.presentation.telegram.admin.catalog_input import register_catalog_input_handler
from src.presentation.telegram.admin.database_handlers import (
    cancel_pending_database_import,
    register_database_handlers,
)
from src.presentation.telegram.admin.home_handlers import register_admin_home_handlers
from src.presentation.telegram.admin.terminal_handlers import register_terminal_handlers
from src.presentation.telegram.admin.uninstall_handlers import register_uninstall_handlers
from src.presentation.telegram.admin.update_handlers import register_update_handlers
from src.presentation.telegram.admin.user_handlers import register_user_handlers

__all__ = ["cancel_pending_admin_input", "register_admin_menu"]


def cancel_pending_admin_input(telegram_id: int) -> bool:
    return cancel_pending_catalog_input(telegram_id) or cancel_pending_database_import(telegram_id)


def register_admin_menu(
    router: Router,
    users: UserService,
    on_restart: Callable[[], Awaitable[None]],
    on_shutdown: Callable[[], Awaitable[None]],
    on_process_restart: Callable[[], Awaitable[None]] | None = None,
) -> None:
    register_catalog_input_handler(router, users)
    register_admin_home_handlers(router, users)
    register_user_handlers(router, users)
    register_catalog_handlers(router, users)
    register_bot_handlers(router, users, on_restart, on_shutdown)
    register_database_handlers(router, users)
    register_terminal_handlers(router, users)
    register_uninstall_handlers(router, users)
    register_update_handlers(router, users, on_process_restart)
