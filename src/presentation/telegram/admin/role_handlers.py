from typing import Any

from src.domain.user import PERMISSIONS
from src.presentation.telegram.admin.catalog import show_role_detail, show_roles
from src.presentation.telegram.admin.catalog_input import request_catalog_input
from src.presentation.telegram.admin.shared import add_main_menu_button, language_for
from src.presentation.telegram.callback_registration import add_callback_handler
from src.presentation.telegram.i18n import t
from src.presentation.telegram.keyboard import InlineKeyboard
from src.presentation.telegram.shared import is_private_chat


def register_role_handlers(application: Any, users: Any) -> None:
    async def roles(update: Any, context: Any) -> None:
        await show_roles(update, users)

    async def create_role(update: Any, context: Any) -> None:
        await request_catalog_input(update, users, "role")

    async def edit_role(update: Any, context: Any) -> None:
        role_id = int(context.match.group(1))  # type: ignore[union-attr]
        await request_catalog_input(update, users, "role", role_id)

    async def delete_role(update: Any, context: Any) -> None:
        query = update.callback_query
        actor = update.effective_user
        if (
            actor is None
            or not is_private_chat(update)
            or not users.can_access_role_detail(actor.id)
            or not users.has_permission(actor.id, PERMISSIONS.MENU_ROLE_INPUT)
        ):
            await query.answer(
                text=t(language_for(update, users), "rolePermissionManage"), show_alert=True
            )
            return
        role = users.find_role(
            actor.id,
            int(context.match.group(1)),
            PERMISSIONS.MENU_ROLE_DETAIL,  # type: ignore[union-attr]
        )
        if role is None:
            await query.answer(text=t(language_for(update, users), "roleNotFound"), show_alert=True)
            return
        language = users.get_language(actor.id)
        keyboard = (
            InlineKeyboard()
            .text(t(language, "roleDelete"), f"admin:roles:delete:confirm:{role.id}")
            .row()
            .text(t(language, "back"), f"admin:roles:detail:{role.id}")
        )
        add_main_menu_button(keyboard, language)
        await query.edit_message_text(
            t(language, "roleDeleteConfirm"), reply_markup=keyboard.build()
        )
        await query.answer()

    async def confirm_delete_role(update: Any, context: Any) -> None:
        query = update.callback_query
        actor = update.effective_user
        if (
            actor is None
            or not is_private_chat(update)
            or not users.can_access_role_detail(actor.id)
        ):
            await query.answer(
                text=t(language_for(update, users), "rolePermissionManage"), show_alert=True
            )
            return
        try:
            users.delete_role(actor.id, int(context.match.group(1)))  # type: ignore[union-attr]
            await show_roles(update, users)
            await query.answer(text=t(language_for(update, users), "catalogDeleted"))
        except Exception:
            await query.answer(text=t(language_for(update, users), "actionFailed"), show_alert=True)

    async def role_detail(update: Any, context: Any) -> None:
        await show_role_detail(update, users, int(context.match.group(1)))  # type: ignore[union-attr]

    add_callback_handler(application, "admin:roles", roles)
    add_callback_handler(application, "admin:roles:create", create_role)
    add_callback_handler(application, r"^admin:roles:edit:(\d+)$", edit_role)
    add_callback_handler(application, r"^admin:roles:delete:(\d+)$", delete_role)
    add_callback_handler(application, r"^admin:roles:delete:confirm:(\d+)$", confirm_delete_role)
    add_callback_handler(application, r"^admin:roles:detail:(\d+)$", role_detail)
