import asyncio
from types import SimpleNamespace
from typing import Any, cast

import pytest
from aiogram.exceptions import TelegramBadRequest

from src.presentation.telegram import shared as shared_module
from src.presentation.telegram.shared import edit_callback_message


class FakeMessage:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.answers: list[str] = []
        self.deleted = False
        self.edit_calls = 0
        self.chat = SimpleNamespace(id=42)

    async def edit_text(
        self,
        text: str,
        reply_markup: Any = None,
        parse_mode: str | None = None,
    ) -> None:
        self.edit_calls += 1
        if self.error is not None:
            raise self.error

    async def answer(
        self,
        text: str,
        reply_markup: Any = None,
        parse_mode: str | None = None,
    ) -> None:
        self.answers.append(text)

    async def delete(self) -> None:
        self.deleted = True


class FakeQuery:
    def __init__(self, message: FakeMessage) -> None:
        self.message = message
        self.answered = False

    async def answer(self, text: str | None = None, show_alert: bool = False) -> None:
        self.answered = True


def test_ignores_unchanged_callback_message() -> None:
    error = TelegramBadRequest(method=None, message="message is not modified")  # type: ignore[arg-type]
    query = FakeQuery(FakeMessage(error))
    asyncio.run(edit_callback_message(cast(Any, query), "same", parse_mode="HTML"))


def test_reraises_other_telegram_errors() -> None:
    error = TelegramBadRequest(method=None, message="message is too long")  # type: ignore[arg-type]
    query = FakeQuery(FakeMessage(error))
    with pytest.raises(TelegramBadRequest):
        asyncio.run(edit_callback_message(cast(Any, query), "text", parse_mode="HTML"))


def test_replaces_message_when_edit_hits_flood_control() -> None:
    error = TelegramBadRequest(
        method=None,  # type: ignore[arg-type]
        message=(
            "Flood control exceeded on method 'EditMessageText' in chat 1. Retry in 60 seconds."
        ),
    )
    message = FakeMessage(error)
    query = FakeQuery(message)
    asyncio.run(edit_callback_message(cast(Any, query), "new screen", parse_mode="HTML"))
    assert message.answers == ["new screen"]
    assert message.deleted is True


def test_skips_edit_attempts_after_flood_control() -> None:
    shared_module._EDIT_FLOOD_UNTIL.clear()
    error = TelegramBadRequest(
        method=None,  # type: ignore[arg-type]
        message=(
            "Flood control exceeded on method 'EditMessageText' in chat 42. Retry in 60 seconds."
        ),
    )
    messages = [FakeMessage(error), FakeMessage()]
    queries = [FakeQuery(message) for message in messages]

    asyncio.run(edit_callback_message(cast(Any, queries[0]), "first", parse_mode="HTML"))
    asyncio.run(edit_callback_message(cast(Any, queries[1]), "second", parse_mode="HTML"))

    assert messages[0].edit_calls == 1
    assert messages[0].deleted is True
    assert messages[1].edit_calls == 0
    assert messages[1].answers == ["second"]
    assert messages[1].deleted is True
