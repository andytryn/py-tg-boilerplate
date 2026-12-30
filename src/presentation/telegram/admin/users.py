from aiogram.types import CallbackQuery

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
from src.presentation.telegram.shared import (
    callback_message,
    edit_callback_message,
    is_private_callback,
)


async def show_user_categories(query: CallbackQuery, users: UserService) -> None:
    if (
        not is_private_callback(query)
        or callback_message(query) is None
        or not users.can_access_user_menu(query.from_user.id)
    ):
        await query.answer(text=t(language_for(query, users), "accessDenied"), show_alert=True)
        return
    language = users.get_language(query.from_user.id)
    keyboard = InlineKeyboard()
    if users.can_access_user_list(query.from_user.id, "verified"):
        keyboard.text(t(language, "activeUserTitle"), "admin:list:verified:0")
    if users.can_access_user_list(query.from_user.id, "pending"):
        keyboard.text(t(language, "pendingUserTitle"), "admin:pending:0")
    if users.can_access_user_list(query.from_user.id, "rejected"):
        keyboard.row().text(t(language, "rejectedUserTitle"), "admin:list:rejected:0")
    if users.can_access_user_list(query.from_user.id, "blocked"):
        keyboard.text(t(language, "blockedUserTitle"), "admin:list:blocked:0")
    keyboard.row().text(t(language, "back"), "admin:home")
    add_main_menu_button(keyboard, language)
    await edit_callback_message(query, t(language, "userMenu"), reply_markup=keyboard.build())
    await query.answer()


async def show_user_list(
    query: CallbackQuery,
    users: UserService,
    status: UserStatus,
    page: int,
    answer_callback: bool = True,
) -> None:
    if (
        not is_private_callback(query)
        or callback_message(query) is None
        or not users.can_access_user_list(query.from_user.id, status)
    ):
        await query.answer(text=t(language_for(query, users), "accessDenied"), show_alert=True)
        return
    language = users.get_language(query.from_user.id)
    total = users.count_users(query.from_user.id, status)
    rows = users.list_users(query.from_user.id, status, page * PAGE_SIZE, PAGE_SIZE)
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
    await edit_callback_message(query, text, reply_markup=keyboard.build())
    if answer_callback:
        await query.answer()


async def show_pending(
    query: CallbackQuery,
    users: UserService,
    page: int,
    answer_callback: bool = True,
) -> None:
    if (
        not is_private_callback(query)
        or callback_message(query) is None
        or not users.can_access_user_list(query.from_user.id, "pending")
    ):
        await query.answer(text=t(language_for(query, users), "accessDenied"), show_alert=True)
        return
    language = users.get_language(query.from_user.id)
    total = users.count_pending_requests(query.from_user.id)
    rows = users.list_pending_requests(query.from_user.id, page * PAGE_SIZE, PAGE_SIZE)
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
    await edit_callback_message(query, text, reply_markup=keyboard.build())
    if answer_callback:
        await query.answer()


async def show_user_detail(
    query: CallbackQuery,
    users: UserService,
    telegram_id: int,
    status: UserStatus,
    page: int,
    answer_callback: bool = True,
) -> None:
    if (
        not is_private_callback(query)
        or callback_message(query) is None
        or not users.can_access_user_list(query.from_user.id, status)
        or not users.can_access_user_detail(query.from_user.id)
    ):
        await query.answer(text=t(language_for(query, users), "accessDenied"), show_alert=True)
        return
    language = users.get_language(query.from_user.id)
    user = users.find_by_telegram_id(telegram_id)
    if user is None or user.status != status:
        await query.answer(text=t(language, "userMissing"), show_alert=True)
        return
    keyboard = InlineKeyboard()
    if status == "pending":
        can_verify = users.has_permission(query.from_user.id, "verification:verify")
        can_reject = users.has_permission(query.from_user.id, "verification:reject")
        can_block = users.has_permission(query.from_user.id, "users:block")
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
        if users.can_assign_user_roles(query.from_user.id) and telegram_id != query.from_user.id:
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
    time_zone = users.get_time_zone(query.from_user.id)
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
    await edit_callback_message(query, text, parse_mode="HTML", reply_markup=keyboard.build())
    if answer_callback:
        await query.answer()


async def show_user_roles(
    query: CallbackQuery,
    users: UserService,
    telegram_id: int,
    page: int,
    answer_callback: bool = True,
) -> None:
    if not is_private_callback(query) or not users.can_assign_user_roles(query.from_user.id):
        await query.answer(
            text=t(language_for(query, users), "rolePermissionManage"), show_alert=True
        )
        return
    language = users.get_language(query.from_user.id)
    target = users.find_by_telegram_id(telegram_id)
    if target is None or target.status != "verified" or telegram_id == query.from_user.id:
        await query.answer(text=t(language, "roleAssignmentUnavailable"), show_alert=True)
        return
    assigned_roles = users.list_assigned_roles(query.from_user.id, telegram_id)
    roles = [
        {"id": role.id, "name": role.name}
        for role in users.list_roles(query.from_user.id, PERMISSIONS.MENU_USERS)
        if is_assignable_role_name(role.name)
    ]
    keyboard = user_role_assignment_keyboard(language, telegram_id, page, roles, assigned_roles)
    title = t(language, "roleAssignmentTitle", {"name": target.first_name})
    text = f"{title}\n\n{t(language, 'roleAssignmentEmpty')}" if not roles else title
    if callback_message(query) is None:
        await query.answer(text=text, show_alert=True)
        return
    await edit_callback_message(query, text, reply_markup=keyboard.build())
    if answer_callback:
        await query.answer()
