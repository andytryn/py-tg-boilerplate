from typing import Any

from aiogram import Router
from aiogram.types import CallbackQuery

from src.application.user_service import UserService
from src.presentation.telegram.admin.home import show_admin_home
from src.presentation.telegram.admin.users import show_user_categories
from src.presentation.telegram.callback_registration import add_callback_handler


def register_admin_home_handlers(router: Router, users: UserService) -> None:
    async def home(query: CallbackQuery, match: Any) -> None:
        await show_admin_home(query, users)

    async def user_categories(query: CallbackQuery, match: Any) -> None:
        await show_user_categories(query, users)

    add_callback_handler(router, "admin:home", home)
    add_callback_handler(router, "admin:users", user_categories)
