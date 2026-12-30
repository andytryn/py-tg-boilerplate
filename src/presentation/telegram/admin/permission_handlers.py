from typing import Any

from src.domain.user import PERMISSION_VALUES, PERMISSIONS
from src.presentation.telegram.admin.catalog import show_permissions
from src.presentation.telegram.admin.catalog_input import request_catalog_input
from src.presentation.telegram.admin.shared import add_main_menu_button, language_for
from src.presentation.telegram.callback_registration import add_callback_handler
from src.presentation.telegram.i18n import t
from src.presentation.telegram.keyboard import InlineKeyboard
from src.presentation.telegram.shared import is_private_chat


def register_permission_handlers(application: Any, users: Any) -> None:
    async def permissions(update: Any, context: Any) -> None:
        await show_permissions(update, users)

    async def create_permission(update: Any, context: Any) -> None:
        await request_catalog_input(update, users, "permission")

    async def edit_permission(update: Any, context: Any) -> None:
        permission_id = int(context.match.group(1))  # type: ignore[union-attr]
        await request_catalog_input(update, users, "permission", permission_id)

    async def permission_detail(update: Any, context: Any) -> None:
        query = update.callback_query
        actor = update.effective_user
        if (
            actor is None
            or not is_private_chat(update)
            or not users.can_access_permission_detail(actor.id)
        ):
            await query.answer(
                text=t(language_for(update, users), "rolePermissionManage"), show_alert=True
            )
            return
        permission = users.find_permission(
            actor.id,
            int(context.match.group(1)),  # type: ignore[union-attr]
            PERMISSIONS.MENU_PERMISSION_DETAIL,
        )
        if permission is None:
            await query.answer(text=t(language_for(update, users), "actionFailed"), show_alert=True)
            return
        language = users.get_language(actor.id)
        built_in = permission.name in PERMISSION_VALUES
        keyboard = InlineKeyboard()
        if not built_in and users.has_permission(actor.id, PERMISSIONS.MENU_PERMISSION_INPUT):
            keyboard.text(
                t(language, "permissionEdit"), f"admin:permissions:edit:{permission.id}"
            ).text(
                t(language, "permissionDelete"), f"admin:permissions:delete:{permission.id}"
            ).row()
        keyboard.text(t(language, "back"), "admin:permissions")
        add_main_menu_button(keyboard, language)
        await query.edit_message_text(
            f"{permission.name}\n\n{permission.description}",
            reply_markup=keyboard.build(),
        )
        await query.answer()

    async def delete_permission(update: Any, context: Any) -> None:
        query = update.callback_query
        actor = update.effective_user
        if (
            actor is None
            or not is_private_chat(update)
            or not users.can_access_permission_detail(actor.id)
            or not users.has_permission(actor.id, PERMISSIONS.MENU_PERMISSION_INPUT)
        ):
            await query.answer(
                text=t(language_for(update, users), "rolePermissionManage"), show_alert=True
            )
            return
        permission_id = int(context.match.group(1))  # type: ignore[union-attr]
        language = users.get_language(actor.id)
        keyboard = (
            InlineKeyboard()
            .text(
                t(language, "permissionDelete"),
                f"admin:permissions:delete:confirm:{permission_id}",
            )
            .row()
            .text(t(language, "back"), f"admin:permissions:detail:{permission_id}")
        )
        add_main_menu_button(keyboard, language)
        await query.edit_message_text(
            t(language, "permissionDeleteConfirm"), reply_markup=keyboard.build()
        )
        await query.answer()

    async def confirm_delete_permission(update: Any, context: Any) -> None:
        query = update.callback_query
        actor = update.effective_user
        if (
            actor is None
            or not is_private_chat(update)
            or not users.can_access_permission_detail(actor.id)
            or not users.has_permission(actor.id, PERMISSIONS.MENU_PERMISSION_INPUT)
        ):
            await query.answer(
                text=t(language_for(update, users), "rolePermissionManage"), show_alert=True
            )
            return
        try:
            users.delete_permission(actor.id, int(context.match.group(1)))  # type: ignore[union-attr]
            await show_permissions(update, users)
            await query.answer(text=t(language_for(update, users), "catalogDeleted"))
        except Exception:
            await query.answer(text=t(language_for(update, users), "actionFailed"), show_alert=True)

    add_callback_handler(application, "admin:permissions", permissions)
    add_callback_handler(application, "admin:permissions:create", create_permission)
    add_callback_handler(application, r"^admin:permissions:edit:(\d+)$", edit_permission)
    add_callback_handler(application, r"^admin:permissions:detail:(\d+)$", permission_detail)
    add_callback_handler(application, r"^admin:permissions:delete:(\d+)$", delete_permission)
    add_callback_handler(
        application, r"^admin:permissions:delete:confirm:(\d+)$", confirm_delete_permission
    )
