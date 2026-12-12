"""Reading the booking a customer writes in one WhatsApp message (ADR-0020 amendment, 2026-12-12).

The customer copies the booking message, writes an answer after each label and sends it once. Each line is read on its
own: a known label (Arabic or English) names the answer; anything else is kept in the notes, so nothing written is
lost. Dates and times are read into real values where possible and otherwise kept as written for the team."""

import re
from datetime import date, timedelta

TIME_VALUE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")  # "HH:MM"

MONTHS = {"ar": ("يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر",
                 "ديسمبر"),
          "en": ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                 "November", "December")}
WEEKDAYS = {"ar": ("الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"),
            "en": ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")}




# --- typed dates and times in the chat --------------------------------------------------------------------------------

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫", "01234567890123456789:")
_MARKS = re.compile("[ً-ْـ]")  # Arabic short vowels and the tatweel
_ALEF = str.maketrans("أإآ", "ااا")


def _plain(text: str) -> str:
    """Western digits, no short vowels, one kind of alef, lower case, single spaces."""
    text = _MARKS.sub("", (text or "").translate(_DIGITS)).translate(_ALEF).lower()
    return " ".join(text.split())


_RELATIVE_DAYS = {"اليوم": 0, "today": 0, "بكرة": 1, "بكره": 1, "غدا": 1, "الغد": 1, "tomorrow": 1,
                  "بعد بكرة": 2, "بعد بكره": 2, "بعد غد": 2, "day after tomorrow": 2}
_MONTH_NAMES = {_plain(name): i + 1 for names in MONTHS.values() for i, name in enumerate(names)}
_MONTH_NAMES |= {name[:3].lower(): i + 1 for i, name in enumerate(MONTHS["en"])}


def parse_date(text: str, today: date) -> date | None:
    """A date the customer typed: "اليوم", "بكرة", "25/12" (day first), "25-12-2026", "2026-12-25", "20 ديسمبر",
    "Dec 20". Without a year, the next such day. Only today up to a year ahead counts (Gregorian, as the form)."""
    t = _plain(text)
    if t in _RELATIVE_DAYS:
        return today + timedelta(days=_RELATIVE_DAYS[t])
    year = None
    if m := re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", t):
        year, month, day = (int(x) for x in m.groups())
    elif m := re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})(?:[-/.](\d{4}|\d{2}))?", t):
        day, month = int(m[1]), int(m[2])
        year = int(m[3]) + (2000 if len(m[3]) == 2 else 0) if m[3] else None
    elif (m := re.fullmatch(r"(\d{1,2}) ([^\d\s,]+)(?:,? (\d{4}))?", t)) and m[2] in _MONTH_NAMES:
        day, month, year = int(m[1]), _MONTH_NAMES[m[2]], int(m[3]) if m[3] else None
    elif (m := re.fullmatch(r"([^\d\s,]+) (\d{1,2})(?:,? (\d{4}))?", t)) and m[1] in _MONTH_NAMES:
        month, day, year = _MONTH_NAMES[m[1]], int(m[2]), int(m[3]) if m[3] else None
    else:
        return None
    try:
        found = date(year or today.year, month, day)
        if year is None and found < today:
            found = date(today.year + 1, month, day)
    except ValueError:
        return None
    return found if today <= found <= today + timedelta(days=366) else None


_AM = {"ص", "صباحا", "صباح", "الصبح", "الصباح", "صبحا", "فجرا", "الفجر", "am", "a.m.", "a.m"}
_PM = {"م", "مساء", "مساءا", "المساء", "ليلا", "بالليل", "الليل", "عصرا", "العصر", "ظهرا", "الظهر", "مغربا", "المغرب",
       "عشاء", "العشاء", "بعد الظهر", "pm", "p.m.", "p.m"}
_HALF = {"ونص": 30, "ونصف": 30, "و نص": 30, "و نصف": 30, "وربع": 15, "و ربع": 15}
_TIME = re.compile(r"(\d{1,2})(?::(\d{2}))?\s*(ونص|ونصف|و نص|و نصف|وربع|و ربع)?\s*([^\d:]*)")


def parse_time(text: str) -> tuple[str | None, bool]:
    """A time the customer typed: ("HH:MM", unclear). "8:30 م", "٨ مساءً", "8 ونص م", "8pm", "20:30" and "08:00" are
    clear; "8:30" alone is unclear (morning or evening). (None, False) when it cannot be read."""
    t = _plain(text)
    if t in ("منتصف الليل", "midnight"):
        return "00:00", False
    if t in ("الظهر", "noon"):
        return "12:00", False
    m = _TIME.fullmatch(t)
    if not m:
        return None, False
    hour, minute, marker = int(m[1]), int(m[2] or 0), m[4].strip()
    if m[3]:
        if m[2]:
            return None, False
        minute = _HALF[m[3]]
    if minute > 59 or (marker and marker not in _AM | _PM):
        return None, False
    if marker:
        if not 1 <= hour <= 12:
            return None, False
        hour = hour % 12 + (12 if marker in _PM else 0)
        return f"{hour:02d}:{minute:02d}", False
    if hour > 23:
        return None, False
    clear = hour == 0 or hour >= 13 or m[1].startswith("0")
    return f"{hour:02d}:{minute:02d}", not clear



