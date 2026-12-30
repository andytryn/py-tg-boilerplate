import re
from collections.abc import Callable
from typing import Any

from telegram.ext import Application, CallbackQueryHandler

Callback = Callable[[Any, Any], Any]


def compile_pattern(pattern: str | re.Pattern[str]) -> re.Pattern[str]:
    if isinstance(pattern, re.Pattern):
        return pattern
    if re.search(r"[\^$()\[\]{}|+?*]", pattern):
        return re.compile(pattern)
    return re.compile(f"^{re.escape(pattern)}$")


def add_callback_handler(
    application: Application,
    pattern: str | re.Pattern[str],
    callback: Callback,
) -> None:
    application.add_handler(CallbackQueryHandler(callback, pattern=compile_pattern(pattern)))
