"""Vehicle plate entry (ADR-0013, ADR-0026).

Saudi plates: three letters from the 17-letter set and one to four digits, shown in both rows of the real plate
whichever script the valet typed: Arabic (Eastern Arabic digits) and English. The letter mapping is from Wikipedia
"Vehicle registration plates of Saudi Arabia"; the English row is written left to right while the Arabic is read right
to left, so the English letters are the Arabic ones in reverse reading order (ا ب ح ↔ J B A; confirmed by the owner,
2026-12-13). Letters not on Saudi plates (خ ف ز …) are refused. Other plates (international, diplomatic, temporary)
are kept as typed."""

import re
from dataclasses import dataclass

from core.phone import normalize_digits

AR_TO_LATIN = {"ا": "A", "ب": "B", "ح": "J", "د": "D", "ر": "R", "س": "S", "ص": "X", "ط": "T", "ع": "E", "ق": "G",
               "ك": "K", "ل": "L", "م": "Z", "ن": "N", "هـ": "H", "و": "U", "ى": "V"}
LATIN_LETTERS = set(AR_TO_LATIN.values())
LATIN_TO_AR = {v: k for k, v in AR_TO_LATIN.items()}
EASTERN_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
# Keyboard forms of the same plate letter. Only exact equivalents: no look-alikes, no guesses.
_VARIANTS = {"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ي": "ى", "ه": "هـ", "ھ": "هـ"}
_STRIP = re.compile(r"[\s\-_.ـ‎‏‪-‮⁦-⁩]")
_ARABIC = re.compile(r"[؀-ۿ]")


class PlateInvalid(ValueError):
    """`code`: plate_letters_count, plate_letter_unknown, plate_mixed_script, plate_digits_count or
    plate_other_invalid."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Plate:
    kind: str          # SAUDI | OTHER
    display: str       # what staff see: both rows of a Saudi plate, or as entered
    key: str           # search key, never displayed as the plate
    letters: str = ""
    digits: str = ""
    script: str = ""   # ar | en (Saudi plates)


def _arabic_letters(text: str) -> list[str]:
    """Arabic plate letters, with keyboard variants folded; هـ counts as one letter however it is typed."""
    out = []
    for ch in text:
        ch = _VARIANTS.get(ch, ch)
        if ch == "هـ" or ch in AR_TO_LATIN:
            out.append(ch)
        else:
            raise PlateInvalid("plate_letter_unknown")
    return out


def saudi_plate(letters: str, digits: str) -> Plate:
    raw = _STRIP.sub("", normalize_digits(letters or ""))
    if _ARABIC.search(raw) and re.search(r"[A-Za-z]", raw):
        raise PlateInvalid("plate_mixed_script")
    if _ARABIC.search(raw):
        script, arabic = "ar", _arabic_letters(raw)  # in reading order, right to left
        latin = [AR_TO_LATIN[c] for c in reversed(arabic)]
    else:
        script, latin = "en", list(raw.upper())  # as on the plate, left to right
        if any(c not in LATIN_LETTERS for c in latin):
            raise PlateInvalid("plate_letter_unknown")
        arabic = [LATIN_TO_AR[c] for c in reversed(latin)]
    if len(latin) != 3:
        raise PlateInvalid("plate_letters_count")
    number = _STRIP.sub("", normalize_digits(digits or ""))
    if not re.fullmatch(r"\d{1,4}", number):
        raise PlateInvalid("plate_digits_count")
    display = f"{' '.join(arabic)} {number.translate(EASTERN_DIGITS)} | {' '.join(latin)} {number}"
    return Plate(kind="SAUDI", display=display, key=f"{''.join(latin)}{number}",
                 letters="".join(arabic if script == "ar" else latin), digits=number, script=script)


def other_plate(text: str) -> Plate:
    shown = re.sub(r"\s+", " ", normalize_digits(text or "")).strip().upper()
    key = search_key(shown)
    if not (2 <= len(key) <= 20) or not re.fullmatch(r"[\w\- ]+", shown):
        raise PlateInvalid("plate_other_invalid")
    return Plate(kind="OTHER", display=shown[:40], key=key)


def search_key(text: str) -> str:
    """Digits normalised, Saudi plate letters in either script folded to Latin, spaces and hyphens removed. A run of
    Arabic letters is typed in reading order (right to left), so it is reversed first, as on the plate's English row
    (ADR-0026). A both-rows display ("ا ب ح ١٢٣٤ | J B A 1234") searches as its English row."""
    text = normalize_digits(text or "")
    if "|" in text:
        text = text.split("|", 1)[1]
    out, run = [], []
    for ch in _STRIP.sub("", text) + " ":
        ch = _VARIANTS.get(ch, ch)
        if ch in AR_TO_LATIN:
            run.append(AR_TO_LATIN[ch])
            continue
        out.extend(reversed(run))
        run = []
        if ch != " ":
            out.append(ch)
    return "".join(out).upper()
