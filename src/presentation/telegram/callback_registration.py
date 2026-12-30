import re
from collections.abc import Callable
from typing import Any

from aiogram import Router
from aiogram.filters import Filter
from aiogram.types import CallbackQuery

Callback = Callable[[CallbackQuery, re.Match[str]], Any]


class CallbackPattern(Filter):
    def __init__(self, pattern: str | re.Pattern[str]) -> None:
        self.pattern = compile_pattern(pattern)

    async def __call__(self, query: CallbackQuery) -> bool | dict[str, Any]:
        if query.data is None:
            return False
        match = self.pattern.search(query.data)
        if match is None:
            return False
        return {"callback_match": match}


def compile_pattern(pattern: str | re.Pattern[str]) -> re.Pattern[str]:
    if isinstance(pattern, re.Pattern):
        return pattern
    if re.search(r"[\^$()\[\]{}|+?*]", pattern):
        return re.compile(pattern)
    return re.compile(f"^{re.escape(pattern)}$")


def add_callback_handler(
    router: Router,
    pattern: str | re.Pattern[str],
    callback: Callback,
) -> None:
    async def handler(query: CallbackQuery, callback_match: re.Match[str]) -> None:
        await callback(query, callback_match)

    router.callback_query.register(handler, CallbackPattern(pattern))
