from typing import Any

from telegram.ext import CallbackQueryHandler, MessageHandler

from src.presentation.telegram.admin.index import register_admin_menu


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


async def noop() -> None:
    return None


def test_registers_admin_handlers_for_every_feature_without_duplicate_routes() -> None:
    application = FakeApplication()
    register_admin_menu(application, {}, noop, noop)

    assert len(set(application.callback_routes)) == len(application.callback_routes)
    for route in [
        "admin:home",
        "admin:users",
        "admin:roles",
        "admin:permissions",
        "admin:bot",
        "admin:restart",
        "admin:restart:confirm",
        "admin:shutdown",
        "admin:shutdown:confirm",
        r"^admin:list:(verified|rejected|blocked):(\d+)$",
        r"^admin:userroles:(\d+):(\d+)$",
        r"^admin:roleperm:(\d+):(\d+)$",
        r"^admin:action:(verify|reject|unverify|block|unblock|delete_request):(\d+):(pending|verified|rejected|blocked):(\d+)$",
    ]:
        expected = route if route.startswith("^") else f"^{route}$"
        assert expected in application.callback_routes, f"Missing admin callback route: {route}"
    assert application.message_handlers == ["message:text"]
