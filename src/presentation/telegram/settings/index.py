from typing import Any

from src.presentation.telegram.admin.index import cancel_pending_admin_input
from src.presentation.telegram.settings.admin_handler import register_settings_admin_handler
from src.presentation.telegram.settings.callback_handlers import (
    register_settings_callback_handlers,
)
from src.presentation.telegram.settings.timezone_input import (
    cancel_pending_time_zone_input,
    register_time_zone_input_handlers,
)


def cancel_pending_input(telegram_id: int) -> bool:
    return cancel_pending_time_zone_input(telegram_id) or cancel_pending_admin_input(telegram_id)


def register_settings_menu(application: Any, users: Any) -> None:
    register_settings_callback_handlers(application, users)
    register_settings_admin_handler(application, users)
    register_time_zone_input_handlers(application, users)
