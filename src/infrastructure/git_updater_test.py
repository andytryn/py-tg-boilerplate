import subprocess
from typing import Any

import pytest

from src.infrastructure import git_updater
from src.infrastructure.git_updater import UpdateError


class TimeoutProcess:
    pid = 123
    returncode = None

    def __init__(self) -> None:
        self.killed = False

    def communicate(self, timeout: float | None = None) -> tuple[str, str]:
        raise subprocess.TimeoutExpired(["git", "fetch"], timeout or 1)

    def kill(self) -> None:
        self.killed = True


def test_times_out_and_kills_git_process(monkeypatch: pytest.MonkeyPatch) -> None:
    process = TimeoutProcess()
    killed: list[Any] = []

    def fake_popen(*args: Any, **kwargs: Any) -> TimeoutProcess:
        return process

    monkeypatch.setattr(subprocess, "Popen", fake_popen)
    monkeypatch.setattr(git_updater, "_kill_git_process", killed.append)

    with pytest.raises(UpdateError, match="melewati batas waktu 1 detik"):
        git_updater._run_git("fetch", "origin", timeout=1)

    assert killed == [process]
    assert process.killed is True


def test_disables_interactive_git_prompts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GIT_TERMINAL_PROMPT", raising=False)
    env = git_updater._git_env()
    assert env["GIT_TERMINAL_PROMPT"] == "0"
    assert env["GCM_INTERACTIVE"] == "never"
