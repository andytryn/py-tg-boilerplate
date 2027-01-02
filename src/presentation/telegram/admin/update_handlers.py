import asyncio
import contextlib
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import Router
from aiogram.types import CallbackQuery

from src.application.user_service import UserService
from src.domain.user import Language
from src.infrastructure.git_updater import (
    GIT_TIMEOUT_SECONDS,
    UpdateStatus,
    apply_update,
    check_for_updates,
)
from src.infrastructure.logging.logger import logger
from src.infrastructure.restart_notice import set_restart_notice
from src.presentation.telegram.callback_registration import add_callback_handler
from src.presentation.telegram.i18n import t
from src.presentation.telegram.keyboard import InlineKeyboard
from src.presentation.telegram.shared import (
    callback_message,
    edit_callback_message,
    is_private_callback,
)
from src.presentation.telegram.telegram_formatting import escape_html

UPDATE_HANDLER_TIMEOUT_SECONDS = GIT_TIMEOUT_SECONDS + 5


def _update_keyboard(
    language: Language,
    *,
    show_confirm: bool,
) -> InlineKeyboard:
    keyboard = InlineKeyboard()
    if show_confirm:
        keyboard.text(t(language, "updateConfirmButton"), "admin:update:confirm").row()
    keyboard.text(t(language, "updateRecheckButton"), "admin:update").row()
    return keyboard.text(t(language, "back"), "admin:bot").text(t(language, "home"), "menu:home")


async def _edit_or_send(
    query: CallbackQuery,
    text: str,
    reply_markup: Any = None,
) -> None:
    try:
        await edit_callback_message(
            query,
            text,
            parse_mode="HTML",
            reply_markup=reply_markup,
        )
    except Exception as error:
        logger.warn("Could not edit update message", {"error": str(error)[:300]})
        message = callback_message(query)
        if message is not None:
            try:
                await message.answer(text, parse_mode="HTML", reply_markup=reply_markup)
            except Exception as send_error:
                logger.warn("Could not send update message", {"error": str(send_error)[:300]})
                return
            with contextlib.suppress(Exception):
                await message.delete()


def _format_commits(status: UpdateStatus) -> str:
    return "\n".join(f"• {escape_html(commit)}" for commit in status.commits) or "-"


def register_update_handlers(
    router: Router,
    users: UserService,
    on_process_restart: Callable[[], Awaitable[None]] | None,
) -> None:
    def allowed(telegram_id: int) -> bool:
        return users.can_restart_bot(telegram_id)

    async def show_update(query: CallbackQuery, match: Any) -> None:
        language = users.get_language(query.from_user.id)
        if (
            not is_private_callback(query)
            or callback_message(query) is None
            or not allowed(query.from_user.id)
        ):
            await query.answer(text=t(language, "onlySuperAdmin"), show_alert=True)
            return
        with contextlib.suppress(Exception):
            await query.answer()
        with contextlib.suppress(Exception):
            await edit_callback_message(query, t(language, "updateChecking"), parse_mode="HTML")
        try:
            status = await asyncio.wait_for(
                asyncio.to_thread(check_for_updates),
                timeout=UPDATE_HANDLER_TIMEOUT_SECONDS,
            )
        except TimeoutError:
            await _edit_or_send(
                query,
                t(language, "updateTimeout"),
                _update_keyboard(language, show_confirm=False).build(),
            )
            return
        except Exception as error:
            await _edit_or_send(
                query,
                t(language, "updateFailed", {"error": escape_html(str(error)[:300])}),
                _update_keyboard(language, show_confirm=False).build(),
            )
            return
        logger.info(
            "Update check completed",
            {
                "branch": status.branch,
                "available": status.available,
                "behind": status.behind,
                "current": status.current_commit[:7],
                "latest": status.latest_commit[:7],
            },
        )
        if not status.available:
            await _edit_or_send(
                query,
                t(
                    language,
                    "updateUpToDate",
                    {
                        "branch": escape_html(status.branch),
                        "commit": escape_html(status.current_commit[:7]),
                    },
                ),
                _update_keyboard(language, show_confirm=False).build(),
            )
            return
        await _edit_or_send(
            query,
            t(
                language,
                "updateAvailable",
                {
                    "branch": escape_html(status.branch),
                    "current": escape_html(status.current_commit[:7]),
                    "latest": escape_html(status.latest_commit[:7]),
                    "behind": status.behind,
                    "commits": _format_commits(status),
                },
            ),
            _update_keyboard(language, show_confirm=True).build(),
        )

    async def confirm_update(query: CallbackQuery, match: Any) -> None:
        language = users.get_language(query.from_user.id)
        if (
            not is_private_callback(query)
            or callback_message(query) is None
            or not allowed(query.from_user.id)
        ):
            await query.answer(text=t(language, "onlySuperAdmin"), show_alert=True)
            return
        with contextlib.suppress(Exception):
            await query.answer()
        with contextlib.suppress(Exception):
            await edit_callback_message(query, t(language, "updateApplying"), parse_mode="HTML")
        try:
            status = await asyncio.wait_for(
                asyncio.to_thread(apply_update),
                timeout=UPDATE_HANDLER_TIMEOUT_SECONDS,
            )
        except TimeoutError:
            await _edit_or_send(
                query,
                t(language, "updateTimeout"),
                _update_keyboard(language, show_confirm=False).build(),
            )
            return
        except Exception as error:
            await _edit_or_send(
                query,
                t(language, "updateFailed", {"error": escape_html(str(error)[:300])}),
                _update_keyboard(language, show_confirm=False).build(),
            )
            return
        await _edit_or_send(
            query,
            t(
                language,
                "updateSuccess",
                {"commit": escape_html(status.current_commit[:7])},
            ),
        )
        if on_process_restart is not None:
            message = callback_message(query)
            if message is not None:
                set_restart_notice(message.chat.id, message.message_id)
            restart_callback = on_process_restart

            async def restart_later() -> None:
                await asyncio.sleep(0.3)
                await restart_callback()

            asyncio.create_task(restart_later())

    add_callback_handler(router, "admin:update", show_update)
    add_callback_handler(router, "admin:update:confirm", confirm_update)
