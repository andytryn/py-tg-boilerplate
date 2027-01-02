from typing import Any, cast

from src.presentation.telegram.admin.index import register_admin_menu
from src.presentation.telegram.callback_registration import CallbackPattern


class FakeRegistry:
    def __init__(self) -> None:
        self.registrations: list[tuple[Any, tuple[Any, ...]]] = []

    def register(self, handler: Any, *filters: Any) -> None:
        self.registrations.append((handler, filters))


class FakeRouter:
    def __init__(self) -> None:
        self.callback_query = FakeRegistry()
        self.message = FakeRegistry()


async def noop() -> None:
    return None


def test_registers_admin_handlers_for_every_feature_without_duplicate_routes() -> None:
    router = FakeRouter()
    register_admin_menu(cast(Any, router), cast(Any, {}), noop, noop)

    callback_routes = [
        filters[0].pattern.pattern
        for _, filters in router.callback_query.registrations
        if isinstance(filters[0], CallbackPattern)
    ]
    assert len(set(callback_routes)) == len(callback_routes)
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
        "admin:database",
        "admin:database:export",
        "admin:database:reset",
        "admin:database:reset:confirm",
        "admin:database:import",
        "admin:database:import:confirm",
        "admin:database:import:cancel",
        "admin:terminal",
        "admin:uninstall",
        "admin:uninstall:confirm",
        "admin:update",
        "admin:update:confirm",
        r"^admin:list:(verified|rejected|blocked):(\d+)$",
        r"^admin:userroles:(\d+):(\d+)$",
        r"^admin:roleperm:(\d+):(\d+)$",
        r"^admin:action:(verify|reject|unverify|block|unblock|delete_request):(\d+):(pending|verified|rejected|blocked):(\d+)$",
    ]:
        expected = route if route.startswith("^") else f"^{route}$"
        assert expected in callback_routes, f"Missing admin callback route: {route}"
    assert len(router.message.registrations) == 2
