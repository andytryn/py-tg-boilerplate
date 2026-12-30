from typing import Any

from src.application.user_service import UserService
from src.presentation.telegram.admin.keyboards import admin_home_keyboard
from src.presentation.telegram.i18n import t
from src.presentation.telegram.shared import is_private_chat


async def show_admin_home(update: Any, users: UserService) -> None:
    query = update.callback_query
    actor = update.effective_user
    if actor is None or not is_private_chat(update) or not users.can_access_admin_panel(actor.id):
        language = users.get_language(actor.id) if actor is not None else "id"
        await query.answer(text=t(language, "accessDenied"), show_alert=True)
        return
    language = users.get_language(actor.id)
    keyboard = admin_home_keyboard(
        language,
        {
            "users": users.can_access_user_menu(actor.id),
            "roles": users.can_access_role_menu(actor.id),
            "permissions": users.can_access_permission_menu(actor.id),
            "bot": users.can_access_bot_menu(actor.id),
        },
    )
    await query.edit_message_text(t(language, "adminHome"), reply_markup=keyboard.build())
    await query.answer()
