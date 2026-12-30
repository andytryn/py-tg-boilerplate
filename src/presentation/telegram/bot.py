from collections.abc import Awaitable, Callable
from typing import Any

from telegram import Update
from telegram.ext import (
    Application,
    ApplicationHandlerStop,
    CommandHandler,
    ContextTypes,
    TypeHandler,
)

from src.application.user_service import UserService
from src.domain.user import Language, User
from src.infrastructure.logging.logger import logger
from src.presentation.telegram.admin_menu import register_admin_menu
from src.presentation.telegram.callback_registration import add_callback_handler
from src.presentation.telegram.i18n import t
from src.presentation.telegram.keyboard import InlineKeyboard
from src.presentation.telegram.notifications import notify_verification_reviewers
from src.presentation.telegram.settings_menu import cancel_pending_input, register_settings_menu
from src.presentation.telegram.shared import is_private_chat, status_message
from src.presentation.telegram.telegram_error import safe_telegram_error_details


def main_menu_keyboard(language: Language, can_access_settings: bool) -> InlineKeyboard | None:
    if not can_access_settings:
        return None
    return InlineKeyboard().text(t(language, "settingsButton"), "settings:open")


def create_telegram_bot(
    token: str,
    users: UserService,
    on_restart: Callable[[], Awaitable[None]],
    on_shutdown: Callable[[], Awaitable[None]],
) -> Application:
    application = Application.builder().token(token).build()

    async def profile_middleware(update: Update, context: Any) -> None:
        tg_user = update.effective_user
        chat = update.effective_chat
        if (
            tg_user is not None
            and chat is not None
            and chat.type == "private"
            and (update.message is not None or update.callback_query is not None)
        ):
            try:
                existing = users.find_by_telegram_id(tg_user.id)
                if (
                    existing is not None
                    and existing.status == "verified"
                    and not existing.username
                    and tg_user.username
                ):
                    users.register(
                        tg_user.id,
                        tg_user.username,
                        tg_user.first_name,
                        tg_user.last_name,
                    )
            except Exception as error:
                logger.warn(
                    "Could not refresh Telegram profile",
                    {
                        "telegramId": tg_user.id,
                        **safe_telegram_error_details(error),
                    },
                )

        if chat is not None and chat.type != "private":
            if (
                update.message is not None
                and update.message.text
                and update.message.text.startswith("/")
            ):
                language = (
                    users.get_language(tg_user.id)
                    if tg_user is not None and users.find_by_telegram_id(tg_user.id) is not None
                    else "id"
                )
                await update.message.reply_text(t(language, "onlyPrivate"))
            raise ApplicationHandlerStop

    application.add_handler(TypeHandler(Update, profile_middleware), group=-1)

    async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        tg_user = update.effective_user
        message = update.message
        if tg_user is None or message is None:
            return
        cancel_pending_input(tg_user.id)
        existing_user = users.find_by_telegram_id(tg_user.id)
        had_pending_request = (
            existing_user is not None
            and existing_user.status == "pending"
            and users.has_pending_verification_request(tg_user.id)
        )
        try:
            user: User = users.register(
                tg_user.id,
                tg_user.username,
                tg_user.first_name,
                tg_user.last_name,
            )
        except Exception as error:
            logger.error(
                "Could not register Telegram user",
                {
                    "telegramId": tg_user.id,
                    **safe_telegram_error_details(error),
                },
            )
            await message.reply_text(t("id", "startupError"))
            return
        logger.info(
            "Telegram user registered or refreshed",
            {"telegramId": user.telegram_id, "status": user.status},
        )
        if user.status == "pending" and (
            existing_user is None or existing_user.status == "rejected" or not had_pending_request
        ):
            await notify_verification_reviewers(context, users, user)
        language = users.get_language(user.telegram_id)
        if user.status == "blocked":
            await message.reply_text(status_message(user.status, language))
            return
        if user.status != "verified":
            await message.reply_text(
                f"{t(language, 'greeting', {'name': user.first_name})}\n\n"
                f"{status_message(user.status, language)}"
            )
            return
        keyboard = main_menu_keyboard(language, users.can_access_settings_menu(user.telegram_id))
        await message.reply_text(
            t(language, "hello", {"name": user.first_name}),
            reply_markup=keyboard.build() if keyboard is not None else None,
        )

    async def cancel_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        tg_user = update.effective_user
        message = update.message
        if tg_user is None or message is None or not is_private_chat(update):
            return
        if cancel_pending_input(tg_user.id):
            await message.reply_text(t(users.get_language(tg_user.id), "cancelled"))
        else:
            await message.reply_text(t(users.get_language(tg_user.id), "nothingToCancel"))

    application.add_handler(CommandHandler("start", start_handler))
    application.add_handler(CommandHandler("cancel", cancel_handler))

    async def menu_home(update: Update, context: Any) -> None:
        query = update.callback_query
        tg_user = update.effective_user
        if query is None:
            return
        if tg_user is None or not is_private_chat(update):
            language = users.get_language(tg_user.id) if tg_user is not None else "id"
            await query.answer(text=t(language, "homeOnlyPrivate"), show_alert=True)
            return
        user = users.find_by_telegram_id(tg_user.id)
        if user is None or user.status != "verified":
            await query.edit_message_text(
                status_message(
                    user.status if user is not None else None, users.get_language(tg_user.id)
                )
            )
            await query.answer()
            return
        language = users.get_language(user.telegram_id)
        keyboard = main_menu_keyboard(language, users.can_access_settings_menu(user.telegram_id))
        await query.edit_message_text(
            t(language, "hello", {"name": user.first_name}),
            reply_markup=keyboard.build() if keyboard is not None else None,
        )
        await query.answer()

    add_callback_handler(application, "menu:home", menu_home)

    register_settings_menu(application, users)
    register_admin_menu(application, users, on_restart, on_shutdown)

    async def error_handler(update: Any, context: ContextTypes.DEFAULT_TYPE) -> None:
        logger.error("Telegram update failed", safe_telegram_error_details(context.error))

    application.add_error_handler(error_handler)

    return application
