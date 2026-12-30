from dataclasses import dataclass
from typing import Any

from telegram import ForceReply
from telegram.ext import MessageHandler, filters

from src.domain.user import PERMISSIONS
from src.presentation.telegram.admin.formatting import parse_catalog_input
from src.presentation.telegram.admin.shared import add_main_menu_button, language_for
from src.presentation.telegram.i18n import t
from src.presentation.telegram.keyboard import InlineKeyboard
from src.presentation.telegram.shared import is_private_chat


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
    update: Any,
    users: Any,
    kind: str,
    item_id: int | None = None,
) -> None:
    query = update.callback_query
    actor = update.effective_user
    actor_id = actor.id if actor is not None else 0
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
    if actor is None or not is_private_chat(update) or not can_manage_catalog:
        await query.answer(
            text=t(language_for(update, users), "rolePermissionManage"), show_alert=True
        )
        return
    message = query.message
    if message is None:
        await query.answer(show_alert=True)
        return
    pending_catalog_inputs[actor.id] = PendingCatalogInput(
        chat_id=message.chat.id,
        message_id=message.message_id,
        kind=kind,
        item_id=item_id,
    )
    language = users.get_language(actor.id)
    await message.reply_text(
        t(language, "roleInputPrompt" if kind == "role" else "permissionInputPrompt"),
        reply_markup=ForceReply(selective=True),
    )
    await query.answer()


def register_catalog_input_handler(application: Any, users: Any) -> None:
    async def receive_text(update: Any, context: Any) -> None:
        message = update.message
        actor = update.effective_user
        if message is None or actor is None or not is_private_chat(update):
            return
        pending = pending_catalog_inputs.get(actor.id)
        if pending is None or message.text is None or message.text.startswith("/"):
            return
        language = users.get_language(actor.id)
        if pending.kind == "role":
            authorized = (
                users.can_access_role_menu(actor.id)
                and (pending.item_id is None or users.can_access_role_detail(actor.id))
                and users.has_permission(actor.id, PERMISSIONS.MENU_ROLE_INPUT)
            )
        else:
            authorized = (
                users.can_access_permission_menu(actor.id)
                and (pending.item_id is None or users.can_access_permission_detail(actor.id))
                and users.has_permission(actor.id, PERMISSIONS.MENU_PERMISSION_INPUT)
            )
        if not authorized:
            pending_catalog_inputs.pop(actor.id, None)
            await message.reply_text(t(language, "rolePermissionManage"))
            return
        parsed = parse_catalog_input(message.text)
        if parsed is None:
            await message.reply_text(t(language, "catalogInputInvalid"))
            return
        try:
            if pending.kind == "role":
                if pending.item_id is None:
                    users.create_role(actor.id, parsed["name"], parsed["description"])
                else:
                    users.update_role(
                        actor.id, pending.item_id, parsed["name"], parsed["description"]
                    )
            elif pending.item_id is None:
                users.create_permission(actor.id, parsed["name"], parsed["description"])
            else:
                users.update_permission(
                    actor.id, pending.item_id, parsed["name"], parsed["description"]
                )
            pending_catalog_inputs.pop(actor.id, None)
            menu_callback = "admin:roles" if pending.kind == "role" else "admin:permissions"
            menu_label = t(language, "roleMenu" if pending.kind == "role" else "permissionMenu")
            keyboard = InlineKeyboard().text(menu_label, menu_callback)
            add_main_menu_button(keyboard, language)
            await context.bot.edit_message_text(
                chat_id=pending.chat_id,
                message_id=pending.message_id,
                text=t(language, "catalogSaved"),
                reply_markup=keyboard.build(),
            )
            await message.reply_text(t(language, "catalogSaved"))
        except Exception:
            await message.reply_text(t(language, "catalogInputInvalid"))

    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, receive_text), group=2)