def after(start: str, value: str) -> str:
    """An end written without am or pm: whichever of the two is next after the start."""
    if not TIME_VALUE.match(start or ""):
        return value
    hour, minute = (int(x) for x in value.split(":"))
    begin = int(start[:2]) * 60 + int(start[3:])
    options = [(h % 24) * 60 + minute for h in (hour % 12, hour % 12 + 12)]
    best = min(options, key=lambda v: (v - begin) % 1440 or 1440)
    return f"{best // 60:02d}:{best % 60:02d}"


# --- the one-message booking ------------------------------------------------------------------------------------------

# Labels by answer, compared without short vowels, alef forms or case; the longest match wins.
LABELS = {
    "name": ("الاسم", "اسم", "اسمك", "name", "your name"),
    "type": ("نوع المناسبة", "المناسبة", "نوع", "event type", "type of event", "event", "type"),
    "place": ("المكان", "مكان", "القاعة", "مكان المناسبة", "place", "venue"),
    "location": ("الموقع", "موقع", "رابط الموقع", "location", "map", "maps"),
    "date": ("التاريخ", "تاريخ", "تاريخ المناسبة", "date", "day"),
    "time": ("الوقت", "وقت", "الوقت من الى", "التوقيت", "time", "time from to", "hours"),
    "cars": ("عدد السيارات", "السيارات", "عدد السيارات تقريبا", "عدد", "cars", "number of cars", "approx cars",
             "approximate number of cars"),
    "notes": ("ملاحظات", "ملاحظة", "notes", "note", "anything else"),
}
_LABEL = {_plain(label): key for key, labels in LABELS.items() for label in labels}
_TYPE_WORDS = (("wedding", ("زواج", "زواجات", "عرس", "زفاف", "ملكه", "ملكة", "wedding")),
               ("conference", ("مؤتمر", "ملتقى", "منتدى", "معرض", "ندوة", "ندوه", "conference", "forum", "exhibition",
                               "summit")),
               ("hospitality", ("فندق", "مطعم", "hotel", "restaurant")),
               ("party", ("حفل", "حفله", "حفلة", "تخرج", "عيد", "party", "birthday", "graduation")))
_RANGE = re.compile(r"\s*(?:-|–|—|الى|حتى|لين|لغاية|to|until|till)\s*")


def _label(raw: str) -> str | None:
    words = _plain(re.sub(r"\(.*?\)", " ", raw)).replace("تقريبا", "").replace("approx.", "").strip(" -–*•")
    return _LABEL.get(" ".join(words.split()))


def _event_type(text: str) -> str:
    words = _plain(text)
    for key, needles in _TYPE_WORDS:
        if any(n in words for n in needles):
            return key
    return "other"


def _cars(text: str) -> str:
    numbers = [int(n) for n in re.findall(r"\d+", _plain(text))]
    if not numbers:
        return "unknown"
    n = max(numbers)
    return "lt50" if n < 50 else "50_150" if n <= 150 else "150_300" if n <= 300 else "300"


def _times(text: str, event_type: str) -> tuple[str, str]:
    """"من 8 م إلى 1 ص" → ("20:00", "01:00"). A start without am or pm is evening, except for a conference; an end
    without am or pm is the next one after the start. What cannot be read is kept as written."""
    t = re.sub(r"^(من|from)\s+", "", _plain(text))
    parts = [p for p in _RANGE.split(t, maxsplit=1) if p]
    start, unclear = parse_time(parts[0]) if parts else (None, False)
    if start and unclear and event_type != "conference" and int(start[:2]) < 12:
        start = f"{int(start[:2]) + 12:02d}{start[2:]}"
    end = ""
    if len(parts) > 1:
        value, end_unclear = parse_time(parts[1])
        if value and end_unclear and start:
            value = after(start, value)
        end = value or parts[1]
    if start is None:
        return text.strip()[:60], ""
    return start, end[:60]


def read_details(text: str, today: date) -> dict:
    """The answers for ops.services.frontdesk.record_booking, and `labelled`: how many labels were answered."""
    found: dict[str, str] = {}
    extra: list[str] = []
    waiting = None  # a label left empty: the answer may be on the next line
    for line in (text or "").splitlines():
        if not line.strip():
            continue
        label, sep, value = line.replace("：", ":").partition(":")
        key = _label(label) if sep else _label(line)
        if key is not None and not (value.strip() if sep else ""):
            waiting = key if key not in found else None
            continue
        if key is None:
            if waiting:
                found[waiting], waiting = " ".join(line.split()), None
            else:
                extra.append(line.strip())
            continue
        found[key], waiting = " ".join(value.split()), None
    event_type = _event_type(found.get("type", ""))
    day = parse_date(found.get("date", ""), today)
    start, end = _times(found.get("time", ""), event_type) if found.get("time") else ("", "")
    notes = " / ".join(x for x in (found.get("notes", ""), *extra) if x)
    return {"name": found.get("name", "")[:120] or "—", "type": event_type, "place": found.get("place", "")[:160],
            "loc_text": found.get("location", "")[:160], "date": day.isoformat() if day else found.get("date", "")[:60],
            "start": start, "end": end, "cars": _cars(found["cars"]) if found.get("cars") else "unknown",
            "notes": notes[:500], "labelled": len(found)}
