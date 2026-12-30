from typing import Any, cast

from aiogram import Router
from aiogram.types import CallbackQuery

from src.application.user_service import UserService
from src.domain.user import ModerationAction, UserStatus
from src.presentation.telegram.admin.shared import language_for
from src.presentation.telegram.admin.users import (
    show_pending,
    show_user_detail,
    show_user_list,
)
from src.presentation.telegram.callback_registration import add_callback_handler
from src.presentation.telegram.i18n import t
from src.presentation.telegram.notifications import notify_user


def register_user_handlers(router: Router, users: UserService) -> None:
    async def list_users(query: CallbackQuery, match: Any) -> None:
        status = cast(UserStatus, match.group(1))
        page = int(match.group(2))
        await show_user_list(query, users, status, page)

    async def pending(query: CallbackQuery, match: Any) -> None:
        page = int(match.group(1))
        await show_pending(query, users, page)

    async def user_detail(query: CallbackQuery, match: Any) -> None:
        telegram_id = int(match.group(1))
        status = cast(UserStatus, match.group(2))
        page = int(match.group(3))
        await show_user_detail(query, users, telegram_id, status, page)

    async def moderation_action(query: CallbackQuery, match: Any) -> None:
        if not users.can_access_user_menu(query.from_user.id) or not users.can_access_admin_panel(
            query.from_user.id
        ):
            await query.answer(text=t(language_for(query, users), "accessDenied"), show_alert=True)
            return
        action = cast(ModerationAction, match.group(1))
        telegram_id = int(match.group(2))
        requested_status = cast(UserStatus, match.group(3))
        page = int(match.group(4))
        language = users.get_language(query.from_user.id)
        try:
            permission_by_action = {
                "verify": "verification:verify",
                "reject": "verification:reject",
                "unverify": "verification:verify",
                "block": "users:block",
                "unblock": "users:block",
                "delete_request": "verification:reject",
            }
            users.require_permission(query.from_user.id, permission_by_action[action])
            current_user = users.find_by_telegram_id(telegram_id)
            if (
                current_user is None
                or current_user.status != requested_status
                or (
                    action == "delete_request"
                    and not users.has_pending_verification_request(telegram_id)
                )
            ):
                raise ValueError("User state changed; reopen the account details.")
            updated_user = users.moderate(query.from_user.id, telegram_id, action)
            if updated_user is None:
                raise ValueError(t(language, "userMissing"))
            if action != "delete_request" and query.bot is not None:
                await notify_user(query.bot, telegram_id, action, users.get_language(telegram_id))
            if action in ("verify", "reject", "delete_request"):
                await show_pending(query, users, page, False)
            elif updated_user.status != requested_status:
                await show_user_list(query, users, requested_status, page, False)
            else:
                await show_user_detail(query, users, telegram_id, updated_user.status, page, False)
            result_message = {
                "verify": t(language, "actionVerifyDone", {"id": telegram_id}),
                "reject": t(language, "actionRejectDone", {"id": telegram_id}),
                "unverify": t(language, "actionUnverifyDone", {"id": telegram_id}),
                "block": t(language, "actionBlockDone", {"id": telegram_id}),
                "unblock": t(language, "actionUnblockDone", {"id": telegram_id}),
                "delete_request": t(language, "actionDeleteRequestDone", {"id": telegram_id}),
            }[action]
            await query.answer(text=result_message)
        except Exception:
            await query.answer(text=t(language, "actionDenied"), show_alert=True)

    add_callback_handler(router, r"^admin:list:(verified|rejected|blocked):(\d+)$", list_users)
    add_callback_handler(router, r"^admin:pending:(\d+)$", pending)
    add_callback_handler(
        router,
        r"^admin:user:(\d+):(pending|verified|rejected|blocked):(\d+)$",
        user_detail,
    )
    add_callback_handler(
        router,
        r"^admin:action:(verify|reject|unverify|block|unblock|delete_request):(\d+):(pending|verified|rejected|blocked):(\d+)$",
        moderation_action,
    )
