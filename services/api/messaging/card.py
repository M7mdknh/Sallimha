"""The customer's digital card (ADR-0023): one image sent with "Your car is parked", in the customer's language.

The plum band carries the emblem, the ticket number (the key tag's number, ADR-0022), the plate, the car and the
venue; a gold strip asks the customer to show it at collection. No car photo (the owner's choice). The valet compares
the number and the plate on this card before handing over the key (ADR-0014), forwarded or not.

Rendered only when the message is sent, from the ticket as it stands, and never stored. Arabic is shaped here
(arabic-reshaper, python-bidi) and drawn with the basic layout, because Pillow's wheels do not include FriBiDi and the
server may not have it."""

import io
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import arabic_reshaper
from bidi import get_display
from PIL import Image, ImageDraw, ImageFont

ASSETS = Path(__file__).resolve().parent / "card_assets"
WIDTH = 1200
BAND = 700  # the plum band
FOOT = 84  # the gold strip with the instruction
PAD = 64
PLUM, GOLD, PAPER, INK, MUTED_ON_PLUM = "#251B35", "#C6A15B", "#F7F4EE", "#25202D", "#CFC6DA"
MAX_BYTES = 4_500_000  # under Meta's 5 MB for an image header (the card is far smaller)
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


def _centred(draw: ImageDraw.ImageDraw, text: str, box: tuple[int, int, int, int], size: int, fill: str, *,
             rtl: bool) -> None:
    """Draws one line in the middle of `box`, both ways, by the ink of its glyphs (Arabic and Latin fonts sit on the
    baseline differently, so a shared line height would leave one script high or low)."""
    left, top, right, bottom = box
    text, size = _fit(text, size, True, rtl, right - left - 24)
    runs = _runs(text, rtl)
    ink_top = min(_font(True, a, size).getbbox(r, anchor="ls")[1] for r, a in runs)
    ink_bottom = max(_font(True, a, size).getbbox(r, anchor="ls")[3] for r, a in runs)
    width = _width(text, size, True, rtl)
    x = left + (right - left - width) / 2
    baseline = (top + bottom) / 2 - (ink_top + ink_bottom) / 2
    for run, arabic in runs:
        font = _font(True, arabic, size)
        draw.text((x, baseline), run, font=font, fill=fill, anchor="ls")
        x += font.getlength(run)


def _saudi_plate(draw: ImageDraw.ImageDraw, plate: str, top: int, rtl: bool) -> None:
    """A Saudi plate as on the car (ADR-0026): white with a black border, the Arabic row above the English row, digits
    on the left and letters on the right, and the side strip with «السعودية» and K S A. The national emblem is left
    out on purpose: this is a picture of the plate on a card, never a reproduction of an official plate.
    `plate` is "ا ب ح ١٢٣٤ | J B A 1234"."""
    arabic, _, english = plate.partition(" | ")
    rows = [(arabic.rpartition(" ")[2], arabic.rpartition(" ")[0], True),
            (english.rpartition(" ")[2], english.rpartition(" ")[0], False)]
    strip, body, ph, row_h = 84, 560, 168, 84
    pw = body + strip
    px = WIDTH - PAD - pw if rtl else PAD
    black, white = "#111111", "#FFFFFF"
    draw.rounded_rectangle((px, top, px + pw, top + ph), radius=16, fill=white, outline=black, width=6)
    sx = px + body  # the strip on the right, as on the plate
    draw.line((sx, top + 3, sx, top + ph - 3), fill=black, width=4)
    middle = px + body // 2
    draw.line((px + 3, top + row_h, sx, top + row_h), fill=black, width=4)
    draw.line((middle, top + 3, middle, top + ph - 3), fill=black, width=4)
    for i, (digits, letters, arabic_row) in enumerate(rows):  # each centred in its own box
        cell_top = top + i * row_h
        _centred(draw, digits, (px, cell_top, middle, cell_top + row_h), 54, black, rtl=arabic_row)
        _centred(draw, letters, (middle, cell_top, sx, cell_top + row_h), 54, black, rtl=arabic_row)
    # The strip: the country's name in Arabic, then K S A stacked, each centred.
    _centred(draw, "السعودية", (sx, top + 6, px + pw, top + 40), 17, black, rtl=True)
    for j, ch in enumerate("KSA"):
        _centred(draw, ch, (sx, top + 40 + j * 40, px + pw, top + 80 + j * 40), 30, black, rtl=False)


def render(data: CardData) -> bytes:
    """The card as a JPEG."""
    lang = data.language if data.language in WORDS else "ar"
    rtl, words = lang == "ar", WORDS[lang]
    image = Image.new("RGB", (WIDTH, BAND + FOOT), PLUM)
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
    if " | " in data.plate:
        _saudi_plate(draw, data.plate, y + 46, rtl)
        y += 46 + 168 + 22
    else:
        plate_rtl = bool(ARABIC.search(data.plate))  # another plate written in Arabic reads right to left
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

    draw.rectangle((0, BAND, WIDTH, BAND + FOOT), fill=GOLD)
    _line(draw, words["show"], BAND + 18, 30, PLUM, rtl=rtl, bold=True)

    out = io.BytesIO()
    image.save(out, "JPEG", quality=88, optimize=True)
    return out.getvalue()
