from aiogram import Bot

from src.application.user_service import UserService
from src.domain.user import PERMISSIONS, Language, User
from src.infrastructure.logging.logger import logger
from src.presentation.telegram.i18n import t
from src.presentation.telegram.keyboard import InlineKeyboard
from src.presentation.telegram.telegram_error import safe_telegram_error_details
from src.presentation.telegram.telegram_formatting import (
    escape_html,
    format_aligned_account_rows,
)

UserNotificationAction = str


async def notify_verification_reviewers(
    bot: Bot,
    users: UserService,
    user: User,
) -> None:
    reviewers = users.list_verification_reviewers()
    for reviewer_id in reviewers:
        language = users.get_language(reviewer_id)
        keyboard = InlineKeyboard()
        can_verify = users.has_permission(reviewer_id, PERMISSIONS.VERIFICATION_VERIFY)
        can_reject = users.has_permission(reviewer_id, PERMISSIONS.VERIFICATION_REJECT)
        can_block = users.has_permission(reviewer_id, PERMISSIONS.USERS_BLOCK)
        can_delete_request = users.has_permission(reviewer_id, PERMISSIONS.VERIFICATION_REJECT)
        if can_verify:
            keyboard.text(
                t(language, "verify"),
                f"admin:action:verify:{user.telegram_id}:pending:0",
            )
        if can_reject:
            keyboard.text(
                t(language, "reject"),
                f"admin:action:reject:{user.telegram_id}:pending:0",
            )
        if can_verify or can_reject:
            keyboard.row()
        if can_block:
            keyboard.text(
                t(language, "blockAccount"),
                f"admin:action:block:{user.telegram_id}:pending:0",
            )
        if can_delete_request:
            keyboard.text(
                t(language, "deleteRequest"),
                f"admin:action:delete_request:{user.telegram_id}:pending:0",
            )
        if not (can_verify or can_reject or can_block or can_delete_request):
            continue

        name = " ".join(filter(None, [user.first_name, user.last_name]))
        details = format_aligned_account_rows(
            [
                (f"👤 {t(language, 'name')}:", name),
                (
                    f"🔗 {t(language, 'username')}:",
                    f"@{user.username}" if user.username else t(language, "usernameUnavailable"),
                ),
                (f"🆔 {t(language, 'accountId')}:", str(user.telegram_id)),
            ]
        )
        message = (
            f"{t(language, 'verificationRequestTitle')}\n\n"
            f"<pre>{escape_html(details)}</pre>\n\n"
            f"{t(language, 'verificationRequestPrompt')}"
        )
        try:
            await bot.send_message(
                chat_id=reviewer_id,
                text=message,
                parse_mode="HTML",
                reply_markup=keyboard.build(),
            )
        except Exception as error:
            logger.warn(
                "Could not notify verification reviewer",
                {
                    "reviewerId": reviewer_id,
                    "telegramId": user.telegram_id,
                    **safe_telegram_error_details(error),
                },
            )


def role_notification_message(
    action: str,
    role_name: str,
    language: Language,
) -> str:
    return t(
        language,
        "notificationRoleGrant" if action == "role_grant" else "notificationRoleRevoke",
        {"role": role_name},
    )


async def notify_user(
    bot: Bot,
    telegram_id: int,
    action: UserNotificationAction,
    language: Language = "id",
    role_name: str | None = None,
) -> None:
    messages: dict[str, str] = {
        "verify": t(language, "notificationVerify"),
        "reject": t(language, "notificationReject"),
        "unverify": t(language, "notificationUnverify"),
        "block": t(language, "notificationBlock"),
        "unblock": t(language, "notificationUnblock"),
        "role_grant": role_notification_message("role_grant", role_name or "role", language),
        "role_revoke": role_notification_message("role_revoke", role_name or "role", language),
    }
    try:
        await bot.send_message(chat_id=telegram_id, text=messages[action])
    except Exception as error:
        logger.warn(
            "Could not notify Telegram user",
            {
                "telegramId": telegram_id,
                "action": action,
                **safe_telegram_error_details(error),
            },
        )


__all__ = [
    "notify_user",
    "notify_verification_reviewers",
    "role_notification_message",
]
