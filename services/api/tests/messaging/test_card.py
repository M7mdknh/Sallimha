"""The digital card image (ADR-0023). Synthetic data only."""

import io

from PIL import Image

from messaging import card

AR = card.CardData(number="#027", plate="أ ب ج 1234", car="تويوتا كامري أبيض", venue="قاعة تجريبية", language="ar")
EN = card.CardData(number="#027", plate="A B J 1234", car="Toyota Camry White", venue="Sample Hall", language="en")


def _open(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data))


def test_the_card_is_a_jpeg_under_metas_limit_in_both_languages():
    for data in (AR, EN):
        image = card.render(data)
        assert _open(image).format == "JPEG" and _open(image).size == (card.WIDTH, card.BAND + card.FOOT)
        assert len(image) <= card.MAX_BYTES


def test_arabic_is_shaped_and_ordered_for_drawing_without_raqm():
    runs = card._runs("بطاقة سيارتك", rtl=True)
    text = "".join(r for r, _ in runs)
    assert all(arabic for _, arabic in runs)
    assert any("\ufe70" <= ch <= "\ufeff" for ch in text)  # joined letter forms, not isolated code points
    assert text != "بطاقة سيارتك"


def test_mixed_lines_use_each_scripts_font():
    runs = card._runs("قاعة Al Reem", rtl=True)
    assert {arabic for _, arabic in runs} == {True, False}


def test_a_long_line_is_shrunk_then_shortened_to_fit():
    text, size = card._fit("قاعة " * 60, 36, False, True, 500)
    assert text.endswith("…") and size < 36 and card._width(text, size, False, True) <= 500


def test_an_unknown_language_or_empty_fields_still_draw_a_card():
    data = card.CardData(number="#001", plate="", car="", venue="", language="fr")
    assert _open(card.render(data)).size == (card.WIDTH, card.BAND + card.FOOT)


# --- the car line in the customer's language (ops.services.vehicles.described) ---------------------------------------

def _ticket(**fields):
    from types import SimpleNamespace

    return SimpleNamespace(**({"vehicle_make": "", "vehicle_model": "", "vehicle_colour": "",
                               "vehicle_description": ""} | fields))


def test_the_car_is_described_in_the_customers_language(db):
    from ops.models import VehicleMake
    from ops.services import vehicles

    vehicles.ensure_catalogue()
    make = VehicleMake.objects.get(name_en="Toyota")
    ticket = _ticket(vehicle_make="Toyota", vehicle_model="Camry", vehicle_colour="white",
                     vehicle_description="تويوتا كامري أبيض")  # written in the valet's language
    assert vehicles.described(ticket, "en") == "Toyota Camry White"
    assert vehicles.described(ticket, "ar") == f"{make.label('ar')} Camry أبيض"


def test_a_typed_make_and_a_ticket_from_before_the_catalogue_keep_their_words(db):
    from ops.services import vehicles

    typed = _ticket(vehicle_make="Synthetic Motors", vehicle_model="X1", vehicle_colour="other")
    assert vehicles.described(typed, "en") == "Synthetic Motors X1 Other colour"
    old = _ticket(vehicle_description="سيارة بيضاء صغيرة")
    assert vehicles.described(old, "en") == "سيارة بيضاء صغيرة"


def test_a_saudi_plate_is_drawn_as_the_plate_with_both_rows():
    data = card.CardData(number="#027", plate="ا ب ح ١٢٣٤ | J B A 1234", car="", venue="", language="en")
    image = _open(card.render(data)).convert("RGB")
    assert image.size == (card.WIDTH, card.BAND + card.FOOT)
    # The plate is white (as on the car), drawn on the reading side: the left in English.
    assert sum(image.getpixel((card.PAD + 40, card.PAD + 300 + 46 + 40))) > 700
