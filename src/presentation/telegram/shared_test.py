from typing import Any

from src.presentation.telegram.bot import main_menu_keyboard
from src.presentation.telegram.i18n import t
from src.presentation.telegram.shared import (
    escape_html,
    format_aligned_account_rows,
    role_notification_message,
)


def button_callbacks(markup: Any) -> list[str | None]:
    return [
        button.callback_data
        for row in markup.inline_keyboard
        for button in row  # type: ignore[attr-defined]
    ]


def test_shows_only_settings_button_on_main_dashboard() -> None:
    assert main_menu_keyboard("en", False) is None
    keyboard = main_menu_keyboard("en", True)
    assert keyboard is not None
    assert button_callbacks(keyboard.build()) == ["settings:open"]


def test_localizes_role_assignment_submenu_in_both_languages() -> None:
    assert (
        t("id", "roleAssignmentTitle", {"name": "PelajarF"})
        == "🎭 Atur Peran\n\nPilih peran untuk PelajarF."
    )
    assert (
        t("en", "roleAssignmentTitle", {"name": "Learner"})
        == "🎭 Manage Roles\n\nChoose a role for Learner."
    )


def test_aligns_verification_request_details_with_padding() -> None:
    assert format_aligned_account_rows(
        [
            ("👤 Nama:", "Johnny Howard"),
            ("🔗 Nama akun:", "@johnny_howardss"),
            ("🆔 ID:", "8519686769"),
        ]
    ) == "\n".join(
        [
            "👤 Nama:       Johnny Howard",
            "🔗 Nama akun:  @johnny_howardss",
            "🆔 ID:         8519686769",
        ]
    )


def test_communicates_default_role_pending_restrictions_and_verified_access() -> None:
    assert "peran users" in t("id", "statusPendingMessage")
    assert "fitur bot tersedia setelah admin" in t("id", "statusPendingMessage").lower()
    assert "users role assigned" in t("en", "statusPendingMessage")
    assert "send /start again" in t("en", "statusVerifiedMessage").lower()
    assert "kirim /start kembali" in t("id", "statusVerifiedMessage").lower()


def test_formats_friendly_localized_approval_notifications() -> None:
    assert (
        t("id", "notificationVerify")
        == "🎉 Selamat, akunmu disetujui!\n\nAkunmu sekarang aktif dan siap digunakan.\n\n"
        "Kirim /start untuk membuka menu utama."
    )
    assert (
        t("en", "notificationVerify") == "🎉 Congratulations, your account has been approved!\n\n"
        "Your account is now active and ready to use.\n\n"
        "Send /start to open the main menu."
    )


def test_formats_localized_notifications_for_dynamic_role_names() -> None:
    assert (
        role_notification_message("role_grant", "account_approver", "en")
        == "✅ Role account_approver has been granted to your account."
    )
    assert (
        role_notification_message("role_revoke", "content_editor", "id")
        == "ℹ️ Peran content_editor telah dicabut dari akun Anda."
    )


def test_escapes_user_provided_details_for_telegram_html() -> None:
    assert escape_html("<Johnny & Howard>") == "&lt;Johnny &amp; Howard&gt;"
