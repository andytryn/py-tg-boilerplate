import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from src.presentation.telegram.admin.shared import add_main_menu_button
from src.presentation.telegram.callback_registration import add_callback_handler
from src.presentation.telegram.i18n import t
from src.presentation.telegram.keyboard import InlineKeyboard
from src.presentation.telegram.shared import is_private_chat


async def show_bot_settings(update: Any, users: Any) -> None:
    query = update.callback_query
    actor = update.effective_user
    if actor is None or not is_private_chat(update) or not users.can_access_bot_menu(actor.id):
        language = users.get_language(actor.id) if actor is not None else "id"
        await query.answer(text=t(language, "onlySuperAdmin"), show_alert=True)
        return
    language = users.get_language(actor.id)
    keyboard = InlineKeyboard()
    if users.has_permission(actor.id, "bot:restart"):
        keyboard.text(t(language, "restart"), "admin:restart")
    if users.has_permission(actor.id, "bot:shutdown"):
        keyboard.text(t(language, "shutdown"), "admin:shutdown")
    keyboard.row().text(t(language, "back"), "admin:home")
    add_main_menu_button(keyboard, language)
    await query.edit_message_text(t(language, "botSettingsTitle"), reply_markup=keyboard.build())
    await query.answer()


def register_confirm_action(
    application: Any,
    users: Any,
    action: str,
    callback: Callable[[], Awaitable[None]],
) -> None:
    def can_perform_action(telegram_id: int) -> bool:
        try:
            users.require_bot_action(telegram_id, action)
            return True
        except Exception:
            return False

    async def request_confirmation(update: Any, context: Any) -> None:
        query = update.callback_query
        actor = update.effective_user
        if actor is None or not is_private_chat(update) or not can_perform_action(actor.id):
            language = users.get_language(actor.id) if actor is not None else "id"
            await query.answer(text=t(language, "onlySuperAdmin"), show_alert=True)
            return
        language = users.get_language(actor.id)
        is_restart = action == "restart"
        keyboard = (
            InlineKeyboard()
            .text(
                t(language, "confirmRestart" if is_restart else "confirmShutdown"),
                f"admin:{action}:confirm",
            )
            .row()
            .text(t(language, "back"), "admin:bot")
        )
        add_main_menu_button(keyboard, language)
        await query.edit_message_text(
            t(language, "confirm" if is_restart else "confirmStop"),
            reply_markup=keyboard.build(),
        )
        await query.answer()

    async def confirm(update: Any, context: Any) -> None:
        query = update.callback_query
        actor = update.effective_user
        if actor is None or not is_private_chat(update) or not can_perform_action(actor.id):
            language = users.get_language(actor.id) if actor is not None else "id"
            await query.answer(text=t(language, "onlySuperAdmin"), show_alert=True)
            return
        language = users.get_language(actor.id)
        await query.edit_message_text(
            t(language, "restarting" if action == "restart" else "shuttingDown")
        )
        await query.answer()

        async def run_later() -> None:
            await asyncio.sleep(0.1)
            await callback()

        asyncio.create_task(run_later())

    add_callback_handler(application, f"admin:{action}", request_confirmation)
    add_callback_handler(application, f"admin:{action}:confirm", confirm)
