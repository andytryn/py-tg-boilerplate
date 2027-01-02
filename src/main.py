import asyncio
import contextlib
import os
import signal
import sys
from typing import Any

from aiogram import Bot, Dispatcher
from aiogram.types import (
    BotCommand,
    BotCommandScopeAllGroupChats,
    BotCommandScopeAllPrivateChats,
)

from src.application.user_service import UserService
from src.config.env import env
from src.infrastructure.logging.logger import logger
from src.infrastructure.restart_notice import pop_restart_notice
from src.infrastructure.scheduler.scheduler import Scheduler
from src.infrastructure.sqlite.database import database, user_repository
from src.presentation.telegram.bot import create_telegram_bot
from src.presentation.telegram.i18n import t as translate
from src.presentation.telegram.telegram_error import safe_telegram_error_details

user_service = UserService(user_repository, env.super_admin_telegram_id)
scheduler = Scheduler(logger)


async def register_bot_commands(bot: Bot) -> None:
    commands = [
        BotCommand(command="start", description="Register or open the main menu"),
        BotCommand(command="cancel", description="Cancel the current input operation"),
    ]
    localized_commands = {
        "id": [
            BotCommand(command="start", description="Daftar atau buka menu utama"),
            BotCommand(command="cancel", description="Batalkan input yang sedang berlangsung"),
        ],
        "en": commands,
    }
    try:
        await bot.set_my_commands(commands, scope=BotCommandScopeAllPrivateChats())
        for language, localized in localized_commands.items():
            await bot.set_my_commands(
                localized,
                scope=BotCommandScopeAllPrivateChats(),
                language_code=language,
            )
        await bot.delete_my_commands(scope=BotCommandScopeAllGroupChats())
        logger.info("Indonesian and English Telegram command menus registered.")
    except Exception as error:
        logger.warn(
            "Could not register Telegram command menus; bot polling will continue",
            safe_telegram_error_details(error),
        )


async def run() -> None:
    stopping = False
    stop_event = asyncio.Event()
    polling_task: asyncio.Task[None] | None = None
    dispatcher: Dispatcher

    bot = Bot(token=env.bot_token)

    async def start_polling() -> None:
        nonlocal polling_task
        polling_task = asyncio.create_task(dispatcher.start_polling(bot, handle_signals=False))

    async def restart_process() -> None:
        logger.warn("Bot process restarting.")
        database.close()
        os.execv(sys.executable, [sys.executable, "-m", "src.main"])

    async def shutdown(reason: str) -> None:
        nonlocal stopping
        if stopping:
            return
        stopping = True
        logger.info(f"Shutting down bot ({reason}).")
        stop_event.set()

    dispatcher = create_telegram_bot(
        bot,
        user_service,
        restart_process,
        lambda: shutdown("admin request"),
        restart_process,
    )

    loop = asyncio.get_running_loop()

    def handle_signal(reason: str) -> None:
        loop.call_soon_threadsafe(lambda: asyncio.ensure_future(shutdown(reason)))

    for signal_name in ("SIGINT", "SIGTERM"):
        signal_value = getattr(signal, signal_name, None)
        if signal_value is not None:
            with contextlib.suppress(ValueError, OSError):
                signal.signal(
                    signal_value, lambda _signum, _frame, name=signal_name: handle_signal(name)
                )

    await register_bot_commands(bot)
    scheduler.start()
    await start_polling()
    try:
        me = await bot.get_me()
        logger.info(f"Bot @{me.username} is running.")
    except Exception:
        logger.warn("Could not load bot profile before polling.")

    async def notify_restart_complete() -> None:
        notice = pop_restart_notice()
        if notice is None:
            return
        chat_id, message_id = notice
        language = user_service.get_language(chat_id)
        text = translate(language, "restartSuccess")
        if message_id is not None:
            try:
                await bot.edit_message_text(
                    chat_id=chat_id,
                    message_id=message_id,
                    text=text,
                    parse_mode="HTML",
                )
                return
            except Exception:
                pass
        try:
            await bot.send_message(chat_id=chat_id, text=text, parse_mode="HTML")
        except Exception as error:
            logger.warn(
                "Could not send restart completion message",
                safe_telegram_error_details(error),
            )

    await notify_restart_complete()

    await stop_event.wait()

    await dispatcher.stop_polling()
    if polling_task is not None:
        with contextlib.suppress(Exception):
            await polling_task
    await scheduler.stop()
    await bot.session.close()
    database.close()
    logger.info("Bot stopped and database closed.")


def main() -> Any:
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(run())


if __name__ == "__main__":
    main()
