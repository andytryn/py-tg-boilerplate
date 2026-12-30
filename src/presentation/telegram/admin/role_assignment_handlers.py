from typing import Any

from src.domain.user import PERMISSIONS
from src.presentation.telegram.admin.formatting import is_assignable_role_name
from src.presentation.telegram.admin.shared import language_for
from src.presentation.telegram.admin.users import show_user_roles
from src.presentation.telegram.callback_registration import add_callback_handler
from src.presentation.telegram.i18n import t
from src.presentation.telegram.notifications import notify_user
from src.presentation.telegram.shared import is_private_chat


def register_role_assignment_handlers(application: Any, users: Any) -> None:
    async def user_roles(update: Any, context: Any) -> None:
        telegram_id = int(context.match.group(1))  # type: ignore[union-attr]
        page = int(context.match.group(2))  # type: ignore[union-attr]
        await show_user_roles(update, users, telegram_id, page)

    async def assign_role(update: Any, context: Any) -> None:
        query = update.callback_query
        actor = update.effective_user
        if (
            actor is None
            or not is_private_chat(update)
            or not users.can_assign_user_roles(actor.id)
        ):
            await query.answer(
                text=t(language_for(update, users), "rolePermissionManage"), show_alert=True
            )
            return
        role_id = int(context.match.group(1))  # type: ignore[union-attr]
        telegram_id = int(context.match.group(2))  # type: ignore[union-attr]
        page = int(context.match.group(3))  # type: ignore[union-attr]
        try:
            role = users.find_role(actor.id, role_id, PERMISSIONS.MENU_USERS)
            if role is None or not is_assignable_role_name(role.name):
                raise ValueError("Role cannot be assigned.")
            enabled = role_id not in users.list_assigned_roles(actor.id, telegram_id)
            users.assign_role(actor.id, telegram_id, role_id)
            await notify_user(
                context,
                telegram_id,
                "role_grant" if enabled else "role_revoke",
                users.get_language(telegram_id),
                role.name,
            )
            await show_user_roles(update, users, telegram_id, page, False)
            language = language_for(update, users)
            action_label = t(language, "granted" if enabled else "revoked")
            await query.answer(
                text=t(
                    language,
                    "roleAssigned",
                    {"id": telegram_id, "role": role.name, "action": action_label},
                )
            )
        except Exception:
            await query.answer(text=t(language_for(update, users), "actionFailed"), show_alert=True)

    add_callback_handler(application, r"^admin:userroles:(\d+):(\d+)$", user_roles)
    add_callback_handler(application, r"^admin:userrole:(\d+):(\d+):(\d+)$", assign_role)
