from typing import Any

from aiogram import Router
from aiogram.types import CallbackQuery

from src.application.user_service import UserService
from src.domain.user import PERMISSIONS
from src.presentation.telegram.admin.formatting import is_assignable_role_name
from src.presentation.telegram.admin.shared import language_for
from src.presentation.telegram.admin.users import show_user_roles
from src.presentation.telegram.callback_registration import add_callback_handler
from src.presentation.telegram.i18n import t
from src.presentation.telegram.notifications import notify_user
from src.presentation.telegram.shared import is_private_callback


def register_role_assignment_handlers(router: Router, users: UserService) -> None:
    async def user_roles(query: CallbackQuery, match: Any) -> None:
        telegram_id = int(match.group(1))
        page = int(match.group(2))
        await show_user_roles(query, users, telegram_id, page)

    async def assign_role(query: CallbackQuery, match: Any) -> None:
        if not is_private_callback(query) or not users.can_assign_user_roles(query.from_user.id):
            await query.answer(
                text=t(language_for(query, users), "rolePermissionManage"), show_alert=True
            )
            return
        role_id = int(match.group(1))
        telegram_id = int(match.group(2))
        page = int(match.group(3))
        try:
            role = users.find_role(query.from_user.id, role_id, PERMISSIONS.MENU_USERS)
            if role is None or not is_assignable_role_name(role.name):
                raise ValueError("Role cannot be assigned.")
            enabled = role_id not in users.list_assigned_roles(query.from_user.id, telegram_id)
            users.assign_role(query.from_user.id, telegram_id, role_id)
            if query.bot is not None:
                await notify_user(
                    query.bot,
                    telegram_id,
                    "role_grant" if enabled else "role_revoke",
                    users.get_language(telegram_id),
                    role.name,
                )
            await show_user_roles(query, users, telegram_id, page, False)
            language = language_for(query, users)
            action_label = t(language, "granted" if enabled else "revoked")
            await query.answer(
                text=t(
                    language,
                    "roleAssigned",
                    {"id": telegram_id, "role": role.name, "action": action_label},
                )
            )
        except Exception:
            await query.answer(text=t(language_for(query, users), "actionFailed"), show_alert=True)

    add_callback_handler(router, r"^admin:userroles:(\d+):(\d+)$", user_roles)
    add_callback_handler(router, r"^admin:userrole:(\d+):(\d+):(\d+)$", assign_role)
