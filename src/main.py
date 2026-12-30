import asyncio
import contextlib
import signal
from typing import Any

from telegram import BotCommand, BotCommandScopeAllGroupChats, BotCommandScopeAllPrivateChats
from telegram.ext import Application

from src.application.user_service import UserService
from src.config.env import env
from src.infrastructure.logging.logger import logger
from src.infrastructure.scheduler.scheduler import Scheduler
from src.infrastructure.sqlite.database import database, user_repository
from src.presentation.telegram.bot import create_telegram_bot
from src.presentation.telegram.telegram_error import safe_telegram_error_details

user_service = UserService(user_repository, env.super_admin_telegram_id)
scheduler = Scheduler(logger)


async def register_bot_commands(application: Application) -> None:
    commands = [
        BotCommand("start", "Register or open the main menu"),
        BotCommand("cancel", "Cancel the current input operation"),
    ]
    localized_commands = {
        "id": [
            BotCommand("start", "Daftar atau buka menu utama"),
            BotCommand("cancel", "Batalkan input yang sedang berlangsung"),
        ],
        "en": commands,
    }
    try:
        await application.bot.set_my_commands(commands, scope=BotCommandScopeAllPrivateChats())
        for language, localized in localized_commands.items():
            await application.bot.set_my_commands(
                localized,
                scope=BotCommandScopeAllPrivateChats(),
                language_code=language,
            )
        await application.bot.delete_my_commands(scope=BotCommandScopeAllGroupChats())
        logger.info("Indonesian and English Telegram command menus registered.")
    except Exception as error:
        logger.warn(
            "Could not register Telegram command menus; bot polling will continue",
            safe_telegram_error_details(error),
        )


async def run() -> None:
    stopping = False
    restarting = False
    stop_event = asyncio.Event()
    application: Application | None = None

    async def restart_bot() -> None:
        nonlocal restarting
        if stopping or restarting or application is None:
            return
        restarting = True
        logger.warn("Bot restart requested by super administrator.")
        await application.updater.stop()  # type: ignore[union-attr]
        if stopping:
            return
        await asyncio.sleep(0.5)
        restarting = False
        await application.updater.start_polling()  # type: ignore[union-attr]

    async def shutdown(reason: str) -> None:
        nonlocal stopping
        if stopping:
            return
        stopping = True
        logger.info(f"Shutting down bot ({reason}).")
        stop_event.set()

    application = create_telegram_bot(
        env.bot_token,
        user_service,
        restart_bot,
        lambda: shutdown("admin request"),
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

    await register_bot_commands(application)
    scheduler.start()
    await application.initialize()
    await application.start()
    await application.updater.start_polling()  # type: ignore[union-attr]
    logger.info(f"Bot @{application.bot.username} is running.")

    await stop_event.wait()

    await application.updater.stop()  # type: ignore[union-attr]
    await scheduler.stop()
    await application.stop()
    await application.shutdown()
    database.close()
    logger.info("Bot stopped and database closed.")


def main() -> Any:
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(run())


if __name__ == "__main__":
    main()
