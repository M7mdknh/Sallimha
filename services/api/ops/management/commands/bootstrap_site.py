"""First set-up of a real installation (docs/PRODUCTION_SETUP.md):

    manage.py bootstrap_site --org "…" --venue "…" --hooks 300 --zone "A:المنطقة أ:Zone A" \\
        --admin-name "…" --admin-phone +9665XXXXXXXX --operator "your name" [--dry-run]

Creates the organisation, its venue, the key board, optional parking zones (admins can add more in Settings) and
the first admin, in one transaction, and refuses once any organisation exists. It prints no secret and creates no
usable credential: the admin's sign-in is then set up with `manage.py admin_access <phone> --first-admin` in an
interactive terminal (ADR-0012)."""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core.errors import DomainError
from ops.services import bootstrap

_MESSAGES = {"already_set_up": "refused: this installation is already set up (an organisation exists); add people "
                               "from the Team page and zones from Settings instead"}


class _DryRun(Exception):
    pass


class Command(BaseCommand):
    help = "Create the first organisation, venue, key board, zones and admin of a real installation (no secrets)."

    def add_arguments(self, parser):
        parser.add_argument("--org", required=True, help="Organisation name")
        parser.add_argument("--venue", required=True, help="Venue name")
        parser.add_argument("--timezone", default="Asia/Riyadh", help="The venue's IANA time zone")
        parser.add_argument("--pickup-ar", help="Where guests collect their car, in Arabic (default: نقطة التسليم)")
        parser.add_argument("--pickup-en", help="The same in English (default: the pickup point)")
        parser.add_argument("--key-board", help="Name of the key board (default: Key board)")
        parser.add_argument("--hooks", type=int, required=True, help="Number of hooks on the key board")
        parser.add_argument("--zone", action="append", default=[],
                            help="A parking zone as CODE:Arabic label:English label (repeatable)")
        parser.add_argument("--admin-name", required=True, help="The first admin's full name")
        parser.add_argument("--admin-phone", required=True, help="The first admin's mobile number (+966…)")
        parser.add_argument("--admin-username", help="Sign-in name if not the mobile number")
        parser.add_argument("--operator", required=True, help="Your name: the person running this on the server")
        parser.add_argument("--dry-run", action="store_true", help="Check everything and show the plan; write nothing")

    def handle(self, *args, **o):
        try:
            plan = bootstrap.make_plan(org=o["org"], venue=o["venue"], timezone=o["timezone"], hooks=o["hooks"],
                                       admin_name=o["admin_name"], admin_phone=o["admin_phone"],
                                       operator=o["operator"], admin_username=o.get("admin_username"),
                                       key_board=o.get("key_board"), pickup_ar=o.get("pickup_ar"),
                                       pickup_en=o.get("pickup_en"), zones=o["zone"])
        except DomainError as err:
            raise CommandError(f"refused: {err.detail.get('detail', err.code)}") from err
        zones = ", ".join(code for code, _a, _e in plan.zones) or "none yet (add them in Settings)"
        self.stdout.write(("Dry run: nothing will be written.\n" if o["dry_run"] else "")
                          + f"Organisation: {plan.org}\nVenue: {plan.venue} ({plan.timezone})\n"
                          f"Key board: {plan.key_board}, {plan.hooks} hooks\nZones: {zones}\n"
                          f"First admin: {plan.admin_name}")
        try:
            with transaction.atomic():
                admin = bootstrap.bootstrap_site(plan)
                if o["dry_run"]:
                    raise _DryRun  # roll back after the same checks a real run makes, the "already set up" one too
        except _DryRun:
            self.stdout.write("Dry run passed. Run again without --dry-run to create it.")
            return
        except DomainError as err:
            raise CommandError(_MESSAGES.get(err.code) or f"refused: {err.detail.get('detail', err.code)}") from err
        sign_in = admin.user.username
        self.stdout.write(
            "Created. The admin cannot sign in yet. Next, in an interactive terminal on the server, with the admin "
            "present (their identity checked in person):\n"
            f"  manage.py admin_access {sign_in} --first-admin --reason \"first installation\" --operator \"…\"\n"
            "It prints a one-time setup code and the second-factor link, once, for the admin only.")
