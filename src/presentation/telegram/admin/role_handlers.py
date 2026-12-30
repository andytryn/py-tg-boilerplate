from typing import Any

from aiogram import Router
from aiogram.types import CallbackQuery

from src.application.user_service import UserService
from src.domain.user import PERMISSIONS
from src.presentation.telegram.admin.catalog import show_role_detail, show_roles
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


def register_role_handlers(router: Router, users: UserService) -> None:
    async def roles(query: CallbackQuery, match: Any) -> None:
        await show_roles(query, users)

    async def create_role(query: CallbackQuery, match: Any) -> None:
        await request_catalog_input(query, users, "role")

    async def edit_role(query: CallbackQuery, match: Any) -> None:
        await request_catalog_input(query, users, "role", int(match.group(1)))

    async def delete_role(query: CallbackQuery, match: Any) -> None:
        if (
            not is_private_callback(query)
            or callback_message(query) is None
            or not users.can_access_role_detail(query.from_user.id)
            or not users.has_permission(query.from_user.id, PERMISSIONS.MENU_ROLE_INPUT)
        ):
            await query.answer(
                text=t(language_for(query, users), "rolePermissionManage"), show_alert=True
            )
            return
        role = users.find_role(
            query.from_user.id, int(match.group(1)), PERMISSIONS.MENU_ROLE_DETAIL
        )
        if role is None:
            await query.answer(text=t(language_for(query, users), "roleNotFound"), show_alert=True)
            return
        language = users.get_language(query.from_user.id)
        keyboard = (
            InlineKeyboard()
            .text(t(language, "roleDelete"), f"admin:roles:delete:confirm:{role.id}")
            .row()
            .text(t(language, "back"), f"admin:roles:detail:{role.id}")
        )
        add_main_menu_button(keyboard, language)
        await edit_callback_message(
            query, t(language, "roleDeleteConfirm"), reply_markup=keyboard.build()
        )
        await query.answer()

    async def confirm_delete_role(query: CallbackQuery, match: Any) -> None:
        if not is_private_callback(query) or not users.can_access_role_detail(query.from_user.id):
            await query.answer(
                text=t(language_for(query, users), "rolePermissionManage"), show_alert=True
            )
            return
        try:
            users.delete_role(query.from_user.id, int(match.group(1)))
            await show_roles(query, users)
            await query.answer(text=t(language_for(query, users), "catalogDeleted"))
        except Exception:
            await query.answer(text=t(language_for(query, users), "actionFailed"), show_alert=True)

    async def role_detail(query: CallbackQuery, match: Any) -> None:
        await show_role_detail(query, users, int(match.group(1)))

    add_callback_handler(router, "admin:roles", roles)
    add_callback_handler(router, "admin:roles:create", create_role)
    add_callback_handler(router, r"^admin:roles:edit:(\d+)$", edit_role)
    add_callback_handler(router, r"^admin:roles:delete:(\d+)$", delete_role)
    add_callback_handler(router, r"^admin:roles:delete:confirm:(\d+)$", confirm_delete_role)
    add_callback_handler(router, r"^admin:roles:detail:(\d+)$", role_detail)
