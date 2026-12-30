from datetime import datetime
from zoneinfo import ZoneInfo

from src.presentation.telegram.telegram_formatting import escape_html

INDONESIAN_MONTHS = (
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
)


def is_assignable_role_name(role_name: str) -> bool:
    return role_name not in ("super_admin", "users")


def parse_catalog_input(text: str) -> dict[str, str] | None:
    lines = text.strip().splitlines()
    if not lines:
        return None
    name = lines[0]
    description = "\n".join(line.strip() for line in lines[1:]).strip()
    if not name.strip() or not description:
        return None
    return {"name": name.strip(), "description": description}


def _display_width(value: str) -> int:
    width = 0
    for character in value:
        code_point = ord(character)
        if code_point in (0xFE0E, 0xFE0F, 0x200D):
            continue
        width += 2 if code_point > 0x2E7F else 1
    return width


def format_aligned_account_rows(rows: list[tuple[str, str]]) -> str:
    label_width = max(_display_width(label) for label, _ in rows)
    lines: list[str] = []
    for label, value in rows:
        padding = " " * (label_width - _display_width(label) + 4)
        clean_value = " ".join(
            value.replace("\r", " ").replace("\n", " ").replace("\t", " ").split()
        )
        lines.append(f"{label}{padding}{clean_value}")
    return "\n".join(lines)


def format_account_detail_text(title: str, details: str) -> str:
    return f"{title}\n\n<pre>{escape_html(details)}</pre>"


def format_permission_entries(entries: list[dict[str, str]]) -> list[str]:
    return [
        "\n".join(
            escape_html(part)
            for part in (
                f"🔑 {entry['permission']}",
                f"   {entry['description']}",
                f"   👥 {entry['roles']}",
            )
        )
        for entry in entries
    ]


def format_account_date(timestamp: str, time_zone: str) -> str:
    date = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    local = date.astimezone(ZoneInfo(time_zone))
    local_date = f"{local.day} {INDONESIAN_MONTHS[local.month - 1]} {local.year}"
    local_time = f"{local.hour:02d}:{local.minute:02d}:{local.second:02d}"
    zone = local.tzname() or time_zone
    return f"{local_date} - {local_time} {zone}"


def permission_translation_key(permission: str) -> str:
    mapping = {
        "verification:read": "permissionRead",
        "verification:verify": "permissionVerify",
        "verification:reject": "permissionReject",
        "users:block": "permissionBlock",
    }
    return mapping.get(permission, "permissionRoles")
