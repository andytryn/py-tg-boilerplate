import json
import re
from pathlib import Path
from typing import Any

from src.domain.user import Language

LOCALES_DIR = Path(__file__).parent / "locales"


def _load_locale(language: Language) -> dict[str, str]:
    return json.loads((LOCALES_DIR / f"{language}.json").read_text(encoding="utf-8"))


LOCALES: dict[Language, dict[str, str]] = {
    "id": _load_locale("id"),
    "en": _load_locale("en"),
}

TranslationKey = str
PLACEHOLDER_PATTERN = re.compile(r"\{(\w+)\}")


def t(
    language: Language,
    key: TranslationKey,
    variables: dict[str, Any] | None = None,
) -> str:
    template = LOCALES[language][key]
    values = variables or {}

    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name in values:
            return str(values[name])
        return match.group(0)

    return PLACEHOLDER_PATTERN.sub(replace, template)
