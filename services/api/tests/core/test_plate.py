"""Plate entry (ADR-0013, ADR-0026): Saudi plates in both rows whichever script was typed, other plates as typed, and
a search key that matches either script."""

import pytest

from core.plate import PlateInvalid, other_plate, saudi_plate, search_key


def test_an_arabic_entry_is_shown_in_both_rows_with_the_english_letters_mirrored():
    plate = saudi_plate("ا ب ح", "١٢٣٤")
    assert (plate.kind, plate.letters, plate.digits, plate.script) == ("SAUDI", "ابح", "1234", "ar")
    assert plate.display == "ا ب ح ١٢٣٤ | J B A 1234"  # English left to right, Arabic right to left
    assert plate.key == "JBA1234"


def test_an_english_entry_gives_the_same_plate():
    plate = saudi_plate("jba", "۱۲۳۴")
    assert (plate.letters, plate.digits, plate.script) == ("JBA", "1234", "en")
    assert (plate.display, plate.key) == (saudi_plate("ابح", "1234").display, "JBA1234")


@pytest.mark.parametrize("letters", ["خبح", "ابف", "زاب", "ABC", "QAB"])
def test_letters_not_on_saudi_plates_are_refused(letters):
    with pytest.raises(PlateInvalid) as caught:
        saudi_plate(letters, "12")
    assert caught.value.code == "plate_letter_unknown"


def test_keyboard_variants_become_plate_letters():
    assert saudi_plate("أ ي ه", "5").letters == "اىهـ"
    assert saudi_plate("إآ ـبـ", "5").letters == "ااب"


@pytest.mark.parametrize("letters,digits,code", [
    ("ابحد", "12", "plate_letters_count"),    # four letters
    ("اب", "12", "plate_letters_count"),
    ("اب ث", "12", "plate_letter_unknown"),   # ث is not used on Saudi plates: Other plate instead
    ("ABC", "12", "plate_letter_unknown"),    # C is not a Saudi plate letter
    ("اBح", "12", "plate_mixed_script"),
    ("ابح", "", "plate_digits_count"),
    ("ابح", "12345", "plate_digits_count"),
    ("ابح", "12a", "plate_digits_count"),
])
def test_refusals_never_guess(letters, digits, code):
    with pytest.raises(PlateInvalid) as caught:
        saudi_plate(letters, digits)
    assert caught.value.code == code


def test_leading_zeros_are_neither_added_nor_removed():
    assert saudi_plate("ABJ", "0071").digits == "0071"
    assert saudi_plate("ABJ", "71").digits == "71"


def test_other_plates_are_kept_as_typed():
    plate = other_plate("  dxb  a-12345 ")
    assert (plate.kind, plate.display, plate.key) == ("OTHER", "DXB A-12345", "DXBA12345")
    with pytest.raises(PlateInvalid):
        other_plate("x")


def test_search_key_matches_either_script_and_any_spacing():
    plate = saudi_plate("ا ب ح", "1234")
    assert search_key("JBA 1234") == plate.key
    assert search_key("ا ب ح ١٢٣٤") == plate.key  # Arabic typed in reading order
    assert search_key("jba-1234") == plate.key
    assert search_key("أبح1234") == plate.key
    assert search_key(plate.display) == plate.key  # the two-row display itself
