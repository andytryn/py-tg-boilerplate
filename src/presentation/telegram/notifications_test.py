from types import SimpleNamespace
from typing import Any

from src.domain.user import PERMISSIONS, User
from src.presentation.telegram.notifications import notify_user, notify_verification_reviewers


def notification_context(sent: list[dict[str, Any]]) -> Any:
    class FakeBot:
        async def send_message(
            self,
            chat_id: int,
            text: str,
            parse_mode: str | None = None,
            reply_markup: Any = None,
        ) -> None:
            sent.append(
                {
                    "chat_id": chat_id,
                    "text": text,
                    "parse_mode": parse_mode,
                    "reply_markup": reply_markup,
                }
            )

    return SimpleNamespace(bot=FakeBot())


PENDING_USER = User(
    telegram_id=200,
    username="new_user",
    first_name="New",
    last_name="User",
    status="pending",
    created_at="2026-01-01T00:00:00.000Z",
    updated_at="2026-01-01T00:00:00.000Z",
)


async def test_notifies_eligible_reviewers_with_only_granted_actions() -> None:
    sent: list[dict[str, Any]] = []

    class FakeUsers:
        def list_verification_reviewers(self) -> list[int]:
            return [101, 102]

        def get_language(self, telegram_id: int) -> str:
            return "en" if telegram_id == 101 else "id"

        def has_permission(self, telegram_id: int, permission: str) -> bool:
            return telegram_id == 101 and permission == PERMISSIONS.VERIFICATION_VERIFY

    await notify_verification_reviewers(notification_context(sent), FakeUsers(), PENDING_USER)

    assert len(sent) == 1
    assert sent[0]["chat_id"] == 101
    assert "Verification Request" in sent[0]["text"]
    callbacks = [
        button.callback_data for row in sent[0]["reply_markup"].inline_keyboard for button in row
    ]
    assert callbacks == ["admin:action:verify:200:pending:0"]


async def test_sends_localized_account_notifications_with_dynamic_role_names() -> None:
    sent: list[dict[str, Any]] = []

    await notify_user(notification_context(sent), 200, "role_grant", "en", "account_reviewer")

    assert sent == [
        {
            "chat_id": 200,
            "text": "✅ Role account_reviewer has been granted to your account.",
            "parse_mode": None,
            "reply_markup": None,
        }
    ]
