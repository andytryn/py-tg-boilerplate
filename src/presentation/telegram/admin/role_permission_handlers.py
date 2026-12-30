from typing import Any

from aiogram import Router
from aiogram.types import CallbackQuery

from src.application.user_service import UserService
from src.domain.user import PERMISSIONS
from src.presentation.telegram.admin.catalog import show_role_detail
from src.presentation.telegram.admin.shared import language_for
from src.presentation.telegram.callback_registration import add_callback_handler
from src.presentation.telegram.i18n import t
from src.presentation.telegram.shared import is_private_callback


def register_role_permission_handlers(router: Router, users: UserService) -> None:
    async def toggle_role_permission(query: CallbackQuery, match: Any) -> None:
        if not is_private_callback(query) or not users.can_access_role_detail(query.from_user.id):
            await query.answer(
                text=t(language_for(query, users), "rolePermissionManage"), show_alert=True
            )
            return
        try:
            role_id = int(match.group(1))
            permission_id = int(match.group(2))
            role = users.find_role(query.from_user.id, role_id, PERMISSIONS.MENU_ROLE_DETAIL)
            permission = users.find_permission(
                query.from_user.id, permission_id, PERMISSIONS.MENU_ROLE_DETAIL
            )
            if role is None or permission is None:
                raise ValueError("Unknown role permission.")
            users.set_role_permission_by_id(
                query.from_user.id,
                role_id,
                permission_id,
                permission.name not in role.permissions,
            )
            await show_role_detail(query, users, role_id)
        except Exception:
            await query.answer(text=t(language_for(query, users), "actionFailed"), show_alert=True)

    async def permissions_locked(query: CallbackQuery, match: Any) -> None:
        await query.answer(
            text=t(language_for(query, users), "rolePermissionManage"), show_alert=True
        )

    async def roles_locked(query: CallbackQuery, match: Any) -> None:
        language = language_for(query, users)
        await query.answer(text=t(language, "roleLocked"), show_alert=True)

    add_callback_handler(router, r"^admin:roleperm:(\d+):(\d+)$", toggle_role_permission)
    add_callback_handler(router, "admin:permissions:locked", permissions_locked)
    add_callback_handler(router, "admin:roles:locked", roles_locked)
