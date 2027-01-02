from src.presentation.telegram.admin.terminal_handlers import terminal_keyboard, terminal_text


def rows(markup: object) -> list[list[tuple[str, str | None]]]:
    return [
        [(button.text, button.callback_data) for button in row]
        for row in markup.inline_keyboard  # type: ignore[attr-defined]
    ]


def test_shows_latest_fifteen_logs() -> None:
    lines = [f"line {index}" for index in range(20)]
    text = terminal_text("id", lines)
    assert "15 catatan terakhir" in text
    assert "line 5" in text
    assert "line 19" in text
    assert "line 4\n" not in text
    assert "<pre>" in text


def test_escapes_html_in_logs() -> None:
    text = terminal_text("id", ["<script>alert(1)</script>"])
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in text


def test_localizes_log_timestamp_to_user_time_zone() -> None:
    text = terminal_text(
        "id",
        ["WARN  [18:30:15.123] (123): example"],
        "Asia/Jakarta",
    )
    assert "WARN  [01:30:15.123] (123): example" in text
    assert "Asia/Jakarta" in text


def test_returns_empty_message_when_no_logs() -> None:
    assert terminal_text("id", []) == "Belum ada catatan terminal."


def test_terminal_keyboard_has_refresh_and_navigation() -> None:
    assert rows(terminal_keyboard("id").build()) == [
        [("🔄 Segarkan", "admin:terminal")],
        [("⬅️ Kembali", "admin:bot"), ("🏠 Menu Utama", "menu:home")],
    ]
