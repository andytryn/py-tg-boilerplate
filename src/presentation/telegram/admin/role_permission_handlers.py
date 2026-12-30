from typing import Any

from src.domain.user import PERMISSIONS
from src.presentation.telegram.admin.catalog import show_role_detail
from src.presentation.telegram.admin.shared import language_for
from src.presentation.telegram.callback_registration import add_callback_handler
from src.presentation.telegram.i18n import t
from src.presentation.telegram.shared import is_private_chat


def register_role_permission_handlers(application: Any, users: Any) -> None:
    async def toggle_role_permission(update: Any, context: Any) -> None:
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
            role_id = int(context.match.group(1))  # type: ignore[union-attr]
            permission_id = int(context.match.group(2))  # type: ignore[union-attr]
            role = users.find_role(actor.id, role_id, PERMISSIONS.MENU_ROLE_DETAIL)
            permission = users.find_permission(
                actor.id, permission_id, PERMISSIONS.MENU_ROLE_DETAIL
            )
            if role is None or permission is None:
                raise ValueError("Unknown role permission.")
            users.set_role_permission_by_id(
                actor.id,
                role_id,
                permission_id,
                permission.name not in role.permissions,
            )
            await show_role_detail(update, users, role_id)
        except Exception:
            await query.answer(text=t(language_for(update, users), "actionFailed"), show_alert=True)

    async def permissions_locked(update: Any, context: Any) -> None:
        await update.callback_query.answer(
            text=t(language_for(update, users), "rolePermissionManage"), show_alert=True
        )

    async def roles_locked(update: Any, context: Any) -> None:
        language = language_for(update, users)
        await update.callback_query.answer(text=t(language, "roleLocked"), show_alert=True)

    add_callback_handler(application, r"^admin:roleperm:(\d+):(\d+)$", toggle_role_permission)
    add_callback_handler(application, "admin:permissions:locked", permissions_locked)
    add_callback_handler(application, "admin:roles:locked", roles_locked)
