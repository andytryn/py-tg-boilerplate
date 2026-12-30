from src.presentation.telegram.admin_menu import (
    admin_home_keyboard,
    format_account_date,
    format_account_detail_text,
    format_aligned_account_rows,
    format_permission_entries,
    is_assignable_role_name,
    parse_catalog_input,
    permission_translation_key,
    user_role_assignment_keyboard,
)


def rows(markup: object) -> list[list[tuple[str, str | None]]]:
    return [
        [(button.text, button.callback_data) for button in row]
        for row in markup.inline_keyboard  # type: ignore[attr-defined]
    ]


def test_shows_only_independently_authorized_admin_panel_sections() -> None:
    keyboard = admin_home_keyboard(
        "en", {"users": True, "roles": False, "permissions": False, "bot": True}
    )
    built = rows(keyboard.build())
    buttons = [callback for row in built for _, callback in row]
    assert buttons == ["admin:users", "admin:bot", "settings:open", "menu:home"]
    assert [callback for _, callback in built[-1]] == ["settings:open", "menu:home"]


def test_shows_dedicated_role_assignment_submenu_with_selections_and_back_action() -> None:
    keyboard = user_role_assignment_keyboard(
        "id",
        294799661,
        2,
        [{"id": 3, "name": "support_agent"}, {"id": 4, "name": "content_editor"}],
        [4],
    )
    built = rows(keyboard.build())
    assert built == [
        [("➕ support_agent", "admin:userrole:3:294799661:2")],
        [("✅ content_editor", "admin:userrole:4:294799661:2")],
        [
            ("⬅️ Kembali", "admin:user:294799661:verified:2"),
            ("🏠 Menu Utama", "menu:home"),
        ],
    ]


def test_keeps_built_in_roles_out_of_manual_role_assignment() -> None:
    assert is_assignable_role_name("super_admin") is False
    assert is_assignable_role_name("users") is False
    assert is_assignable_role_name("support_agent") is True


def test_maps_built_in_permission_labels_and_falls_back_for_dynamic_permissions() -> None:
    assert permission_translation_key("verification:read") == "permissionRead"
    assert permission_translation_key("users:block") == "permissionBlock"
    assert permission_translation_key("content:publish") == "permissionRoles"


def test_parses_catalog_input_with_trimmed_name_and_multiline_description() -> None:
    assert parse_catalog_input("  content:edit  \n Edit articles \nand drafts ") == {
        "name": "content:edit",
        "description": "Edit articles\nand drafts",
    }
    assert parse_catalog_input("missing-description") is None
    assert parse_catalog_input("\n  \n") is None


def test_formats_account_detail_rows_with_aligned_labels_and_spacing_only() -> None:
    assert format_aligned_account_rows(
        [
            ("🆔 ID", "294799661"),
            ("👤 Nama", "PelajarF"),
            ("🔗 Nama akun", "@NodeShell"),
            ("📌 Status", "✅ Aktif"),
            ("🗓️ Terdaftar", "2 Desember 2026 - 09:54:55 WIB"),
        ]
    ) == "\n".join(
        [
            "🆔 ID           294799661",
            "👤 Nama         PelajarF",
            "🔗 Nama akun    @NodeShell",
            "📌 Status       ✅ Aktif",
            "🗓️ Terdaftar    2 Desember 2026 - 09:54:55 WIB",
        ]
    )


def test_formats_account_detail_heading_with_blank_line_before_preformatted_block() -> None:
    assert (
        format_account_detail_text("👤 DETAIL AKUN", "details")
        == "👤 DETAIL AKUN\n\n<pre>details</pre>"
    )


def test_formats_permission_entries_as_readable_preformatted_blocks() -> None:
    assert format_permission_entries(
        [
            {
                "permission": "roles:manage",
                "description": "Kelola peran",
                "roles": "Dimiliki oleh: 👑 Admin Utama",
            },
            {
                "permission": "users:block",
                "description": "Blokir akun pengguna",
                "roles": "Dimiliki oleh: 👑 Admin Utama",
            },
        ]
    ) == [
        "🔑 roles:manage\n   Kelola peran\n   👥 Dimiliki oleh: 👑 Admin Utama",
        "🔑 users:block\n   Blokir akun pengguna\n   👥 Dimiliki oleh: 👑 Admin Utama",
    ]


def test_escapes_html_in_permission_entries() -> None:
    assert format_permission_entries(
        [{"permission": "test<permission", "description": "A & B", "roles": "<admin>"}]
    ) == ["🔑 test&lt;permission\n   A &amp; B\n   👥 &lt;admin&gt;"]


def test_formats_account_creation_timestamps_with_indonesian_month_and_zone() -> None:
    assert (
        format_account_date("2026-12-02T02:54:50.000Z", "Asia/Jakarta")
        == "2 Desember 2026 - 09:54:50 WIB"
    )
    assert (
        format_account_date("2026-12-02T02:54:50.000Z", "UTC") == "2 Desember 2026 - 02:54:50 UTC"
    )
