import asyncio
import os
import platform
import shlex
import shutil
import signal
import subprocess
import sys
from pathlib import Path
from typing import Any
from uuid import uuid4

from aiogram import Router
from aiogram.types import CallbackQuery

from src.application.user_service import UserService
from src.domain.user import Language
from src.presentation.telegram.callback_registration import add_callback_handler
from src.presentation.telegram.i18n import t
from src.presentation.telegram.keyboard import InlineKeyboard
from src.presentation.telegram.shared import (
    callback_message,
    edit_callback_message,
    is_private_callback,
)

ROOT = Path(__file__).resolve().parents[4]
UNINSTALL_SCRIPT = ROOT / "uninstall.py"


def uninstall_confirmation_keyboard(language: Language) -> InlineKeyboard:
    keyboard = InlineKeyboard()
    keyboard.text(t(language, "botUninstallConfirmButton"), "admin:uninstall:confirm").row()
    keyboard.text(t(language, "back"), "admin:bot")
    keyboard.text(t(language, "home"), "menu:home")
    return keyboard


def build_uninstall_shell_command() -> str:
    return f"sleep 2; exec {shlex.quote(sys.executable)} {shlex.quote(str(UNINSTALL_SCRIPT))} --yes"


def schedule_bot_uninstall() -> None:
    systemd_run = shutil.which("systemd-run")
    if (
        platform.system() == "Linux"
        and Path("/run/systemd/system").exists()
        and systemd_run is not None
    ):
        unit_name = f"{ROOT.name}-uninstall-{uuid4().hex[:8]}"
        subprocess.run(
            [
                systemd_run,
                f"--unit={unit_name}",
                "--collect",
                "--",
                "/bin/sh",
                "-c",
                build_uninstall_shell_command(),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        return
    subprocess.Popen(
        [sys.executable, str(UNINSTALL_SCRIPT), "--yes"],
        start_new_session=True,
    )


def register_uninstall_handlers(router: Router, users: UserService) -> None:
    async def request_uninstall(query: CallbackQuery, match: Any) -> None:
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
            t(language, "botUninstallConfirm"),
            reply_markup=uninstall_confirmation_keyboard(language).build(),
        )
        await query.answer()

    async def confirm_uninstall(query: CallbackQuery, match: Any) -> None:
        actor_id = query.from_user.id
        language = users.get_language(actor_id)
        if (
            not is_private_callback(query)
            or callback_message(query) is None
            or not users.can_restart_bot(actor_id)
        ):
            await query.answer(text=t(language, "onlySuperAdmin"), show_alert=True)
            return
        try:
            schedule_bot_uninstall()
        except Exception:
            await edit_callback_message(
                query,
                t(language, "botUninstallFailed"),
                parse_mode="HTML",
                reply_markup=uninstall_confirmation_keyboard(language).build(),
            )
            await query.answer()
            return
        await edit_callback_message(query, t(language, "botUninstallScheduled"))
        await query.answer()

        async def stop_bot() -> None:
            await asyncio.sleep(0.5)
            os.kill(os.getpid(), signal.SIGINT)

        asyncio.create_task(stop_bot())

    add_callback_handler(router, "admin:uninstall", request_uninstall)
    add_callback_handler(router, "admin:uninstall:confirm", confirm_uninstall)
