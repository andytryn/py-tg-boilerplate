from pathlib import Path

import pytest
import setup


def test_validates_required_environment_values() -> None:
    assert setup.validate_bot_token(" 123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi ") == (
        "123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi"
    )
    with pytest.raises(ValueError, match="BOT_TOKEN"):
        setup.validate_bot_token("not-a-token")
    assert setup.validate_superadmin_id(" 987654321 ") == "987654321"
    with pytest.raises(ValueError, match="TELEGRAM_SUPERADMIN_ID"):
        setup.validate_superadmin_id("0")
    assert setup.validate_log_level("INFO") == "info"
    with pytest.raises(ValueError, match="LOG_LEVEL"):
        setup.validate_log_level("verbose")
    assert setup.validate_database_path("./data/bot.sqlite") == "./data/bot.sqlite"
    with pytest.raises(ValueError, match="DATABASE_PATH"):
        setup.validate_database_path("  ")


def test_collects_env_values_with_validation_and_defaults() -> None:
    answers = iter([" 123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi ", "987654321", "", ""])
    prompts: list[str] = []

    def ask(prompt: str, default: str, validator: object) -> str:
        prompts.append(prompt)
        value = next(answers) or default
        return validator(value)  # type: ignore[operator]

    values = setup.collect_env_values({}, ask)
    assert values == {
        "BOT_TOKEN": "123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi",
        "TELEGRAM_SUPERADMIN_ID": "987654321",
        "DATABASE_PATH": "./data/bot.sqlite",
        "LOG_LEVEL": "info",
    }
    assert prompts == ["BOT_TOKEN", "TELEGRAM_SUPERADMIN_ID", "DATABASE_PATH", "LOG_LEVEL"]


def test_writes_and_reparses_env_file(tmp_path: Path) -> None:
    env_path = tmp_path / ".env"
    values = {
        "BOT_TOKEN": "123:token",
        "TELEGRAM_SUPERADMIN_ID": "42",
        "DATABASE_PATH": "./data/bot.sqlite",
        "LOG_LEVEL": "debug",
    }
    setup.write_env_file(env_path, values)

    assert setup.parse_env_file(env_path) == values
    assert env_path.read_text(encoding="utf-8") == (
        "BOT_TOKEN=123:token\n"
        "TELEGRAM_SUPERADMIN_ID=42\n"
        "DATABASE_PATH=./data/bot.sqlite\n"
        "LOG_LEVEL=debug\n"
    )


def test_builds_systemd_unit_for_autostart(tmp_path: Path) -> None:
    python_executable = tmp_path / ".venv" / "bin" / "python"
    unit = setup.build_systemd_unit(tmp_path, python_executable, "botuser")

    assert "[Unit]" in unit
    assert "After=network-online.target" in unit
    assert "User=botuser" in unit
    assert f"WorkingDirectory={tmp_path}" in unit
    assert f"ExecStart={python_executable} -m src.main" in unit
    assert "Restart=on-failure" in unit
    assert "KillSignal=SIGINT" in unit
    assert "WantedBy=multi-user.target" in unit
