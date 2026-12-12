"""The customer's digital card (ADR-0023): one image sent with "Your car is parked", in the customer's language.

The plum band carries the emblem, the ticket number (the key tag's number, ADR-0022), the plate, the car and the
venue; the car's first drop-off photo follows below when there is one (ADR-0016). The valet compares the number and
the plate on this card before handing over the key (ADR-0014).

Rendered only when the message is sent, never stored: nothing about the car stays in an image file of ours, and a
photo deleted meanwhile is never drawn. Arabic is shaped here (arabic-reshaper, python-bidi) and drawn with the basic
layout, because Pillow's wheels do not include FriBiDi and the server may not have it."""

import io
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import arabic_reshaper
from bidi import get_display
from PIL import Image, ImageDraw, ImageFont, ImageOps

ASSETS = Path(__file__).resolve().parent / "card_assets"
WIDTH = 1200
BAND = 640  # the card itself; the photo below makes the image square
PHOTO = 560
FOOT = 84  # the instruction's strip when there is no photo
PAD = 64
PLUM, GOLD, PAPER, INK, MUTED_ON_PLUM = "#251B35", "#C6A15B", "#F7F4EE", "#25202D", "#CFC6DA"
MAX_BYTES = 4_500_000  # under Meta's 5 MB for an image header
ARABIC = re.compile(r"[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")

WORDS = {
    "ar": {"title": "بطاقة سيارتك", "ticket": "رقم التذكرة", "plate": "اللوحة",
           "show": "أظهر هذه البطاقة للفاليه عند استلام سيارتك"},
    "en": {"title": "Your car card", "ticket": "Ticket", "plate": "Plate",
           "show": "Show this card to the valet when you collect your car"},
}


@dataclass(frozen=True)
class CardData:
    number: str  # "#027"
    plate: str
    car: str  # make, model and colour in the customer's language
    venue: str
    language: str  # "ar" or "en"


@cache
def _font(bold: bool, arabic: bool, size: int) -> ImageFont.FreeTypeFont:
    name = ("NotoSansArabic" if arabic else "NotoSans") + ("-Bold" if bold else "-Regular") + ".ttf"
    return ImageFont.truetype(str(ASSETS / name), size, layout_engine=ImageFont.Layout.BASIC)


def _runs(text: str, rtl: bool) -> list[tuple[str, bool]]:
    """The line in display order, cut into runs of Arabic and other characters (each needs its own font)."""
    visual = get_display(arabic_reshaper.reshape(text), base_dir="R" if rtl else "L")
    runs: list[tuple[str, bool]] = []
    for ch in visual:
        arabic = bool(ARABIC.match(ch)) or (ch == " " and bool(runs) and runs[-1][1])
        if runs and runs[-1][1] == arabic:
            runs[-1] = (runs[-1][0] + ch, arabic)
        else:
            runs.append((ch, arabic))
    return runs


def _width(text: str, size: int, bold: bool, rtl: bool) -> int:
    return int(sum(_font(bold, a, size).getlength(run) for run, a in _runs(text, rtl)))


def _fit(text: str, size: int, bold: bool, rtl: bool, room: int) -> tuple[str, int]:
    """Shrinks the size down to 70% to fit `room`, then shortens the text with an ellipsis."""
    for s in range(size, int(size * 0.7) - 1, -2):
        if _width(text, s, bold, rtl) <= room:
            return text, s
    s = int(size * 0.7)
    while len(text) > 1 and _width(text + "…", s, bold, rtl) > room:
        text = text[:-1].rstrip()
    return text + "…", s


def _line(draw: ImageDraw.ImageDraw, text: str, y: int, size: int, fill: str, *, rtl: bool, bold: bool = False,
          room: int = WIDTH - 2 * PAD, left: int | None = None) -> int:
    """Draws one line from its top `y`, aligned to the reading side (right for Arabic) or starting at `left`; returns
    its width. Every run sits on one baseline, whichever font draws it."""
    text, size = _fit(text, size, bold, rtl, room)
    width = _width(text, size, bold, rtl)
    x = left if left is not None else (WIDTH - PAD - width if rtl else PAD)
    baseline = y + _font(bold, False, size).getmetrics()[0]
    for run, arabic in _runs(text, rtl):
        font = _font(bold, arabic, size)
        draw.text((x, baseline), run, font=font, fill=fill, anchor="ls")
        x += font.getlength(run)
    return width


