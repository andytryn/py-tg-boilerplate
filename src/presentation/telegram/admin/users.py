from typing import Any

from src.application.user_service import UserService
from src.domain.user import PERMISSIONS, UserStatus
from src.presentation.telegram.admin.formatting import (
    format_account_date,
    format_account_detail_text,
    format_aligned_account_rows,
    is_assignable_role_name,
)
from src.presentation.telegram.admin.keyboards import user_role_assignment_keyboard
from src.presentation.telegram.admin.shared import (
    PAGE_SIZE,
    add_main_menu_button,
    language_for,
    status_label,
    status_title,
)
from src.presentation.telegram.i18n import t
from src.presentation.telegram.keyboard import InlineKeyboard
from src.presentation.telegram.shared import is_private_chat


async def show_user_categories(update: Any, users: UserService) -> None:
    query = update.callback_query
    user = update.effective_user
    if user is None or not is_private_chat(update) or not users.can_access_user_menu(user.id):
        await query.answer(text=t(language_for(update, users), "accessDenied"), show_alert=True)
        return
    language = users.get_language(user.id)
    keyboard = InlineKeyboard()
    if users.can_access_user_list(user.id, "verified"):
        keyboard.text(t(language, "activeUserTitle"), "admin:list:verified:0")
    if users.can_access_user_list(user.id, "pending"):
        keyboard.text(t(language, "pendingUserTitle"), "admin:pending:0")
    if users.can_access_user_list(user.id, "rejected"):
        keyboard.row().text(t(language, "rejectedUserTitle"), "admin:list:rejected:0")
    if users.can_access_user_list(user.id, "blocked"):
        keyboard.text(t(language, "blockedUserTitle"), "admin:list:blocked:0")
    keyboard.row().text(t(language, "back"), "admin:home")
    add_main_menu_button(keyboard, language)
    await query.edit_message_text(t(language, "userMenu"), reply_markup=keyboard.build())
    await query.answer()


async def show_user_list(
    update: Any,
    users: UserService,
    status: UserStatus,
    page: int,
    answer_callback: bool = True,
) -> None:
    query = update.callback_query
    user = update.effective_user
    if (
        user is None
        or not is_private_chat(update)
        or not users.can_access_user_list(user.id, status)
    ):
        language = users.get_language(user.id) if user is not None else "id"
        await query.answer(text=t(language, "accessDenied"), show_alert=True)
        return
    language = users.get_language(user.id)
    total = users.count_users(user.id, status)
    rows = users.list_users(user.id, status, page * PAGE_SIZE, PAGE_SIZE)
    keyboard = InlineKeyboard()
    for item in rows:
        keyboard.text(
            f"{status_label(item.status, language)} · {item.first_name}"[:60],
            f"admin:user:{item.telegram_id}:{status}:{page}",
        ).row()
    if page > 0:
        keyboard.text(t(language, "previous"), f"admin:list:{status}:{page - 1}")
    if (page + 1) * PAGE_SIZE < total:
        keyboard.text(t(language, "next"), f"admin:list:{status}:{page + 1}")
    keyboard.row().text(t(language, "back"), "admin:users")
    add_main_menu_button(keyboard, language)
    if total == 0:
        text = f"{status_title(status, language)}\n\n{t(language, 'emptyList')}"
    else:
        text = (
            f"{status_title(status, language)}\n\n"
            f"{t(language, 'listPage', {'page': page + 1, 'total': total})}"
        )
    await query.edit_message_text(text, reply_markup=keyboard.build())
    if answer_callback:
        await query.answer()


async def show_pending(
    update: Any,
    users: UserService,
    page: int,
    answer_callback: bool = True,
) -> None:
    query = update.callback_query
    user = update.effective_user
    if (
        user is None
        or not is_private_chat(update)
        or not users.can_access_user_list(user.id, "pending")
    ):
        language = users.get_language(user.id) if user is not None else "id"
        await query.answer(text=t(language, "accessDenied"), show_alert=True)
        return
    language = users.get_language(user.id)
    total = users.count_pending_requests(user.id)
    rows = users.list_pending_requests(user.id, page * PAGE_SIZE, PAGE_SIZE)
    keyboard = InlineKeyboard()
    for item in rows:
        keyboard.text(
            f"⏳ {item.first_name}"[:60],
            f"admin:user:{item.telegram_id}:pending:{page}",
        ).row()
    if page > 0:
        keyboard.text(t(language, "previous"), f"admin:pending:{page - 1}")
    if (page + 1) * PAGE_SIZE < total:
        keyboard.text(t(language, "next"), f"admin:pending:{page + 1}")
    keyboard.row().text(t(language, "back"), "admin:users")
    add_main_menu_button(keyboard, language)
    pending_title = status_title("pending", language)
    if total == 0:
        text = f"{pending_title}\n\n{t(language, 'noPending')}"
    else:
        text = (
            f"{pending_title}\n\n"
            f"{t(language, 'pendingPage', {'page': page + 1, 'total': total})}\n"
            f"{t(language, 'reviewRequests')}"
        )
    await query.edit_message_text(text, reply_markup=keyboard.build())
    if answer_callback:
        await query.answer()


