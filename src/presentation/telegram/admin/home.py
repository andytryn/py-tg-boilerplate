from aiogram.types import CallbackQuery

from src.application.user_service import UserService
from src.presentation.telegram.admin.keyboards import admin_home_keyboard
from src.presentation.telegram.i18n import t
from src.presentation.telegram.shared import (
    callback_message,
    edit_callback_message,
    is_private_callback,
)


async def show_admin_home(query: CallbackQuery, users: UserService) -> None:
    if (
        not is_private_callback(query)
        or callback_message(query) is None
        or not users.can_access_admin_panel(query.from_user.id)
    ):
        await query.answer(
            text=t(users.get_language(query.from_user.id), "accessDenied"), show_alert=True
        )
        return
    language = users.get_language(query.from_user.id)
    keyboard = admin_home_keyboard(
        language,
        {
            "users": users.can_access_user_menu(query.from_user.id),
            "roles": users.can_access_role_menu(query.from_user.id),
            "permissions": users.can_access_permission_menu(query.from_user.id),
            "bot": users.can_access_bot_menu(query.from_user.id),
        },
    )
    await edit_callback_message(query, t(language, "adminHome"), reply_markup=keyboard.build())
    await query.answer()
