from typing import Any

from telegram.ext import CallbackQueryHandler, MessageHandler

from src.presentation.telegram.settings.index import register_settings_menu


class FakeApplication:
    def __init__(self) -> None:
        self.callback_routes: list[str] = []
        self.message_handlers: list[str] = []

    def add_handler(self, handler: Any, group: int = 0) -> None:
        if isinstance(handler, CallbackQueryHandler):
            pattern = getattr(handler, "pattern", None)
            self.callback_routes.append(getattr(pattern, "pattern", str(pattern)))
        elif isinstance(handler, MessageHandler):
            self.message_handlers.append("message:text")


def test_registers_settings_callbacks_and_input_handlers_exactly_once() -> None:
    application = FakeApplication()
    register_settings_menu(application, {})

    assert len(set(application.callback_routes)) == len(application.callback_routes)
    for route in [
        "settings:open",
        "settings:admin",
        "settings:timezone",
        "settings:timezone:custom",
        "settings:language",
        r"^language:set:(id|en)$",
        r"^timezone:set:(.+)$",
    ]:
        expected = route if route.startswith("^") else f"^{route}$"
        assert expected in application.callback_routes, f"Missing settings callback route: {route}"
    assert application.message_handlers == ["message:text"]
