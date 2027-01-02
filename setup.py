#!/usr/bin/env python3
"""Interactive installer for this project.

Prompts for the required environment values, writes `.env`, installs the
project dependencies into a local `.venv`, and on Linux optionally installs
and starts a systemd service so the bot runs automatically at boot.
"""

from __future__ import annotations

import getpass
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SERVICE_NAME = ROOT.name
LOG_LEVELS = ("trace", "debug", "info", "warn", "error", "fatal")
TOKEN_PATTERN = re.compile(r"^\d+:[A-Za-z0-9_-]{20,}$")
VALIDATOR = Callable[[str], str]
ASKER = Callable[[str, str, VALIDATOR], str]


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


def render_env(values: dict[str, str]) -> str:
    order = ("BOT_TOKEN", "TELEGRAM_SUPERADMIN_ID", "DATABASE_PATH", "LOG_LEVEL")
    lines = [f"{key}={values[key]}" for key in order if values.get(key)]
    return "\n".join(lines) + "\n"


def write_env_file(path: Path, values: dict[str, str]) -> None:
    path.write_text(render_env(values), encoding="utf-8")
    if os.name != "nt":
        path.chmod(0o600)


def validate_bot_token(value: str) -> str:
    token = value.strip()
    if not TOKEN_PATTERN.match(token):
        raise ValueError("Format BOT_TOKEN tidak valid (contoh: 123456789:AA...).")
    return token


def validate_superadmin_id(value: str) -> str:
    candidate = value.strip()
    if not candidate.isdigit() or int(candidate) <= 0:
        raise ValueError("TELEGRAM_SUPERADMIN_ID harus berupa angka positif.")
    return candidate


def validate_database_path(value: str) -> str:
    candidate = value.strip()
    if not candidate:
        raise ValueError("DATABASE_PATH tidak boleh kosong.")
    return candidate


def validate_log_level(value: str) -> str:
    candidate = value.strip().lower()
    if candidate not in LOG_LEVELS:
        raise ValueError(f"LOG_LEVEL harus salah satu dari: {', '.join(LOG_LEVELS)}.")
    return candidate


def collect_env_values(existing: dict[str, str], ask: ASKER) -> dict[str, str]:
    token = ask("BOT_TOKEN", existing.get("BOT_TOKEN", ""), validate_bot_token)
    superadmin = ask(
        "TELEGRAM_SUPERADMIN_ID",
        existing.get("TELEGRAM_SUPERADMIN_ID", ""),
        validate_superadmin_id,
    )
    database_path = ask(
        "DATABASE_PATH",
        existing.get("DATABASE_PATH", "./data/bot.sqlite"),
        validate_database_path,
    )
    log_level = ask(
        "LOG_LEVEL",
        existing.get("LOG_LEVEL", "info"),
        validate_log_level,
    )
    return {
        "BOT_TOKEN": token,
        "TELEGRAM_SUPERADMIN_ID": superadmin,
        "DATABASE_PATH": database_path,
        "LOG_LEVEL": log_level,
    }


def build_systemd_unit(project_root: Path, python_executable: Path, user: str) -> str:
    return (
        "[Unit]\n"
        "Description=Python Telegram Bot Boilerplate\n"
        "After=network-online.target\n"
        "Wants=network-online.target\n"
        "\n"
        "[Service]\n"
        "Type=simple\n"
        f"User={user}\n"
        f"WorkingDirectory={project_root}\n"
        f"ExecStart={python_executable} -m src.main\n"
        "Environment=PYTHONUNBUFFERED=1\n"
        "Restart=on-failure\n"
        "RestartSec=5\n"
        "KillSignal=SIGINT\n"
        "\n"
        "[Install]\n"
        "WantedBy=multi-user.target\n"
    )


def venv_python_path(root: Path) -> Path:
    if os.name == "nt":
        return root / ".venv" / "Scripts" / "python.exe"
    return root / ".venv" / "bin" / "python"


def ask_yes_no(prompt: str, default: bool = True) -> bool:
    suffix = " [Y/n] " if default else " [y/N] "
    answer = input(prompt + suffix).strip().lower()
    if not answer:
        return default
    return answer in ("y", "yes")


def ask_with_validation(prompt: str, default: str, validator: VALIDATOR) -> str:
    display_default = f" [{default}]" if default else ""
    while True:
        raw = input(f"{prompt}{display_default}: ").strip() or default
        try:
            return validator(raw)
        except ValueError as error:
            print(f"  {error}")


def run_command(command: list[str]) -> bool:
    print(f"$ {' '.join(command)}")
    try:
        return subprocess.run(command, check=False).returncode == 0
    except OSError as error:
        print(f"  Gagal menjalankan perintah: {error}")
        return False


