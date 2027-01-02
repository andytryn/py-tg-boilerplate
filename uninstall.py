#!/usr/bin/env python3
"""Interactive uninstaller for this bot project."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LEGACY_SERVICE_NAME = "py-tg-boilerplate"
DEFAULT_DATABASE_PATH = "./data/bot.sqlite"


def parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def database_files(root: Path) -> list[Path]:
    values = parse_env_file(root / ".env")
    raw_path = values.get("DATABASE_PATH", DEFAULT_DATABASE_PATH).strip() or DEFAULT_DATABASE_PATH
    database_path = Path(raw_path)
    if not database_path.is_absolute():
        database_path = (root / database_path).resolve()
    return [
        database_path,
        Path(f"{database_path}-wal"),
        Path(f"{database_path}-shm"),
    ]


def service_names(root: Path) -> list[str]:
    return list(dict.fromkeys([root.name, LEGACY_SERVICE_NAME]))


def existing_systemd_services(
    root: Path,
    unit_dir: Path = Path("/etc/systemd/system"),
) -> list[str]:
    return [name for name in service_names(root) if (unit_dir / f"{name}.service").exists()]


def systemd_available() -> bool:
    return platform.system() == "Linux" and Path("/run/systemd/system").exists()


def sudo_prefix() -> list[str]:
    if platform.system() == "Windows" or getattr(os, "geteuid", lambda: 1)() == 0:
        return []
    sudo = shutil.which("sudo")
    if sudo is None:
        print("sudo tidak ditemukan; service systemd mungkin tidak dapat dihapus.")
        return []
    return [sudo]


def remove_systemd_services(
    root: Path,
    unit_dir: Path = Path("/etc/systemd/system"),
) -> list[str]:
    if not systemd_available():
        print("systemd tidak tersedia; melewati penghapusan service.")
        return []
    if shutil.which("systemctl") is None:
        print("systemctl tidak ditemukan; melewati penghapusan service.")
        return []

    names = existing_systemd_services(root, unit_dir)
    if not names:
        print("Tidak ada service systemd yang ditemukan untuk project ini.")
        return []

    prefix = sudo_prefix()
    removed: list[str] = []
    for name in names:
        subprocess.run(
            [*prefix, "systemctl", "disable", "--now", name],
            check=False,
            capture_output=True,
            text=True,
        )
        unit_path = unit_dir / f"{name}.service"
        subprocess.run(
            [*prefix, "rm", "-f", str(unit_path)],
            check=False,
            capture_output=True,
            text=True,
        )
        subprocess.run(
            [*prefix, "systemctl", "reset-failed", name],
            check=False,
            capture_output=True,
            text=True,
        )
        removed.append(name)
    subprocess.run(
        [*prefix, "systemctl", "daemon-reload"],
        check=False,
        capture_output=True,
        text=True,
    )
    return removed


def remove_database_files(root: Path) -> list[Path]:
    removed: list[Path] = []
    for path in database_files(root):
        if path.exists():
            path.unlink()
            removed.append(path)
    return removed


def remove_repository(root: Path) -> None:
    os.chdir(root.parent)
    shutil.rmtree(root)


def confirm_uninstall() -> bool:
    print("PERINGATAN: tindakan ini tidak dapat dibatalkan.")
    print("Yang akan dihapus:")
    print(f"- Service systemd: {', '.join(service_names(ROOT))}")
    print("- Database dari DATABASE_PATH beserta file -wal dan -shm")
    print(f"- Seluruh folder project: {ROOT}")
    answer = input("Ketik HAPUS untuk melanjutkan: ").strip()
    return answer == "HAPUS"


def main() -> int:
    if "--yes" not in sys.argv[1:] and not confirm_uninstall():
        print("Uninstall dibatalkan.")
        return 1

    removed_services = remove_systemd_services(ROOT)
    if removed_services:
        print("Service dihapus:", ", ".join(removed_services))

    removed_database = remove_database_files(ROOT)
    for path in removed_database:
        print("Database dihapus:", path)

    try:
        remove_repository(ROOT)
    except OSError as error:
        print(f"Gagal menghapus folder project: {error}")
        print(f"Hapus manual setelah script selesai: {ROOT}")
        return 1

    print("Uninstall selesai.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
