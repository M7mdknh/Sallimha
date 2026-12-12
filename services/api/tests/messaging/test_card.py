"""The digital card image (ADR-0023). Synthetic data only."""

import io

from PIL import Image

from messaging import card

AR = card.CardData(number="#027", plate="أ ب ج 1234", car="تويوتا كامري أبيض", venue="قاعة تجريبية", language="ar")
EN = card.CardData(number="#027", plate="A B J 1234", car="Toyota Camry White", venue="Sample Hall", language="en")


def _photo(**save) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (600, 900), "#445566").save(out, "JPEG", **save)
    return out.getvalue()


def _open(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data))


def test_the_card_is_a_jpeg_under_metas_limit_in_both_languages():
    for data in (AR, EN):
        image = _open(card.render(data, _photo()))
        assert image.format == "JPEG" and image.size == (card.WIDTH, card.BAND + card.PHOTO)
        assert len(card.render(data, _photo())) <= card.MAX_BYTES


def test_without_a_photo_or_with_an_unreadable_one_the_card_stands_alone():
    for photo in (None, b"\xff\xd8\xff" + b"0" * 64):
        assert _open(card.render(AR, photo)).size == (card.WIDTH, card.BAND + card.FOOT)


def test_arabic_is_shaped_and_ordered_for_drawing_without_raqm():
    runs = card._runs("بطاقة سيارتك", rtl=True)
    text = "".join(r for r, _ in runs)
    assert all(arabic for _, arabic in runs)
    assert any("ﹰ" <= ch <= "﻿" for ch in text)  # joined letter forms, not isolated code points
    assert text != "بطاقة سيارتك"


def test_mixed_lines_use_each_scripts_font():
    runs = card._runs("قاعة Al Reem", rtl=True)
    assert {arabic for _, arabic in runs} == {True, False}


def test_a_long_line_is_shrunk_then_shortened_to_fit():
    text, size = card._fit("قاعة " * 60, 36, False, True, 500)
    assert text.endswith("…") and size < 36 and card._width(text, size, False, True) <= 500


def test_the_photo_metadata_is_never_copied():
    exif = Image.Exif()
    exif[0x010F] = "SIMULATED-CAMERA"  # Make
    exif[0x0112] = 6  # rotated: the card turns it upright
    image = _open(card.render(EN, _photo(exif=exif.tobytes())))
    assert not image.getexif()
    assert b"SIMULATED-CAMERA" not in card.render(EN, _photo(exif=exif.tobytes()))


def test_an_unknown_language_draws_the_arabic_card():
    data = card.CardData(number="#001", plate="", car="", venue="", language="fr")
    assert _open(card.render(data)).size == (card.WIDTH, card.BAND + card.FOOT)
