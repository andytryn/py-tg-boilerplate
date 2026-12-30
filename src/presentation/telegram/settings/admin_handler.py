from typing import Any

from src.presentation.telegram.callback_registration import add_callback_handler
from src.presentation.telegram.i18n import t
from src.presentation.telegram.settings.keyboards import admin_settings_keyboard
from src.presentation.telegram.shared import is_private_chat


def register_settings_admin_handler(application: Any, users: Any) -> None:
    async def open_admin(update: Any, context: Any) -> None:
        query = update.callback_query
        user = update.effective_user
        if user is None or not is_private_chat(update) or not users.can_access_admin_panel(user.id):
            language = users.get_language(user.id) if user is not None else "id"
            await query.answer(text=t(language, "accessDenied"), show_alert=True)
            return
        language = users.get_language(user.id)
        keyboard = admin_settings_keyboard(
            language,
            {
                "users": users.can_access_user_menu(user.id),
                "roles": users.can_access_role_menu(user.id),
                "permissions": users.can_access_permission_menu(user.id),
                "bot": users.can_access_bot_menu(user.id),
            },
        )
        await query.edit_message_text(t(language, "adminHome"), reply_markup=keyboard.build())
        await query.answer()

    add_callback_handler(application, "settings:admin", open_admin)
