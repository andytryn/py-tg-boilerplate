import contextlib
import os
import signal
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
GIT_TIMEOUT_SECONDS = 30


class UpdateError(RuntimeError):
    pass


@dataclass(frozen=True)
class UpdateStatus:
    available: bool
    branch: str
    current_commit: str
    latest_commit: str
    behind: int
    commits: list[str]


def _git_env() -> dict[str, str]:
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GCM_INTERACTIVE"] = "never"
    return env


def _kill_git_process(process: subprocess.Popen[str]) -> None:
    if os.name == "nt":
        process.kill()
        return
    with contextlib.suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGKILL)


def _run_git(*args: str, timeout: int = GIT_TIMEOUT_SECONDS) -> str:
    options: dict[str, Any] = {
        "cwd": PROJECT_ROOT,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "env": _git_env(),
    }
    if os.name == "nt":
        options["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        options["start_new_session"] = True
    try:
        process = subprocess.Popen(["git", *args], **options)
    except OSError as error:
        raise UpdateError(f"git {args[0]} gagal: {error}") from error
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as error:
        _kill_git_process(process)
        try:
            process.communicate(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
        raise UpdateError(f"git {args[0]} melewati batas waktu {timeout} detik.") from error
    if process.returncode != 0:
        detail = (stderr or stdout).strip()
        raise UpdateError(detail[:300] or f"git {' '.join(args)} gagal.")
    return stdout.strip()


def _current_branch() -> str:
    branch = _run_git("rev-parse", "--abbrev-ref", "HEAD")
    if branch == "HEAD":
        raise UpdateError("Repository berada di detached HEAD.")
    return branch


def check_for_updates() -> UpdateStatus:
    branch = _current_branch()
    _run_git("fetch", "--prune", "origin")
    current = _run_git("rev-parse", "HEAD")
    latest = _run_git("rev-parse", f"origin/{branch}")
    behind = int(_run_git("rev-list", "--count", f"HEAD..origin/{branch}"))
    commits: list[str] = []
    if behind:
        log = _run_git("log", "--format=%h %s", "-n", "5", f"HEAD..origin/{branch}")
        commits = [line for line in log.splitlines() if line]
    return UpdateStatus(
        available=behind > 0,
        branch=branch,
        current_commit=current,
        latest_commit=latest,
        behind=behind,
        commits=commits,
    )


def apply_update() -> UpdateStatus:
    if _run_git("status", "--porcelain"):
        raise UpdateError("Ada perubahan lokal yang belum di-commit; update dibatalkan.")
    branch = _current_branch()
    _run_git("pull", "--ff-only", "origin", branch)
    return check_for_updates()
