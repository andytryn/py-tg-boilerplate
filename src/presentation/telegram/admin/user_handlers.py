from typing import Any, cast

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


def register_user_handlers(application: Any, users: Any) -> None:
    async def list_users(update: Any, context: Any) -> None:
        status = cast(UserStatus, str(context.match.group(1)))  # type: ignore[union-attr]
        page = int(context.match.group(2))  # type: ignore[union-attr]
        await show_user_list(update, users, status, page)

    async def pending(update: Any, context: Any) -> None:
        page = int(context.match.group(1))  # type: ignore[union-attr]
        await show_pending(update, users, page)

    async def user_detail(update: Any, context: Any) -> None:
        telegram_id = int(context.match.group(1))  # type: ignore[union-attr]
        status = cast(UserStatus, str(context.match.group(2)))  # type: ignore[union-attr]
        page = int(context.match.group(3))  # type: ignore[union-attr]
        await show_user_detail(update, users, telegram_id, status, page)

    async def moderation_action(update: Any, context: Any) -> None:
        query = update.callback_query
        actor = update.effective_user
        if (
            actor is None
            or not users.can_access_user_menu(actor.id)
            or not users.can_access_admin_panel(actor.id)
        ):
            await query.answer(text=t(language_for(update, users), "accessDenied"), show_alert=True)
            return
        action = cast(ModerationAction, context.match.group(1))  # type: ignore[union-attr]
        telegram_id = int(context.match.group(2))  # type: ignore[union-attr]
        requested_status = cast(UserStatus, context.match.group(3))  # type: ignore[union-attr]
        page = int(context.match.group(4))  # type: ignore[union-attr]
        language = users.get_language(actor.id)
        try:
            permission_by_action = {
                "verify": "verification:verify",
                "reject": "verification:reject",
                "unverify": "verification:verify",
                "block": "users:block",
                "unblock": "users:block",
                "delete_request": "verification:reject",
            }
            users.require_permission(actor.id, permission_by_action[action])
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
            updated_user = users.moderate(actor.id, telegram_id, action)
            if updated_user is None:
                raise ValueError(t(language, "userMissing"))
            if action != "delete_request":
                await notify_user(context, telegram_id, action, users.get_language(telegram_id))
            if action in ("verify", "reject", "delete_request"):
                await show_pending(update, users, page, False)
            elif updated_user.status != requested_status:
                await show_user_list(update, users, requested_status, page, False)
            else:
                await show_user_detail(update, users, telegram_id, updated_user.status, page, False)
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

    add_callback_handler(application, r"^admin:list:(verified|rejected|blocked):(\d+)$", list_users)
    add_callback_handler(application, r"^admin:pending:(\d+)$", pending)
    add_callback_handler(
        application,
        r"^admin:user:(\d+):(pending|verified|rejected|blocked):(\d+)$",
        user_detail,
    )
    add_callback_handler(
        application,
        r"^admin:action:(verify|reject|unverify|block|unblock|delete_request):(\d+):(pending|verified|rejected|blocked):(\d+)$",
        moderation_action,
    )
