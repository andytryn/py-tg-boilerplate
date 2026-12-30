from typing import Any, cast

from src.presentation.telegram.callback_registration import CallbackPattern
from src.presentation.telegram.settings.index import register_settings_menu


class FakeRegistry:
    def __init__(self) -> None:
        self.registrations: list[tuple[Any, tuple[Any, ...]]] = []

    def register(self, handler: Any, *filters: Any) -> None:
        self.registrations.append((handler, filters))


class FakeRouter:
    def __init__(self) -> None:
        self.callback_query = FakeRegistry()
        self.message = FakeRegistry()


def test_registers_settings_callbacks_and_input_handlers_exactly_once() -> None:
    router = FakeRouter()
    register_settings_menu(cast(Any, router), cast(Any, {}))

    callback_routes = [
        filters[0].pattern.pattern
        for _, filters in router.callback_query.registrations
        if isinstance(filters[0], CallbackPattern)
    ]
    assert len(set(callback_routes)) == len(callback_routes)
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
        assert expected in callback_routes, f"Missing settings callback route: {route}"
    assert len(router.message.registrations) == 1
