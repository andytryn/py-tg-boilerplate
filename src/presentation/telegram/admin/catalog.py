from aiogram.types import CallbackQuery

from src.application.user_service import UserService
from src.domain.user import PERMISSIONS
from src.presentation.telegram.admin.formatting import is_assignable_role_name
from src.presentation.telegram.admin.shared import add_main_menu_button, language_for
from src.presentation.telegram.i18n import t
from src.presentation.telegram.keyboard import InlineKeyboard
from src.presentation.telegram.shared import (
    callback_message,
    edit_callback_message,
    is_private_callback,
)


async def show_roles(query: CallbackQuery, users: UserService) -> None:
    if (
        not is_private_callback(query)
        or callback_message(query) is None
        or not users.can_access_role_menu(query.from_user.id)
    ):
        await query.answer(
            text=t(language_for(query, users), "rolePermissionManage"), show_alert=True
        )
        return
    language = users.get_language(query.from_user.id)
    roles = users.list_roles(query.from_user.id)
    keyboard = InlineKeyboard()
    for role in roles:
        icon = "👑" if role.name == "super_admin" else "🎭"
        target = (
            f"admin:roles:detail:{role.id}"
            if users.can_access_role_detail(query.from_user.id)
            else "admin:roles:locked"
        )
        keyboard.text(
            f"{icon} {role.name} · {users.count_role_members(query.from_user.id, role.id)}",
            target,
        ).row()
    if users.has_permission(query.from_user.id, PERMISSIONS.MENU_ROLE_INPUT):
        keyboard.text(t(language, "roleCreate"), "admin:roles:create").row()
    keyboard.text(t(language, "back"), "admin:home")
    add_main_menu_button(keyboard, language)
    text = (
        f"{t(language, 'rolesTitle')}\n\n{t(language, 'roleEmpty')}"
        if not roles
        else t(language, "rolesTitle")
    )
    await edit_callback_message(query, text, reply_markup=keyboard.build())
    await query.answer()


async def show_role_detail(query: CallbackQuery, users: UserService, role_id: int) -> None:
    if (
        not is_private_callback(query)
        or callback_message(query) is None
        or not users.can_access_role_detail(query.from_user.id)
    ):
        await query.answer(
            text=t(language_for(query, users), "rolePermissionManage"), show_alert=True
        )
        return
    language = users.get_language(query.from_user.id)
    role = users.find_role(query.from_user.id, role_id, PERMISSIONS.MENU_ROLE_DETAIL)
    if role is None:
        await query.answer(text=t(language, "roleNotFound"), show_alert=True)
        return
    keyboard = InlineKeyboard()
    for permission in users.list_permissions(query.from_user.id, PERMISSIONS.MENU_ROLE_DETAIL):
        keyboard.text(
            f"{'✅' if permission.name in role.permissions else '▫️'} {permission.name}"[:60],
            "admin:roles:locked"
            if not is_assignable_role_name(role.name)
            else f"admin:roleperm:{role.id}:{permission.id}",
        ).row()
    if is_assignable_role_name(role.name) and users.has_permission(
        query.from_user.id, PERMISSIONS.MENU_ROLE_INPUT
    ):
        keyboard.text(t(language, "roleEdit"), f"admin:roles:edit:{role.id}").text(
            t(language, "roleDelete"), f"admin:roles:delete:{role.id}"
        ).row()
    keyboard.text(t(language, "back"), "admin:roles")
    add_main_menu_button(keyboard, language)
    count = users.count_role_members(query.from_user.id, role.id, PERMISSIONS.MENU_ROLE_DETAIL)
    await edit_callback_message(
        query,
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


async def show_permissions(query: CallbackQuery, users: UserService) -> None:
    if (
        not is_private_callback(query)
        or callback_message(query) is None
        or not users.can_access_permission_menu(query.from_user.id)
    ):
        await query.answer(
            text=t(language_for(query, users), "rolePermissionManage"), show_alert=True
        )
        return
    language = users.get_language(query.from_user.id)
    permissions = users.list_permissions(query.from_user.id)
    keyboard = InlineKeyboard()
    for permission in permissions:
        keyboard.text(
            permission.name,
            f"admin:permissions:detail:{permission.id}"
            if users.can_access_permission_detail(query.from_user.id)
            else "admin:permissions:locked",
        ).row()
    if users.has_permission(query.from_user.id, PERMISSIONS.MENU_PERMISSION_INPUT):
        keyboard.text(t(language, "permissionCreate"), "admin:permissions:create").row()
    keyboard.text(t(language, "back"), "admin:home")
    add_main_menu_button(keyboard, language)
    listing = "\n".join(f"{item.name} — {item.description}" for item in permissions)
    await edit_callback_message(
        query,
        f"{t(language, 'permissionCrudTitle')}\n\n{listing}",
        reply_markup=keyboard.build(),
    )
    await query.answer()