def _photo(raw: bytes) -> Image.Image | None:
    try:
        image = ImageOps.exif_transpose(Image.open(io.BytesIO(raw)))
        return ImageOps.fit(image.convert("RGB"), (WIDTH, PHOTO), method=Image.Resampling.LANCZOS)
    except (OSError, ValueError, Image.DecompressionBombError):
        return None  # unreadable: the card goes without it


def render(data: CardData, photo: bytes | None = None) -> bytes:
    """The card as a JPEG, with the photo below when it can be read. Metadata is never copied from the photo."""
    lang = data.language if data.language in WORDS else "ar"
    rtl, words = lang == "ar", WORDS[lang]
    picture = _photo(photo) if photo else None
    image = Image.new("RGB", (WIDTH, BAND + (PHOTO if picture else FOOT)), PLUM)
    draw = ImageDraw.Draw(image)

    emblem = Image.open(ASSETS / "emblem.png").convert("RGBA")
    emblem.thumbnail((180, 180))
    ex = PAD if rtl else WIDTH - PAD - emblem.width  # the emblem on the side opposite the text
    image.paste(emblem, (ex, PAD - 8), emblem)
    room = WIDTH - 2 * PAD - emblem.width - 32

    _line(draw, words["title"], PAD - 6, 40, GOLD, rtl=rtl, bold=True, room=room)
    _line(draw, words["ticket"], PAD + 62, 30, MUTED_ON_PLUM, rtl=rtl, room=room)
    # The number, the largest thing on the card; always left to right (#027).
    number_font = _font(True, False, 150)
    nw = int(number_font.getlength(data.number))
    nx = WIDTH - PAD - nw if rtl else PAD
    draw.text((nx, PAD + 92), data.number, font=number_font, fill=PAPER)

    # The plate, on a light plate-shaped box.
    y = PAD + 300
    _line(draw, words["plate"], y, 30, MUTED_ON_PLUM, rtl=rtl)
    plate_rtl = bool(ARABIC.search(data.plate))  # a Saudi plate in Arabic letters reads right to left
    plate_text, plate_size = _fit(data.plate or "—", 64, True, plate_rtl, WIDTH - 2 * PAD - 64)
    pw = _width(plate_text, plate_size, True, plate_rtl) + 64
    px = WIDTH - PAD - pw if rtl else PAD
    draw.rounded_rectangle((px, y + 46, px + pw, y + 46 + 100), radius=14, fill=PAPER, outline=GOLD, width=4)
    _line(draw, plate_text, y + 46 + 6, plate_size, INK, rtl=plate_rtl, bold=True, room=pw, left=px + 32)

    y += 170
    if data.car:
        _line(draw, data.car, y, 36, PAPER, rtl=rtl, bold=True)
    if data.venue:
        _line(draw, data.venue, y + 52, 30, MUTED_ON_PLUM, rtl=rtl)

    if picture:
        image.paste(picture, (0, BAND))
        strip = BAND + PHOTO - 76  # the instruction over a dark strip at the photo's foot
        overlay = Image.new("RGBA", (WIDTH, 76), (37, 27, 53, 215))
        image.paste(overlay, (0, strip), overlay)
        _line(draw, words["show"], strip + 16, 30, PAPER, rtl=rtl)
    else:
        draw.rectangle((0, BAND, WIDTH, BAND + FOOT), fill=GOLD)
        _line(draw, words["show"], BAND + 18, 30, PLUM, rtl=rtl, bold=True)

    for quality in (88, 80, 70):
        out = io.BytesIO()
        image.save(out, "JPEG", quality=quality, optimize=True)
        if out.tell() <= MAX_BYTES:
            return out.getvalue()
    return out.getvalue()
