import re
from datetime import UTC, datetime, time
from typing import Any
from zoneinfo import ZoneInfo

from aiogram import Router
from aiogram.types import CallbackQuery

from src.application.user_service import UserService
from src.domain.user import Language
from src.infrastructure.logging.logger import recent_logs
from src.presentation.telegram.callback_registration import add_callback_handler
from src.presentation.telegram.i18n import t
from src.presentation.telegram.keyboard import InlineKeyboard
from src.presentation.telegram.shared import (
    callback_message,
    edit_callback_message,
    is_private_callback,
)
from src.presentation.telegram.telegram_formatting import escape_html

TERMINAL_LOG_LIMIT = 15
TERMINAL_LINE_WIDTH = 230
LOG_TIMESTAMP_PATTERN = re.compile(r"^(.+?)\[(\d{2}):(\d{2}):(\d{2})\.(\d{3})\]")


def _localize_log_line(line: str, time_zone: str) -> str:
    match = LOG_TIMESTAMP_PATTERN.match(line)
    if match is None:
        return line
    try:
        zone = ZoneInfo(time_zone)
    except Exception:
        return line
    log_time = time(
        hour=int(match.group(2)),
        minute=int(match.group(3)),
        second=int(match.group(4)),
        microsecond=int(match.group(5)) * 1000,
    )
    utc_time = datetime.combine(datetime.now(UTC).date(), log_time, tzinfo=UTC)
    local_time = utc_time.astimezone(zone)
    timestamp = f"{local_time:%H:%M:%S}.{local_time.microsecond // 1000:03d}"
    return f"{match.group(1)}[{timestamp}]{line[match.end() :]}"


def terminal_text(language: Language, lines: list[str], time_zone: str = "Asia/Jakarta") -> str:
    selected = lines[-TERMINAL_LOG_LIMIT:]
    if not selected:
        return t(language, "terminalEmpty")
    localized = [_localize_log_line(line, time_zone) for line in selected]
    clipped = "\n".join(line[:TERMINAL_LINE_WIDTH] for line in localized)
    return (
        f"<b>{escape_html(t(language, 'terminalTitle'))}</b>\n"
        f"<i>{escape_html(t(language, 'terminalSubtitle'))} · {escape_html(time_zone)}</i>\n\n"
        f"<pre>{escape_html(clipped)}</pre>"
    )


def terminal_keyboard(language: Language) -> InlineKeyboard:
    keyboard = InlineKeyboard()
    keyboard.text(t(language, "terminalRefresh"), "admin:terminal").row()
    keyboard.text(t(language, "back"), "admin:bot")
    keyboard.text(t(language, "home"), "menu:home")
    return keyboard


def register_terminal_handlers(router: Router, users: UserService) -> None:
    async def show_terminal(query: CallbackQuery, match: Any) -> None:
        actor_id = query.from_user.id
        language = users.get_language(actor_id)
        if (
            not is_private_callback(query)
            or callback_message(query) is None
            or not users.can_restart_bot(actor_id)
        ):
            await query.answer(text=t(language, "onlySuperAdmin"), show_alert=True)
            return
        await edit_callback_message(
            query,
            terminal_text(
                language,
                recent_logs(TERMINAL_LOG_LIMIT),
                users.get_time_zone(actor_id),
            ),
            parse_mode="HTML",
            reply_markup=terminal_keyboard(language).build(),
        )
        await query.answer()

    add_callback_handler(router, "admin:terminal", show_terminal)
