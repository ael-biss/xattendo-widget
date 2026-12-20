"""Runtime localization helpers, date formatting, and calendar tables."""

import datetime
from typing import Dict, Union

SUPPORTED_LANGUAGES = ("en", "fr", "ar")

EN_WEEKDAYS = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)
EN_MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)

FR_WEEKDAYS = ("Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche")
FR_MONTHS = (
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
)

AR_WEEKDAYS = (
    "الإثنين",
    "الثلاثاء",
    "الأربعاء",
    "الخميس",
    "الجمعة",
    "السبت",
    "الأحد",
)
AR_MONTHS = (
    "يناير",
    "فبراير",
    "مارس",
    "أبريل",
    "مايو",
    "يونيو",
    "يوليو",
    "أغسطس",
    "سبتمبر",
    "أكتوبر",
    "نوفمبر",
    "ديسمبر",
)


def normalize_lang(lang: str) -> str:
    code = (lang or "").strip().lower()
    return code if code in SUPPORTED_LANGUAGES else "en"


def is_rtl(lang: str) -> bool:
    return normalize_lang(lang) == "ar"


def translate(strings: Dict[str, Dict[str, str]], lang: str, key: str, **kwargs) -> str:
    norm = normalize_lang(lang)
    table = strings.get(norm, strings["en"])
    template = table.get(key) or strings["en"].get(key) or key
    return template.format(**kwargs) if kwargs else template


def format_date(dt: Union[datetime.datetime, datetime.date], lang: str) -> str:
    norm = normalize_lang(lang)
    wd = dt.weekday()
    mo = dt.month - 1
    if norm == "ar":
        return f"{AR_WEEKDAYS[wd]}، {dt.day} {AR_MONTHS[mo]} {dt.year}"
    if norm == "fr":
        return f"{FR_WEEKDAYS[wd]} {dt.day} {FR_MONTHS[mo]} {dt.year}"
    return f"{EN_WEEKDAYS[wd]}, {EN_MONTHS[mo]} {dt.day}, {dt.year}"


def format_short_date(dt: Union[datetime.datetime, datetime.date], lang: str) -> str:
    norm = normalize_lang(lang)
    wd = dt.weekday()
    mo = dt.month - 1
    if norm == "ar":
        return f"{AR_WEEKDAYS[wd]}، {dt.day} {AR_MONTHS[mo]}"
    if norm == "fr":
        return f"{FR_WEEKDAYS[wd]} {dt.day} {FR_MONTHS[mo]}"
    return f"{EN_WEEKDAYS[wd]}, {EN_MONTHS[mo][:3]} {dt.day}"


def format_compact_date(dt: Union[datetime.datetime, datetime.date], lang: str) -> str:
    norm = normalize_lang(lang)
    wd = dt.weekday()
    mo = dt.month - 1
    if norm == "ar":
        ar_short = ("إثن", "ثلا", "أرب", "خمي", "جمع", "سبت", "أحد")
        return f"{ar_short[wd]} {dt.day} {AR_MONTHS[mo]}"
    if norm == "fr":
        return f"{FR_WEEKDAYS[wd][:3]} {dt.day} {FR_MONTHS[mo][:3]}."
    return f"{EN_WEEKDAYS[wd][:3]}, {EN_MONTHS[mo][:3]} {dt.day}"
