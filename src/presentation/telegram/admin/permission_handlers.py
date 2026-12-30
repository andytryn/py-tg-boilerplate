from typing import Any

from aiogram import Router
from aiogram.types import CallbackQuery

from src.application.user_service import UserService
from src.domain.user import PERMISSION_VALUES, PERMISSIONS
from src.presentation.telegram.admin.catalog import show_permissions
from src.presentation.telegram.admin.catalog_input import request_catalog_input
from src.presentation.telegram.admin.shared import add_main_menu_button, language_for
from src.presentation.telegram.callback_registration import add_callback_handler
from src.presentation.telegram.i18n import t
from src.presentation.telegram.keyboard import InlineKeyboard
from src.presentation.telegram.shared import (
    callback_message,
    edit_callback_message,
    is_private_callback,
)


def register_permission_handlers(router: Router, users: UserService) -> None:
    async def permissions(query: CallbackQuery, match: Any) -> None:
        await show_permissions(query, users)

    async def create_permission(query: CallbackQuery, match: Any) -> None:
        await request_catalog_input(query, users, "permission")

    async def edit_permission(query: CallbackQuery, match: Any) -> None:
        await request_catalog_input(query, users, "permission", int(match.group(1)))

    async def permission_detail(query: CallbackQuery, match: Any) -> None:
        if (
            not is_private_callback(query)
            or callback_message(query) is None
            or not users.can_access_permission_detail(query.from_user.id)
        ):
            await query.answer(
                text=t(language_for(query, users), "rolePermissionManage"), show_alert=True
            )
            return
        permission = users.find_permission(
            query.from_user.id,
            int(match.group(1)),
            PERMISSIONS.MENU_PERMISSION_DETAIL,
        )
        if permission is None:
            await query.answer(text=t(language_for(query, users), "actionFailed"), show_alert=True)
            return
        language = users.get_language(query.from_user.id)
        built_in = permission.name in PERMISSION_VALUES
        keyboard = InlineKeyboard()
        if not built_in and users.has_permission(
            query.from_user.id, PERMISSIONS.MENU_PERMISSION_INPUT
        ):
            keyboard.text(
                t(language, "permissionEdit"), f"admin:permissions:edit:{permission.id}"
            ).text(
                t(language, "permissionDelete"), f"admin:permissions:delete:{permission.id}"
            ).row()
        keyboard.text(t(language, "back"), "admin:permissions")
        add_main_menu_button(keyboard, language)
        await edit_callback_message(
            query,
            f"{permission.name}\n\n{permission.description}",
            reply_markup=keyboard.build(),
        )
        await query.answer()

    async def delete_permission(query: CallbackQuery, match: Any) -> None:
        if (
            not is_private_callback(query)
            or callback_message(query) is None
            or not users.can_access_permission_detail(query.from_user.id)
            or not users.has_permission(query.from_user.id, PERMISSIONS.MENU_PERMISSION_INPUT)
        ):
            await query.answer(
                text=t(language_for(query, users), "rolePermissionManage"), show_alert=True
            )
            return
        permission_id = int(match.group(1))
        language = users.get_language(query.from_user.id)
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
        await edit_callback_message(
            query, t(language, "permissionDeleteConfirm"), reply_markup=keyboard.build()
        )
        await query.answer()

    async def confirm_delete_permission(query: CallbackQuery, match: Any) -> None:
        if (
            not is_private_callback(query)
            or not users.can_access_permission_detail(query.from_user.id)
            or not users.has_permission(query.from_user.id, PERMISSIONS.MENU_PERMISSION_INPUT)
        ):
            await query.answer(
                text=t(language_for(query, users), "rolePermissionManage"), show_alert=True
            )
            return
        try:
            users.delete_permission(query.from_user.id, int(match.group(1)))
            await show_permissions(query, users)
            await query.answer(text=t(language_for(query, users), "catalogDeleted"))
        except Exception:
            await query.answer(text=t(language_for(query, users), "actionFailed"), show_alert=True)

    add_callback_handler(router, "admin:permissions", permissions)
    add_callback_handler(router, "admin:permissions:create", create_permission)
    add_callback_handler(router, r"^admin:permissions:edit:(\d+)$", edit_permission)
    add_callback_handler(router, r"^admin:permissions:detail:(\d+)$", permission_detail)
    add_callback_handler(router, r"^admin:permissions:delete:(\d+)$", delete_permission)
    add_callback_handler(
        router, r"^admin:permissions:delete:confirm:(\d+)$", confirm_delete_permission
    )
