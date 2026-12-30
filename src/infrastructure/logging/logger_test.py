import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def run_logger(code: str, log_level: str) -> subprocess.CompletedProcess[str]:
    environment = {**os.environ, "LOG_LEVEL": log_level, "PYTHONPATH": str(ROOT)}
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )


def test_matches_level_badge_timestamp_and_process_id_format() -> None:
    result = run_logger(
        "from src.infrastructure.logging.logger import logger; logger.info('logger smoke')",
        "info",
    )
    assert result.returncode == 0, result.stderr
    assert re.match(
        r"^INFO {2}\[\d{2}:\d{2}:\d{2}\.\d{3}\] \(\d+\): logger smoke\r?\n$",
        result.stdout,
    )


def test_supports_trace_and_fatal_levels_with_threshold_filtering() -> None:
    result = run_logger(
        "from src.infrastructure.logging.logger import logger; "
        "logger.trace('hidden'); logger.fatal('fatal visible')",
        "fatal",
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    assert re.match(
        r"^FATAL \[\d{2}:\d{2}:\d{2}\.\d{3}\] \(\d+\): fatal visible\r?\n$",
        result.stderr,
    )
