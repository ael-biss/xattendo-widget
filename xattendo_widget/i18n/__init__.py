"""English, French, and Arabic localization strings and date formatting helpers."""

from typing import Dict

from xattendo_widget.i18n.ar import AR_STRINGS
from xattendo_widget.i18n.en import EN_STRINGS
from xattendo_widget.i18n.fr import FR_STRINGS
from xattendo_widget.i18n.runtime import (
    AR_MONTHS,
    AR_WEEKDAYS,
    EN_MONTHS,
    EN_WEEKDAYS,
    FR_MONTHS,
    FR_WEEKDAYS,
    SUPPORTED_LANGUAGES,
    format_compact_date,
    format_date,
    format_short_date,
    is_rtl,
    normalize_lang,
    translate,
)

STRINGS: Dict[str, Dict[str, str]] = {
    "en": EN_STRINGS,
    "fr": FR_STRINGS,
    "ar": AR_STRINGS,
}


def tr(lang: str, key: str, **kwargs) -> str:
    return translate(STRINGS, lang, key, **kwargs)


__all__ = [
    "SUPPORTED_LANGUAGES",
    "EN_WEEKDAYS",
    "EN_MONTHS",
    "FR_WEEKDAYS",
    "FR_MONTHS",
    "AR_WEEKDAYS",
    "AR_MONTHS",
    "STRINGS",
    "normalize_lang",
    "is_rtl",
    "tr",
    "format_compact_date",
    "format_date",
    "format_short_date",
]
