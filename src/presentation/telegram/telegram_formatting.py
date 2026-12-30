HTML_ENTITIES = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
}


def escape_html(value: str) -> str:
    return "".join(HTML_ENTITIES.get(character, character) for character in value)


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
        padding = " " * (label_width - _display_width(label) + 2)
        clean_value = " ".join(
            value.replace("\r", " ").replace("\n", " ").replace("\t", " ").split()
        )
        lines.append(f"{label}{padding}{clean_value}")
    return "\n".join(lines)
