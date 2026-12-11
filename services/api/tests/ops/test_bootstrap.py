"""`manage.py bootstrap_site`: the first organisation, venue, key board, zones and admin of a real installation
(production starts with no demo data; docs/PRODUCTION_SETUP.md). It creates no credential: the admin's password is
then set with Django's `changepassword` in an interactive terminal (ADR-0018)."""

import io
import re

import pytest
from django.core.management import CommandError, call_command

from core.models import AuditEvent
from ops.models import KeyStation, Organization, ParkingZone, Role, Staff, Venue

PHONE = "+966551230001"
PASSWORD = "quiet-harbour-lantern-58"


def run(*extra, **options):
    args = {"org": "Real Valet Co", "venue": "Main Hall", "hooks": 120, "admin_name": "First Admin",
            "admin_phone": PHONE, "operator": "Tech Owner", **options}
    out = io.StringIO()
    call_command("bootstrap_site", *extra, stdout=out, **args)
    return out.getvalue()


def nothing_created():
    return not (Organization.objects.exists() or Venue.objects.exists() or KeyStation.objects.exists()
                or ParkingZone.objects.exists() or Staff.objects.exists())


def test_creates_the_site_and_an_admin_without_any_usable_credential(db):
    printed = run(zone=["A:المنطقة أ:Zone A", "b2:الساحة:Yard"], timezone="Asia/Riyadh")
    org = Organization.objects.get()
    venue = Venue.objects.get(org=org)
    assert (org.name, venue.name, venue.timezone) == ("Real Valet Co", "Main Hall", "Asia/Riyadh")
    assert KeyStation.objects.get(venue=venue).hook_count == 120
    assert sorted(ParkingZone.objects.filter(venue=venue).values_list("code", "label_en")) == [
        ("A", "Zone A"), ("B2", "Yard")]
    admin = Staff.objects.get(org=org)
    assert (admin.role, admin.enabled, admin.full_name, admin.phone_e164) == (Role.ADMIN, True, "First Admin", PHONE)
    assert not admin.user.has_usable_password()
    # Nothing secret is printed; the next step is named exactly.
    assert not re.search(r"\b\d{8}\b", printed)
    assert f"manage.py changepassword {PHONE}" in printed
    record = AuditEvent.objects.get(action="site.bootstrap")
    assert record.summary["operator"] == "Tech Owner" and record.summary["zones"] == ["A", "B2"]
    assert PHONE not in str(record.summary)  # no personal data in the audit summary


def _changepassword(username, monkeypatch):
    monkeypatch.setattr("getpass.getpass", lambda prompt="": PASSWORD)  # the operator types it twice, unseen
    call_command("changepassword", username, stdout=io.StringIO())


def test_the_admin_it_creates_signs_in_once_changepassword_sets_the_password(db, monkeypatch):
    from django.test import Client

    run(zone=["A:المنطقة أ:Zone A"])
    _changepassword(PHONE, monkeypatch)
    response = Client().post("/api/auth/login", {"username": "0551230001", "password": PASSWORD},
                             content_type="application/json")
    assert response.status_code == 200 and response.json() == {"ok": True, "role": "ADMIN"}


def test_refuses_once_any_organisation_exists_and_changes_nothing(db):
    run()
    before = (Organization.objects.count(), Staff.objects.count(), AuditEvent.objects.count())
    with pytest.raises(CommandError, match="already set up"):
        run(org="Second Org", admin_phone="+966551230002")
    assert (Organization.objects.count(), Staff.objects.count(), AuditEvent.objects.count()) == before


def test_dry_run_checks_everything_and_writes_nothing(db):
    printed = run("--dry-run", zone=["A:المنطقة أ:Zone A"])
    assert "dry run" in printed.lower() and "Main Hall" in printed
    assert nothing_created() and not AuditEvent.objects.filter(action="site.bootstrap").exists()


@pytest.mark.parametrize(("options", "message"), [
    ({"admin_phone": "12"}, "admin phone"),
    ({"timezone": "Mars/Olympus"}, "time zone"),
    ({"hooks": 0}, "hooks"),
    ({"zone": ["TOOLONG1:أ:A"]}, "zone"),
    ({"zone": ["A:أ:A", "a:ب:B"]}, "zone"),
    ({"zone": ["A::Zone A"]}, "zone"),
    ({"org": "  "}, "org"),
    ({"operator": " "}, "operator"),
    ({"admin_username": "0551230001"}, "admin username"),  # a phone number in another form: sign-in could never match
    ({"admin_username": "first admin"}, "admin username"),
])
def test_refuses_invalid_input_before_writing_anything(db, options, message):
    with pytest.raises(CommandError, match=message):
        run(**options)
    assert nothing_created()


def test_a_chosen_sign_in_name_is_named_in_the_next_step(db, monkeypatch):
    printed = run(admin_username="chief.admin")
    assert "manage.py changepassword chief.admin" in printed
    _changepassword("chief.admin", monkeypatch)
    assert Staff.objects.get().user.check_password(PASSWORD)


def test_a_sign_in_name_that_is_taken_is_refused_before_anything_is_written(db):
    from django.contrib.auth import get_user_model

    get_user_model().objects.create_user(username="chief")
    with pytest.raises(CommandError, match="already taken"):
        run(admin_username="Chief")
    assert nothing_created()


def test_a_dry_run_on_a_site_already_set_up_says_so(db):
    run()
    with pytest.raises(CommandError, match="already set up"):
        run("--dry-run", org="Second Org", admin_phone="+966551230002")
