from dataclasses import dataclass
from typing import Any

from aiogram import Router
from aiogram.filters import Filter
from aiogram.types import CallbackQuery, ForceReply, Message

from src.application.user_service import UserService
from src.domain.user import PERMISSIONS
from src.presentation.telegram.admin.formatting import parse_catalog_input
from src.presentation.telegram.admin.shared import add_main_menu_button, language_for
from src.presentation.telegram.i18n import t
from src.presentation.telegram.keyboard import InlineKeyboard
from src.presentation.telegram.shared import (
    callback_message,
    is_private_callback,
    is_private_message,
)


@dataclass(frozen=True)
class PendingCatalogInput:
    chat_id: int
    message_id: int
    kind: str
    item_id: int | None = None


pending_catalog_inputs: dict[int, PendingCatalogInput] = {}


def cancel_pending_admin_input(telegram_id: int) -> bool:
    return pending_catalog_inputs.pop(telegram_id, None) is not None


async def request_catalog_input(
    query: CallbackQuery,
    users: UserService,
    kind: str,
    item_id: int | None = None,
) -> None:
    actor_id = query.from_user.id if query.from_user is not None else 0
    if kind == "role":
        can_manage_catalog = (
            users.can_access_role_menu(actor_id)
            and (item_id is None or users.can_access_role_detail(actor_id))
            and users.has_permission(actor_id, PERMISSIONS.MENU_ROLE_INPUT)
        )
    else:
        can_manage_catalog = (
            users.can_access_permission_menu(actor_id)
            and (item_id is None or users.can_access_permission_detail(actor_id))
            and users.has_permission(actor_id, PERMISSIONS.MENU_PERMISSION_INPUT)
        )
    if query.from_user is None or not is_private_callback(query) or not can_manage_catalog:
        await query.answer(
            text=t(language_for(query, users), "rolePermissionManage"), show_alert=True
        )
        return
    message = callback_message(query)
    if message is None:
        await query.answer(show_alert=True)
        return
    pending_catalog_inputs[query.from_user.id] = PendingCatalogInput(
        chat_id=message.chat.id,
        message_id=message.message_id,
        kind=kind,
        item_id=item_id,
    )
    language = users.get_language(query.from_user.id)
    await message.reply(
        t(language, "roleInputPrompt" if kind == "role" else "permissionInputPrompt"),
        reply_markup=ForceReply(selective=True),
    )
    await query.answer()


class PendingCatalogInputFilter(Filter):
    async def __call__(self, message: Message) -> bool:
        if message.from_user is None or message.text is None or message.text.startswith("/"):
            return False
        return is_private_message(message) and message.from_user.id in pending_catalog_inputs


def register_catalog_input_handler(router: Router, users: UserService) -> None:
    async def receive_text(message: Message, bot: Any) -> None:
        if message.from_user is None or message.text is None:
            return
        pending = pending_catalog_inputs.get(message.from_user.id)
        if pending is None:
            return
        language = users.get_language(message.from_user.id)
        if pending.kind == "role":
            authorized = (
                users.can_access_role_menu(message.from_user.id)
                and (pending.item_id is None or users.can_access_role_detail(message.from_user.id))
                and users.has_permission(message.from_user.id, PERMISSIONS.MENU_ROLE_INPUT)
            )
        else:
            authorized = (
                users.can_access_permission_menu(message.from_user.id)
                and (
                    pending.item_id is None
                    or users.can_access_permission_detail(message.from_user.id)
                )
                and users.has_permission(message.from_user.id, PERMISSIONS.MENU_PERMISSION_INPUT)
            )
        if not authorized:
            pending_catalog_inputs.pop(message.from_user.id, None)
            await message.answer(t(language, "rolePermissionManage"))
            return
        parsed = parse_catalog_input(message.text)
        if parsed is None:
            await message.answer(t(language, "catalogInputInvalid"))
            return
        try:
            if pending.kind == "role":
                if pending.item_id is None:
                    users.create_role(message.from_user.id, parsed["name"], parsed["description"])
                else:
                    users.update_role(
                        message.from_user.id, pending.item_id, parsed["name"], parsed["description"]
                    )
            elif pending.item_id is None:
                users.create_permission(message.from_user.id, parsed["name"], parsed["description"])
            else:
                users.update_permission(
                    message.from_user.id, pending.item_id, parsed["name"], parsed["description"]
                )
            pending_catalog_inputs.pop(message.from_user.id, None)
            menu_callback = "admin:roles" if pending.kind == "role" else "admin:permissions"
            menu_label = t(language, "roleMenu" if pending.kind == "role" else "permissionMenu")
            keyboard = InlineKeyboard().text(menu_label, menu_callback)
            add_main_menu_button(keyboard, language)
            await bot.edit_message_text(
                chat_id=pending.chat_id,
                message_id=pending.message_id,
                text=t(language, "catalogSaved"),
                reply_markup=keyboard.build(),
            )
            await message.answer(t(language, "catalogSaved"))
        except Exception:
            await message.answer(t(language, "catalogInputInvalid"))

    router.message.register(receive_text, PendingCatalogInputFilter())