async def show_user_detail(
    update: Any,
    users: UserService,
    telegram_id: int,
    status: UserStatus,
    page: int,
    answer_callback: bool = True,
) -> None:
    query = update.callback_query
    actor = update.effective_user
    if (
        actor is None
        or not is_private_chat(update)
        or not users.can_access_user_list(actor.id, status)
        or not users.can_access_user_detail(actor.id)
    ):
        language = users.get_language(actor.id) if actor is not None else "id"
        await query.answer(text=t(language, "accessDenied"), show_alert=True)
        return
    language = users.get_language(actor.id)
    user = users.find_by_telegram_id(telegram_id)
    if user is None or user.status != status:
        await query.answer(text=t(language, "userMissing"), show_alert=True)
        return
    keyboard = InlineKeyboard()
    if status == "pending":
        can_verify = users.has_permission(actor.id, "verification:verify")
        can_reject = users.has_permission(actor.id, "verification:reject")
        can_block = users.has_permission(actor.id, "users:block")
        if can_verify:
            keyboard.text(
                t(language, "verify"),
                f"admin:action:verify:{telegram_id}:{status}:{page}",
            )
        if can_reject:
            keyboard.text(
                t(language, "reject"),
                f"admin:action:reject:{telegram_id}:{status}:{page}",
            )
        if can_verify or can_reject:
            keyboard.row()
        if can_block:
            keyboard.text(
                t(language, "blockAccount"),
                f"admin:action:block:{telegram_id}:{status}:{page}",
            )
        if can_reject:
            keyboard.text(
                t(language, "deleteRequest"),
                f"admin:action:delete_request:{telegram_id}:{status}:{page}",
            )
        if can_block or can_reject:
            keyboard.row()
    if status == "verified":
        keyboard.text(
            t(language, "unverify"),
            f"admin:action:unverify:{telegram_id}:{status}:{page}",
        ).text(
            t(language, "block"),
            f"admin:action:block:{telegram_id}:{status}:{page}",
        ).row()
        if users.can_assign_user_roles(actor.id) and telegram_id != actor.id:
            keyboard.text(t(language, "roleAssign"), f"admin:userroles:{telegram_id}:{page}").row()
    if status == "rejected":
        keyboard.text(
            t(language, "block"),
            f"admin:action:block:{telegram_id}:{status}:{page}",
        ).row()
    if status == "blocked":
        keyboard.text(
            t(language, "unblock"),
            f"admin:action:unblock:{telegram_id}:{status}:{page}",
        ).row()
    keyboard.text(
        t(language, "back"),
        f"admin:pending:{page}" if status == "pending" else f"admin:list:{status}:{page}",
    )
    add_main_menu_button(keyboard, language)
    time_zone = users.get_time_zone(actor.id)
    created_at = format_account_date(user.created_at, time_zone)
    rows: list[tuple[str, str]] = [
        (f"🆔 {t(language, 'accountId')}", str(user.telegram_id)),
        (
            f"👤 {t(language, 'name')}",
            f"{user.first_name}{f' {user.last_name}' if user.last_name else ''}",
        ),
        (f"🔗 {t(language, 'username')}", f"@{user.username}" if user.username else "—"),
        (f"📌 {t(language, 'status')}", status_label(user.status, language)),
        (f"🗓️ {t(language, 'created')}", created_at),
    ]
    details = format_aligned_account_rows(rows)
    text = format_account_detail_text(t(language, "accountDetail"), details)
    await query.edit_message_text(text, parse_mode="HTML", reply_markup=keyboard.build())
    if answer_callback:
        await query.answer()


async def show_user_roles(
    update: Any,
    users: UserService,
    telegram_id: int,
    page: int,
    answer_callback: bool = True,
) -> None:
    query = update.callback_query
    actor = update.effective_user
    if actor is None or not is_private_chat(update) or not users.can_assign_user_roles(actor.id):
        await query.answer(
            text=t(language_for(update, users), "rolePermissionManage"), show_alert=True
        )
        return
    language = users.get_language(actor.id)
    target = users.find_by_telegram_id(telegram_id)
    if target is None or target.status != "verified" or telegram_id == actor.id:
        await query.answer(text=t(language, "roleAssignmentUnavailable"), show_alert=True)
        return
    assigned_roles = users.list_assigned_roles(actor.id, telegram_id)
    roles = [
        {"id": role.id, "name": role.name}
        for role in users.list_roles(actor.id, PERMISSIONS.MENU_USERS)
        if is_assignable_role_name(role.name)
    ]
    keyboard = user_role_assignment_keyboard(language, telegram_id, page, roles, assigned_roles)
    title = t(language, "roleAssignmentTitle", {"name": target.first_name})
    text = f"{title}\n\n{t(language, 'roleAssignmentEmpty')}" if not roles else title
    await query.edit_message_text(text, reply_markup=keyboard.build())
    if answer_callback:
        await query.answer()
