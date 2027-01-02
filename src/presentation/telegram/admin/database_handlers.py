import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from aiogram import Bot, Router
from aiogram.filters import Filter
from aiogram.types import CallbackQuery, FSInputFile, Message

from src.application.user_service import UserService
from src.domain.user import Language
from src.infrastructure.sqlite.backup import (
    DatabaseBackupError,
    export_database,
    import_database,
    reset_database,
    validate_database_file,
)
from src.presentation.telegram.callback_registration import add_callback_handler
from src.presentation.telegram.i18n import t
from src.presentation.telegram.keyboard import InlineKeyboard
from src.presentation.telegram.shared import (
    callback_message,
    edit_callback_message,
    is_private_callback,
    is_private_message,
)
from src.presentation.telegram.telegram_formatting import escape_html

MIGRATIONS_PATH = Path(__file__).resolve().parents[4] / "db" / "migrations"
MAX_DATABASE_IMPORT_BYTES = 20 * 1024 * 1024
ALLOWED_DATABASE_SUFFIXES = frozenset({".sqlite", ".sqlite3", ".db"})


@dataclass(frozen=True)
class PendingDatabaseImportRequest:
    chat_id: int
    message_id: int


@dataclass(frozen=True)
class PendingDatabaseImportConfirmation:
    path: Path
    filename: str


pending_database_import_requests: dict[int, PendingDatabaseImportRequest] = {}
pending_database_import_confirmations: dict[int, PendingDatabaseImportConfirmation] = {}


def cancel_pending_database_import(telegram_id: int) -> bool:
    cancelled = pending_database_import_requests.pop(telegram_id, None) is not None
    confirmation = pending_database_import_confirmations.pop(telegram_id, None)
    if confirmation is not None:
        confirmation.path.unlink(missing_ok=True)
        cancelled = True
    return cancelled


def database_menu_keyboard(language: Language) -> InlineKeyboard:
    keyboard = InlineKeyboard()
    keyboard.text(t(language, "databaseExportButton"), "admin:database:export")
    keyboard.text(t(language, "databaseImportButton"), "admin:database:import")
    keyboard.row().text(t(language, "back"), "admin:bot")
    keyboard.text(t(language, "home"), "menu:home")
    return keyboard


def _import_keyboard(language: Language) -> InlineKeyboard:
    keyboard = InlineKeyboard()
    keyboard.text(t(language, "back"), "admin:database")
    keyboard.text(t(language, "home"), "menu:home")
    return keyboard


def _confirmation_keyboard(language: Language) -> InlineKeyboard:
    keyboard = InlineKeyboard()
    keyboard.text(t(language, "databaseImportConfirmButton"), "admin:database:import:confirm").row()
    keyboard.text(t(language, "databaseImportCancelButton"), "admin:database:import:cancel")
    return keyboard


def _reset_confirmation_keyboard(language: Language) -> InlineKeyboard:
    keyboard = InlineKeyboard()
    keyboard.text(
        t(language, "databaseResetConfirmButton"),
        "admin:database:reset:confirm",
    ).row()
    keyboard.text(t(language, "back"), "admin:bot")
    keyboard.text(t(language, "home"), "menu:home")
    return keyboard


def _reset_result_keyboard(language: Language) -> InlineKeyboard:
    keyboard = InlineKeyboard()
    keyboard.text(t(language, "back"), "admin:bot")
    keyboard.text(t(language, "home"), "menu:home")
    return keyboard


def _temp_database_path(prefix: str) -> Path:
    directory = Path(tempfile.gettempdir()) / "py-tg-boilerplate-database"
    directory.mkdir(parents=True, exist_ok=True)
    return directory / f"{prefix}-{uuid4().hex}.sqlite"


async def show_database_menu(query: CallbackQuery, users: UserService) -> None:
    actor_id = query.from_user.id
    if (
        not is_private_callback(query)
        or callback_message(query) is None
        or not users.can_restart_bot(actor_id)
    ):
        await query.answer(
            text=t(users.get_language(actor_id), "onlySuperAdmin"),
            show_alert=True,
        )
        return
    language = users.get_language(actor_id)
    await edit_callback_message(
        query,
        t(language, "databaseTitle"),
        reply_markup=database_menu_keyboard(language).build(),
    )
    await query.answer()


class PendingDatabaseImportFilter(Filter):
    async def __call__(self, message: Message) -> bool:
        if message.from_user is None or not is_private_message(message):
            return False
        return message.from_user.id in pending_database_import_requests


