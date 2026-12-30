from typing import Any

from src.presentation.telegram.admin.home import show_admin_home
from src.presentation.telegram.admin.users import show_user_categories
from src.presentation.telegram.callback_registration import add_callback_handler


def register_admin_home_handlers(application: Any, users: Any) -> None:
    async def home(update: Any, context: Any) -> None:
        await show_admin_home(update, users)

    async def user_categories(update: Any, context: Any) -> None:
        await show_user_categories(update, users)

    add_callback_handler(application, "admin:home", home)
    add_callback_handler(application, "admin:users", user_categories)