def ensure_venv_and_reexec(root: Path) -> Path:
    venv_python = venv_python_path(root)
    if not venv_python.exists():
        print("Membuat virtual environment .venv ...")
        subprocess.run([sys.executable, "-m", "venv", str(root / ".venv")], check=True)
    current = Path(sys.executable).resolve()
    if current != venv_python.resolve() and os.environ.get("PY_TG_SETUP_REEXEC") != "1":
        os.environ["PY_TG_SETUP_REEXEC"] = "1"
        print("Menjalankan ulang installer dengan Python dari .venv ...")
        os.execv(str(venv_python), [str(venv_python), str(root / "setup.py"), *sys.argv[1:]])
    return venv_python


def ensure_pip(venv_python: Path) -> bool:
    if (
        subprocess.run(
            [str(venv_python), "-m", "pip", "--version"],
            capture_output=True,
            check=False,
        ).returncode
        == 0
    ):
        return True
    print("pip belum ada di .venv; mencoba bootstrap dengan ensurepip ...")
    if (
        subprocess.run(
            [str(venv_python), "-m", "ensurepip", "--upgrade"],
            check=False,
        ).returncode
        != 0
    ):
        return False
    return (
        subprocess.run(
            [str(venv_python), "-m", "pip", "--version"],
            capture_output=True,
            check=False,
        ).returncode
        == 0
    )


def install_systemd_service(unit_content: str, service_name: str = SERVICE_NAME) -> bool:
    systemctl = shutil.which("systemctl")
    if systemctl is None:
        print("systemctl tidak ditemukan; lewati instalasi service systemd.")
        return False
    is_root = getattr(os, "geteuid", lambda: 1)() == 0
    if is_root:
        prefix: list[str] = []
    else:
        sudo = shutil.which("sudo")
        if sudo is None:
            print("Butuh akses root/sudo untuk memasang service systemd.")
            return False
        prefix = [sudo]

    target = Path("/etc/systemd/system") / f"{service_name}.service"
    temporary = Path(tempfile.mkstemp(prefix=f"{service_name}-", suffix=".service")[1])
    temporary.write_text(unit_content, encoding="utf-8")
    try:
        steps = [
            [*prefix, "install", "-m", "0644", str(temporary), str(target)],
            [*prefix, "systemctl", "daemon-reload"],
            [*prefix, "systemctl", "enable", "--now", service_name],
        ]
        for command in steps:
            if not run_command(command):
                print("Langkah systemd gagal; jalankan perintah di atas secara manual jika perlu.")
                return False
    finally:
        temporary.unlink(missing_ok=True)
    return True


def main() -> int:
    print(f"=== {SERVICE_NAME} automatic setup ===")
    root = ROOT
    venv_python = ensure_venv_and_reexec(root)
    if not ensure_pip(venv_python):
        print(
            "Gagal menyiapkan pip di .venv. Di Debian/Ubuntu jalankan:\n"
            "  sudo apt install -y python3-venv python3-pip\n"
            "lalu hapus folder .venv dan jalankan ulang setup.py."
        )
        return 1
    env_path = root / ".env"
    existing = parse_env_file(env_path)
    if existing:
        print("Menemukan .env yang sudah ada; nilai lama akan menjadi default.")

    values = collect_env_values(existing, ask_with_validation)
    write_env_file(env_path, values)
    print(f".env berhasil ditulis: {env_path}")

    print("Memasang dependency proyek ...")
    if not run_command([str(venv_python), "-m", "pip", "install", "--upgrade", "pip"]):
        print("Peringatan: gagal memperbarui pip; mencoba melanjutkan.")
    if not run_command([str(venv_python), "-m", "pip", "install", "-e", "."]):
        print("Gagal memasang dependency. Periksa koneksi internet lalu coba lagi.")
        return 1

    if platform.system() == "Linux" and Path("/run/systemd/system").exists():
        if ask_yes_no("Pasang systemd service dan aktifkan autostart saat boot?", True):
            default_user = getpass.getuser()
            service_user = (
                input(f"User untuk service systemd [{default_user}]: ").strip() or default_user
            )
            unit = build_systemd_unit(root, venv_python, service_user)
            if install_systemd_service(unit):
                print(f"Service {SERVICE_NAME} aktif dan berjalan.")
                print(f"Lihat log: journalctl -u {SERVICE_NAME} -f")
            else:
                print("Service systemd tidak terpasang otomatis.")
    else:
        print(
            "Autostart systemd hanya tersedia di Linux dengan systemd aktif. "
            "Jalankan bot manual dengan:"
        )
        print(f"  {venv_python} -m src.main")

    print("Selesai. Jalankan bot dengan:")
    print(f"  {venv_python} -m src.main")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
