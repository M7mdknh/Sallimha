"""Demo data in a real installation: found precisely (the demo organisation's exact name, the published demo passwords
and second factor), reported by `deploy_check`, and handled by `manage.py demo_data`, which only reports unless asked
to disable the demo sign-ins. Nothing is deleted: the audit trail is append-only and records protect each other."""

import io

import pytest
from django.contrib.auth import authenticate
from django.core.management import CommandError, call_command

from core.models import AuditEvent
from ops.models import Organization, Role, Staff
from ops.services import demo_data, staffdir
from tests.factories import make_org, make_staff

PASSWORD = "quiet-harbour-lantern-58"


def real_supervisor():
    org = make_org()
    admin = make_staff(org, role=Role.ADMIN)
    person = staffdir.create_staff(admin, "Real Supervisor", "+966551239001", Role.SUPERVISOR)
    staffdir.complete_setup("+966551239001", staffdir.issue_setup_code(admin, person), PASSWORD)
    return person


def test_a_real_installation_has_no_demo_findings(db):
    real_supervisor()
    found = demo_data.find_demo_records()
    assert not found.any and found.orgs == [] and found.accounts == []


def test_the_seeded_demo_is_found_precisely(db):
    real = real_supervisor()
    call_command("seed_demo", stdout=io.StringIO())
    found = demo_data.find_demo_records()
    demo_org = Organization.objects.get(name=demo_data.DEMO_ORG_NAME)
    assert found.orgs == [demo_org.id]
    assert sorted(found.accounts) == sorted(Staff.objects.filter(org=demo_org).values_list("id", flat=True))
    assert real.id not in found.accounts and len(found.accounts) == 5


def test_a_renamed_demo_account_with_a_changed_password_is_not_reported(db):
    """Only what the demo published counts; a real person who happens to sign in as "admin" is not demo data."""
    call_command("seed_demo", stdout=io.StringIO())
    Organization.objects.update(name="Renamed")
    for staff in Staff.objects.select_related("user"):
        staff.user.set_password(PASSWORD)
        staff.user.save()
    Staff.objects.update(mfa_secret_enc="")
    assert not demo_data.find_demo_records().any


def test_the_report_is_the_default_and_changes_nothing(db):
    call_command("seed_demo", stdout=io.StringIO())
    before = list(Staff.objects.values_list("id", "enabled", "user__password").order_by("id"))
    audits = AuditEvent.objects.count()
    out = io.StringIO()
    call_command("demo_data", stdout=out)
    assert "1 demo organisation" in out.getvalue() and "5 account" in out.getvalue()
    assert "Report only" in out.getvalue()
    assert list(Staff.objects.values_list("id", "enabled", "user__password").order_by("id")) == before
    assert AuditEvent.objects.count() == audits


def test_disabling_demo_sign_ins_touches_only_demo_accounts(db):
    real = real_supervisor()
    call_command("seed_demo", stdout=io.StringIO())
    call_command("demo_data", "--disable-sign-ins", operator="Tech Owner", stdout=io.StringIO())
    assert authenticate(username="admin", password="sallimha-demo-admin") is None
    assert authenticate(username="+966550000101", password="sallimha-demo-valet-101") is None
    demo = Staff.objects.filter(org__name=demo_data.DEMO_ORG_NAME)
    assert not demo.filter(enabled=True).exists() and not demo.exclude(mfa_secret_enc="").exists()
    assert authenticate(username="+966551239001", password=PASSWORD).staff.id == real.id
    assert AuditEvent.objects.filter(action="demo.sign_in_disabled").count() == 5
    after = demo_data.find_demo_records()
    assert after.accounts == [] and len(after.orgs) == 1  # the organisation itself is still reported


def test_disabling_needs_the_operator(db):
    with pytest.raises(CommandError):
        call_command("demo_data", "--disable-sign-ins", stdout=io.StringIO())


def test_deploy_check_fails_while_demo_data_is_present(db):
    from core.management.commands.deploy_check import Command

    assert Command()._demo_data()[0] == "PASS"
    call_command("seed_demo", stdout=io.StringIO())
    status, name, detail = Command()._demo_data()
    assert (status, name) == ("FAIL", "demo data")
    assert "1 organisation" in detail and "5 account" in detail and "manage.py demo_data" in detail


def test_the_published_demo_second_factor_alone_is_enough_to_report_an_account(db):
    call_command("seed_demo", stdout=io.StringIO())
    admin = Staff.objects.get(user__username="admin")
    admin.user.set_password(PASSWORD)
    admin.user.save()
    assert admin.id in demo_data.find_demo_records().accounts  # its password changed, its demo factor did not


def test_disabling_ends_sessions_setup_codes_and_the_auth_account(db):
    from ops.models import AccountSetup

    call_command("seed_demo", stdout=io.StringIO())
    valet = Staff.objects.get(user__username="+966550000101")
    epoch = valet.session_epoch
    admin = Staff.objects.get(user__username="admin")
    staffdir.issue_setup_code(admin, valet)
    demo_data.disable_demo_sign_ins("Tech Owner")
    valet.refresh_from_db()
    valet.user.refresh_from_db()
    assert valet.session_epoch == epoch + 1 and not valet.user.is_active
    assert not AccountSetup.objects.filter(staff=valet, used_at__isnull=True, revoked_at__isnull=True).exists()
