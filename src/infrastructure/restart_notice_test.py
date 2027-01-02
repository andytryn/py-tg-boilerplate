import os

import pytest

from src.infrastructure.restart_notice import (
    RESTART_CHAT_ENV,
    RESTART_MESSAGE_ENV,
    pop_restart_notice,
    set_restart_notice,
)


def test_sets_and_pops_restart_notice(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(RESTART_CHAT_ENV, raising=False)
    monkeypatch.delenv(RESTART_MESSAGE_ENV, raising=False)
    set_restart_notice(123, 456)
    assert os.environ[RESTART_CHAT_ENV] == "123"
    assert os.environ[RESTART_MESSAGE_ENV] == "456"
    assert pop_restart_notice() == (123, 456)
    assert RESTART_CHAT_ENV not in os.environ
    assert RESTART_MESSAGE_ENV not in os.environ
    assert pop_restart_notice() is None


def test_ignores_invalid_restart_notice(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(RESTART_CHAT_ENV, "invalid")
    monkeypatch.delenv(RESTART_MESSAGE_ENV, raising=False)
    assert pop_restart_notice() is None
