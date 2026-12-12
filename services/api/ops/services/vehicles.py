"""Make, model and colour from the catalogue (ADR-0015). The server checks what the app picked and composes the
description shown everywhere, in the valet's language."""

import json
from dataclasses import dataclass
from pathlib import Path

from django.db import transaction

from core.errors import DomainError
from ops.models import VehicleMake, VehicleModel

# A fixed list, so a colour is never mistyped either. Arabic labels as a colour name ("Colour: white").
COLOURS = {
    "white": ("أبيض", "White"), "black": ("أسود", "Black"), "silver": ("فضي", "Silver"), "grey": ("رمادي", "Grey"),
    "red": ("أحمر", "Red"), "maroon": ("عنابي", "Maroon"), "blue": ("أزرق", "Blue"), "green": ("أخضر", "Green"),
    "brown": ("بني", "Brown"), "beige": ("بيج", "Beige"), "gold": ("ذهبي", "Gold"), "yellow": ("أصفر", "Yellow"),
    "orange": ("برتقالي", "Orange"), "other": ("لون آخر", "Other colour"),
}


@dataclass(frozen=True)
class CarSpec:
    make: str
    model: str
    colour: str
    description: str


CATALOGUE_FILE = Path(__file__).resolve().parent.parent / "data" / "vehicle_catalogue_2026_11.json"


def ensure_catalogue() -> int:
    """Loads the dated catalogue file when the tables are empty (after the demo's reset, or a test that flushed the
    database). Migration 0013 loads it in every real database. Returns the number of makes loaded."""
    if VehicleMake.objects.exists():
        return 0
    data = json.loads(CATALOGUE_FILE.read_text(encoding="utf-8"))
    with transaction.atomic():
        for row in data["makes"]:
            make = VehicleMake.objects.create(name_en=row["en"], name_ar=row["ar"], aliases=row["aliases"])
            VehicleModel.objects.bulk_create([VehicleModel(make=make, name=name) for name in row["models"]])
    return len(data["makes"])


def catalogue() -> dict:
    makes = VehicleMake.objects.prefetch_related("models").order_by("name_en")
    return {
        "makes": [{"id": m.id, "en": m.name_en, "ar": m.name_ar, "aliases": m.aliases,
                   "models": [{"id": x.id, "name": x.name} for x in m.models.all()]} for m in makes],
        "colours": [{"code": code, "ar": ar, "en": en} for code, (ar, en) in COLOURS.items()],
    }


def resolve(*, make_id=None, make_other: str = "", model_id=None, model_other: str = "", colour: str = "",
            lang: str = "ar") -> CarSpec:
    """A make is required: picked from the list, or typed when it is missing. A picked model must belong to the
    make; a model may be typed when it is missing. Refusals: vehicle_make_required, vehicle_model_invalid."""
    lang = lang if lang in ("ar", "en") else "ar"
    make_other, model_other = (make_other or "").strip()[:60], (model_other or "").strip()[:80]
    if colour and colour not in COLOURS:
        raise DomainError("vehicle_colour_invalid")
    make = VehicleMake.objects.filter(pk=make_id).first() if make_id else None
    if make_id and make is None:
        raise DomainError("vehicle_make_required")
    if make is None and len(make_other) < 2:
        raise DomainError("vehicle_make_required")
    model = None
    if model_id:
        model = VehicleModel.objects.filter(pk=model_id).select_related("make").first()
        if model is None or make is None or model.make_id != make.id:
            raise DomainError("vehicle_model_invalid")
    make_name = make.name_en if make else make_other
    model_name = model.name if model else model_other
    words = [make.label(lang) if make else make_other, model_name,
             COLOURS[colour][0 if lang == "ar" else 1] if colour else ""]
    return CarSpec(make=make_name, model=model_name, colour=colour,
                   description=" ".join(w for w in words if w)[:200])


def picked(ticket) -> dict:
    """The ticket's car as the lists see it, so a correction starts from it."""
    make = VehicleMake.objects.filter(name_en=ticket.vehicle_make).first() if ticket.vehicle_make else None
    model = (VehicleModel.objects.filter(make=make, name=ticket.vehicle_model).first()
             if make and ticket.vehicle_model else None)
    return {"make_id": make.id if make else None, "make_other": "" if make else ticket.vehicle_make,
            "model_id": model.id if model else None, "model_other": "" if model else ticket.vehicle_model,
            "colour": ticket.vehicle_colour}


def described(ticket, lang: str) -> str:
    """The ticket's car in the customer's language (the digital card, ADR-0023): the stored description is in the
    registering valet's language. Tickets from before the catalogue keep their description as written."""
    if not ticket.vehicle_make:
        return ticket.vehicle_description
    lang = lang if lang in ("ar", "en") else "ar"
    make = VehicleMake.objects.filter(name_en=ticket.vehicle_make).first()
    colour = COLOURS.get(ticket.vehicle_colour)
    words = [make.label(lang) if make else ticket.vehicle_make, ticket.vehicle_model,
             colour[0 if lang == "ar" else 1] if colour else ""]
    return " ".join(w for w in words if w)[:200]
