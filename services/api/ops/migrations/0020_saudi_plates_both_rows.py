"""ADR-0026: Saudi plates are shown in both rows (Arabic and English), and the search key is the English row. Plates
entered before were kept in the script typed; they are rewritten once. The rules are inlined, so this migration does
not change if the plate parser changes later."""

import re

from django.db import migrations

AR_TO_LATIN = {"ا": "A", "ب": "B", "ح": "J", "د": "D", "ر": "R", "س": "S", "ص": "X", "ط": "T", "ع": "E", "ق": "G",
               "ك": "K", "ل": "L", "م": "Z", "ن": "N", "هـ": "H", "و": "U", "ى": "V"}
LATIN_TO_AR = {v: k for k, v in AR_TO_LATIN.items()}
EASTERN = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def both_rows(old: str):
    parts = old.split()
    if "|" in old or len(parts) != 4 or not re.fullmatch(r"\d{1,4}", parts[3]):
        return None
    letters, number = parts[:3], parts[3]
    if all(c in AR_TO_LATIN for c in letters):
        arabic, latin = letters, [AR_TO_LATIN[c] for c in reversed(letters)]
    elif all(c in LATIN_TO_AR for c in letters):
        latin, arabic = letters, [LATIN_TO_AR[c] for c in reversed(letters)]
    else:
        return None
    return (f"{' '.join(arabic)} {number.translate(EASTERN)} | {' '.join(latin)} {number}", f"{''.join(latin)}{number}")


def forwards(apps, schema_editor):
    Ticket = apps.get_model("ops", "Ticket")
    for ticket in Ticket.objects.filter(plate_kind="SAUDI").only("id", "vehicle_plate", "plate_key").iterator():
        rewritten = both_rows(ticket.vehicle_plate)
        if rewritten:
            Ticket.objects.filter(pk=ticket.pk).update(vehicle_plate=rewritten[0][:40], plate_key=rewritten[1][:40])


class Migration(migrations.Migration):
    dependencies = [("ops", "0019_archive_places_and_projects")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
