import os
from pathlib import Path

import uninstall

from src.presentation.telegram.admin.uninstall_handlers import build_uninstall_shell_command


def test_database_files_follows_env_database_path(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("DATABASE_PATH=./custom/bot.sqlite\n", encoding="utf-8")
    database_path = tmp_path / "custom" / "bot.sqlite"
    assert uninstall.database_files(tmp_path) == [
        database_path,
        Path(f"{database_path}-wal"),
        Path(f"{database_path}-shm"),
    ]


def test_removes_database_wal_and_shm_files(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("DATABASE_PATH=./data/bot.sqlite\n", encoding="utf-8")
    (tmp_path / "data").mkdir()
    database_path = tmp_path / "data" / "bot.sqlite"
    database_path.write_text("db", encoding="utf-8")
    wal_path = Path(f"{database_path}-wal")
    shm_path = Path(f"{database_path}-shm")
    wal_path.write_text("wal", encoding="utf-8")
    shm_path.write_text("shm", encoding="utf-8")

    removed = uninstall.remove_database_files(tmp_path)

    assert set(removed) == {database_path, wal_path, shm_path}
    assert not database_path.exists()
    assert not wal_path.exists()
    assert not shm_path.exists()


def test_removes_repository_directory(tmp_path: Path) -> None:
    previous_cwd = Path.cwd()
    repository = tmp_path / "py-tg-crypto"
    repository.mkdir()
    (repository / "file.txt").write_text("data", encoding="utf-8")
    try:
        uninstall.remove_repository(repository)
        assert not repository.exists()
    finally:
        os.chdir(previous_cwd)


def test_builds_background_uninstall_command() -> None:
    command = build_uninstall_shell_command()
    assert command.startswith("sleep 2; exec ")
    assert "uninstall.py" in command
    assert "--yes" in command


def test_detects_project_and_legacy_systemd_services(tmp_path: Path) -> None:
    root = tmp_path / "py-tg-crypto"
    unit_dir = tmp_path / "systemd"
    unit_dir.mkdir()
    (unit_dir / "py-tg-crypto.service").write_text("", encoding="utf-8")
    (unit_dir / "py-tg-boilerplate.service").write_text("", encoding="utf-8")

    assert uninstall.service_names(root) == ["py-tg-crypto", "py-tg-boilerplate"]
    assert uninstall.existing_systemd_services(root, unit_dir) == [
        "py-tg-crypto",
        "py-tg-boilerplate",
    ]
