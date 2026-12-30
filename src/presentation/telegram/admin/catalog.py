from typing import Any

from src.application.user_service import UserService
from src.domain.user import PERMISSIONS
from src.presentation.telegram.admin.formatting import is_assignable_role_name
from src.presentation.telegram.admin.shared import add_main_menu_button, language_for
from src.presentation.telegram.i18n import t
from src.presentation.telegram.keyboard import InlineKeyboard
from src.presentation.telegram.shared import is_private_chat


async def show_roles(update: Any, users: UserService) -> None:
    query = update.callback_query
    actor = update.effective_user
    if actor is None or not is_private_chat(update) or not users.can_access_role_menu(actor.id):
        await query.answer(
            text=t(language_for(update, users), "rolePermissionManage"), show_alert=True
        )
        return
    language = users.get_language(actor.id)
    roles = users.list_roles(actor.id)
    keyboard = InlineKeyboard()
    for role in roles:
        icon = "👑" if role.name == "super_admin" else "🎭"
        target = (
            f"admin:roles:detail:{role.id}"
            if users.can_access_role_detail(actor.id)
            else "admin:roles:locked"
        )
        keyboard.text(
            f"{icon} {role.name} · {users.count_role_members(actor.id, role.id)}",
            target,
        ).row()
    if users.has_permission(actor.id, PERMISSIONS.MENU_ROLE_INPUT):
        keyboard.text(t(language, "roleCreate"), "admin:roles:create").row()
    keyboard.text(t(language, "back"), "admin:home")
    add_main_menu_button(keyboard, language)
    text = (
        f"{t(language, 'rolesTitle')}\n\n{t(language, 'roleEmpty')}"
        if not roles
        else t(language, "rolesTitle")
    )
    await query.edit_message_text(text, reply_markup=keyboard.build())
    await query.answer()


async def show_role_detail(update: Any, users: UserService, role_id: int) -> None:
    query = update.callback_query
    actor = update.effective_user
    if actor is None or not is_private_chat(update) or not users.can_access_role_detail(actor.id):
        await query.answer(
            text=t(language_for(update, users), "rolePermissionManage"), show_alert=True
        )
        return
    language = users.get_language(actor.id)
    role = users.find_role(actor.id, role_id, PERMISSIONS.MENU_ROLE_DETAIL)
    if role is None:
        await query.answer(text=t(language, "roleNotFound"), show_alert=True)
        return
    keyboard = InlineKeyboard()
    for permission in users.list_permissions(actor.id, PERMISSIONS.MENU_ROLE_DETAIL):
        keyboard.text(
            f"{'✅' if permission.name in role.permissions else '▫️'} {permission.name}"[:60],
            "admin:roles:locked"
            if not is_assignable_role_name(role.name)
            else f"admin:roleperm:{role.id}:{permission.id}",
        ).row()
    if is_assignable_role_name(role.name) and users.has_permission(
        actor.id, PERMISSIONS.MENU_ROLE_INPUT
    ):
        keyboard.text(t(language, "roleEdit"), f"admin:roles:edit:{role.id}").text(
            t(language, "roleDelete"), f"admin:roles:delete:{role.id}"
        ).row()
    keyboard.text(t(language, "back"), "admin:roles")
    add_main_menu_button(keyboard, language)
    count = users.count_role_members(actor.id, role.id, PERMISSIONS.MENU_ROLE_DETAIL)
    await query.edit_message_text(
        t(
            language,
            "roleDetail",
            {
                "role": role.name,
                "description": f"{role.description}\n"
                f"{t(language, 'roleMemberCount', {'count': count})}",
            },
        ),
        reply_markup=keyboard.build(),
    )
    await query.answer()


async def show_permissions(update: Any, users: UserService) -> None:
    query = update.callback_query
    actor = update.effective_user
    if (
        actor is None
        or not is_private_chat(update)
        or not users.can_access_permission_menu(actor.id)
    ):
        await query.answer(
            text=t(language_for(update, users), "rolePermissionManage"), show_alert=True
        )
        return
    language = users.get_language(actor.id)
    permissions = users.list_permissions(actor.id)
    keyboard = InlineKeyboard()
    for permission in permissions:
        keyboard.text(
            permission.name,
            f"admin:permissions:detail:{permission.id}"
            if users.can_access_permission_detail(actor.id)
            else "admin:permissions:locked",
        ).row()
    if users.has_permission(actor.id, PERMISSIONS.MENU_PERMISSION_INPUT):
        keyboard.text(t(language, "permissionCreate"), "admin:permissions:create").row()
    keyboard.text(t(language, "back"), "admin:home")
    add_main_menu_button(keyboard, language)
    listing = "\n".join(f"{item.name} — {item.description}" for item in permissions)
    await query.edit_message_text(
        f"{t(language, 'permissionCrudTitle')}\n\n{listing}",
        reply_markup=keyboard.build(),
    )
    await query.answer()
