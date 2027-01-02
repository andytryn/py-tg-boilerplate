from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware, Bot, Dispatcher, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, ErrorEvent, Message, TelegramObject, Update

from src.application.user_service import UserService
from src.domain.user import Language, User
from src.infrastructure.logging.logger import logger
from src.presentation.telegram.admin_menu import register_admin_menu
from src.presentation.telegram.callback_registration import add_callback_handler
from src.presentation.telegram.i18n import t
from src.presentation.telegram.keyboard import InlineKeyboard
from src.presentation.telegram.notifications import notify_verification_reviewers
from src.presentation.telegram.settings_menu import cancel_pending_input, register_settings_menu
from src.presentation.telegram.shared import (
    callback_message,
    edit_callback_message,
    is_private_callback,
    is_private_message,
    status_message,
)
from src.presentation.telegram.telegram_error import safe_telegram_error_details


def main_menu_keyboard(language: Language, can_access_settings: bool) -> InlineKeyboard | None:
    if not can_access_settings:
        return None
    return InlineKeyboard().text(t(language, "settingsButton"), "settings:open")


class ProfileMiddleware(BaseMiddleware):
    def __init__(self, users: UserService) -> None:
        self.users = users

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Update):
            return await handler(event, data)
        message = event.message
        query = event.callback_query
        tg_user = message.from_user if message is not None else (query.from_user if query else None)
        chat = (
            message.chat
            if message is not None
            else (query.message.chat if query is not None and query.message is not None else None)
        )
        if (
            tg_user is not None
            and chat is not None
            and chat.type == "private"
            and (message is not None or query is not None)
        ):
            try:
                existing = self.users.find_by_telegram_id(tg_user.id)
                if (
                    existing is not None
                    and existing.status == "verified"
                    and not existing.username
                    and tg_user.username
                ):
                    self.users.register(
                        tg_user.id,
                        tg_user.username,
                        tg_user.first_name,
                        tg_user.last_name,
                    )
            except Exception as error:
                logger.warn(
                    "Could not refresh Telegram profile",
                    {"telegramId": tg_user.id, **safe_telegram_error_details(error)},
                )

        if chat is not None and chat.type != "private":
            if message is not None and message.text and message.text.startswith("/"):
                language = (
                    self.users.get_language(tg_user.id)
                    if tg_user is not None
                    and self.users.find_by_telegram_id(tg_user.id) is not None
                    else "id"
                )
                await message.answer(t(language, "onlyPrivate"))
            return None

        return await handler(event, data)


def create_telegram_bot(
    bot: Bot,
    users: UserService,
    on_restart: Callable[[], Awaitable[None]],
    on_shutdown: Callable[[], Awaitable[None]],
    on_process_restart: Callable[[], Awaitable[None]] | None = None,
) -> Dispatcher:
    dispatcher = Dispatcher()
    dispatcher.update.outer_middleware(ProfileMiddleware(users))
    router = Router(name="boilerplate")

    async def start_handler(message: Message, bot: Bot) -> None:
        tg_user = message.from_user
        if tg_user is None:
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
                {"telegramId": tg_user.id, **safe_telegram_error_details(error)},
            )
            await message.answer(t("id", "startupError"))
            return
        logger.info(
            "Telegram user registered or refreshed",
            {"telegramId": user.telegram_id, "status": user.status},
        )
        if user.status == "pending" and (
            existing_user is None or existing_user.status == "rejected" or not had_pending_request
        ):
            await notify_verification_reviewers(bot, users, user)
        language = users.get_language(user.telegram_id)
        if user.status == "blocked":
            await message.answer(status_message(user.status, language))
            return
        if user.status != "verified":
            await message.answer(
                f"{t(language, 'greeting', {'name': user.first_name})}\n\n"
                f"{status_message(user.status, language)}"
            )
            return
        keyboard = main_menu_keyboard(language, users.can_access_settings_menu(user.telegram_id))
        await message.answer(
            t(language, "hello", {"name": user.first_name}),
            reply_markup=keyboard.build() if keyboard is not None else None,
        )

    async def cancel_handler(message: Message) -> None:
        tg_user = message.from_user
        if tg_user is None or not is_private_message(message):
            return
        if cancel_pending_input(tg_user.id):
            await message.answer(t(users.get_language(tg_user.id), "cancelled"))
        else:
            await message.answer(t(users.get_language(tg_user.id), "nothingToCancel"))

    async def menu_home(query: CallbackQuery, match: Any) -> None:
        if callback_message(query) is None:
            await query.answer()
            return
        if not is_private_callback(query):
            await query.answer(
                text=t(users.get_language(query.from_user.id), "homeOnlyPrivate"), show_alert=True
            )
            return
        user = users.find_by_telegram_id(query.from_user.id)
        if user is None or user.status != "verified":
            await edit_callback_message(
                query,
                status_message(
                    user.status if user is not None else None,
                    users.get_language(query.from_user.id),
                ),
            )
            await query.answer()
            return
        language = users.get_language(user.telegram_id)
        keyboard = main_menu_keyboard(language, users.can_access_settings_menu(user.telegram_id))
        await edit_callback_message(
            query,
            t(language, "hello", {"name": user.first_name}),
            reply_markup=keyboard.build() if keyboard is not None else None,
        )
        await query.answer()

    router.message.register(start_handler, Command("start"))
    router.message.register(cancel_handler, Command("cancel"))
    add_callback_handler(router, "menu:home", menu_home)
    register_settings_menu(router, users)
    register_admin_menu(router, users, on_restart, on_shutdown, on_process_restart)

    async def error_handler(event: ErrorEvent) -> bool:
        logger.error("Telegram update failed", safe_telegram_error_details(event.exception))
        return True

    router.errors.register(error_handler)
    dispatcher.include_router(router)
    return dispatcher