def register_database_handlers(router: Router, users: UserService) -> None:
    async def open_database(query: CallbackQuery, match: Any) -> None:
        await show_database_menu(query, users)

    async def export_handler(query: CallbackQuery, match: Any) -> None:
        actor_id = query.from_user.id
        language = users.get_language(actor_id)
        if (
            not is_private_callback(query)
            or callback_message(query) is None
            or not users.can_restart_bot(actor_id)
        ):
            await query.answer(text=t(language, "onlySuperAdmin"), show_alert=True)
            return
        bot = query.bot
        if bot is None:
            await query.answer(text=t(language, "databaseExportFailed"), show_alert=True)
            return
        filename = f"py-tg-boilerplate-backup-{datetime.now(UTC):%Y%m%d-%H%M%S}.sqlite"
        destination = _temp_database_path("export")
        try:
            from src.infrastructure.sqlite.database import database

            export_database(database, destination)
            await query.answer(text=t(language, "databaseExported"))
            await bot.send_document(
                chat_id=actor_id,
                document=FSInputFile(destination, filename=filename),
                caption=f"🗄️ {t(language, 'databaseExportCaption')}",
            )
        except DatabaseBackupError:
            await query.answer(text=t(language, "databaseExportFailed"), show_alert=True)
        finally:
            destination.unlink(missing_ok=True)

    async def request_reset(query: CallbackQuery, match: Any) -> None:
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
            t(language, "databaseResetConfirm"),
            reply_markup=_reset_confirmation_keyboard(language).build(),
        )
        await query.answer()

    async def confirm_reset(query: CallbackQuery, match: Any) -> None:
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
            from src.infrastructure.sqlite.database import database

            reset_database(database, MIGRATIONS_PATH)
        except DatabaseBackupError as error:
            await edit_callback_message(
                query,
                t(language, "databaseResetFailed", {"error": escape_html(str(error))}),
                parse_mode="HTML",
                reply_markup=_reset_result_keyboard(language).build(),
            )
        else:
            await edit_callback_message(
                query,
                t(language, "databaseResetSuccess"),
                parse_mode="HTML",
                reply_markup=_reset_result_keyboard(language).build(),
            )
        await query.answer()

    async def request_import(query: CallbackQuery, match: Any) -> None:
        actor_id = query.from_user.id
        language = users.get_language(actor_id)
        if (
            not is_private_callback(query)
            or callback_message(query) is None
            or not users.can_restart_bot(actor_id)
        ):
            await query.answer(text=t(language, "onlySuperAdmin"), show_alert=True)
            return
        message = callback_message(query)
        if message is None:
            await query.answer(show_alert=True)
            return
        pending_database_import_requests[actor_id] = PendingDatabaseImportRequest(
            chat_id=message.chat.id,
            message_id=message.message_id,
        )
        await edit_callback_message(
            query,
            t(language, "databaseImportPrompt"),
            reply_markup=_import_keyboard(language).build(),
        )
        await query.answer()

    async def confirm_import(query: CallbackQuery, match: Any) -> None:
        actor_id = query.from_user.id
        language = users.get_language(actor_id)
        if (
            not is_private_callback(query)
            or callback_message(query) is None
            or not users.can_restart_bot(actor_id)
        ):
            await query.answer(text=t(language, "onlySuperAdmin"), show_alert=True)
            return
        pending = pending_database_import_confirmations.pop(actor_id, None)
        if pending is None:
            await query.answer(text=t(language, "databaseImportNoPending"), show_alert=True)
            return
        try:
            from src.infrastructure.sqlite.database import database

            import_database(database, pending.path, MIGRATIONS_PATH)
        except DatabaseBackupError as error:
            await edit_callback_message(
                query,
                t(
                    language,
                    "databaseImportFailed",
                    {"error": escape_html(str(error))},
                ),
                parse_mode="HTML",
                reply_markup=_import_keyboard(language).build(),
            )
        else:
            await edit_callback_message(
                query,
                t(language, "databaseImportSuccess"),
                parse_mode="HTML",
                reply_markup=_import_keyboard(language).build(),
            )
        finally:
            pending.path.unlink(missing_ok=True)
            await query.answer()

    async def cancel_import(query: CallbackQuery, match: Any) -> None:
        actor_id = query.from_user.id
        language = users.get_language(actor_id)
        if (
            not is_private_callback(query)
            or callback_message(query) is None
            or not users.can_restart_bot(actor_id)
        ):
            await query.answer(text=t(language, "onlySuperAdmin"), show_alert=True)
            return
        pending = pending_database_import_confirmations.pop(actor_id, None)
        if pending is not None:
            pending.path.unlink(missing_ok=True)
        await show_database_menu(query, users)

    async def receive_document(message: Message, bot: Bot) -> None:
        if message.from_user is None:
            return
        actor_id = message.from_user.id
        pending = pending_database_import_requests.get(actor_id)
        if pending is None:
            return
        language = users.get_language(actor_id)
        if not users.can_restart_bot(actor_id):
            pending_database_import_requests.pop(actor_id, None)
            await message.answer(t(language, "accessDenied"))
            return
        if message.document is None:
            await message.answer(t(language, "databaseImportDocumentRequired"))
            return
        document = message.document
        filename = document.file_name or ""
        if Path(filename).suffix.lower() not in ALLOWED_DATABASE_SUFFIXES:
            await message.answer(t(language, "databaseImportInvalid"))
            return
        if document.file_size is not None and document.file_size > MAX_DATABASE_IMPORT_BYTES:
            await message.answer(t(language, "databaseImportTooLarge"))
            return
        destination = _temp_database_path("import")
        try:
            await bot.download(document, destination=destination)
            validate_database_file(destination)
        except Exception:
            destination.unlink(missing_ok=True)
            await message.answer(t(language, "databaseImportInvalid"))
            return
        pending_database_import_requests.pop(actor_id, None)
        pending_database_import_confirmations[actor_id] = PendingDatabaseImportConfirmation(
            path=destination,
            filename=filename,
        )
        await message.answer(
            t(language, "databaseImportConfirm", {"filename": escape_html(filename)}),
            parse_mode="HTML",
            reply_markup=_confirmation_keyboard(language).build(),
        )

    add_callback_handler(router, "admin:database", open_database)
    add_callback_handler(router, "admin:database:export", export_handler)
    add_callback_handler(router, "admin:database:reset", request_reset)
    add_callback_handler(router, "admin:database:reset:confirm", confirm_reset)
    add_callback_handler(router, "admin:database:import", request_import)
    add_callback_handler(router, "admin:database:import:confirm", confirm_import)
    add_callback_handler(router, "admin:database:import:cancel", cancel_import)
    router.message.register(receive_document, PendingDatabaseImportFilter())
