"""Find demo records in this database and, only when asked, stop their sign-ins (docs/PRODUCTION_SETUP.md):

    manage.py demo_data                                           # report only (the default)
    manage.py demo_data --disable-sign-ins --operator "your name" # then stop every demo sign-in

Nothing is deleted (see ops/services/demo_data.py); `deploy_check` keeps failing while a demo organisation exists, and
the clean path is a fresh database. Prints ids and counts only, never names, numbers or passwords."""

from django.core.management.base import BaseCommand, CommandError

from ops.services import demo_data


class Command(BaseCommand):
    help = "Report demo records (default) or disable demo sign-ins with --disable-sign-ins. Never deletes."

    def add_arguments(self, parser):
        parser.add_argument("--disable-sign-ins", action="store_true",
                            help="Stop every account that still accepts a published demo password or second factor")
        parser.add_argument("--operator", help="Your name (required with --disable-sign-ins)")

    def handle(self, *args, disable_sign_ins=False, operator=None, **options):
        operator = (operator or "").strip()
        if disable_sign_ins and not operator:
            raise CommandError("--operator is required with --disable-sign-ins")
        found = demo_data.find_demo_records()
        self.stdout.write(f"{len(found.orgs)} demo organisation(s): ids {found.orgs or '-'}\n"
                          f"{len(found.accounts)} account(s) accepting a published demo password or second factor: "
                          f"staff ids {found.accounts or '-'}")
        if not disable_sign_ins:
            self.stdout.write("Report only: nothing was changed." + (
                " To stop these sign-ins: --disable-sign-ins --operator \"your name\"." if found.accounts else ""))
            return
        disabled = demo_data.disable_demo_sign_ins(operator)
        self.stdout.write(f"Disabled {len(disabled)} demo sign-in(s); each is audited as demo.sign_in_disabled.")
        if found.orgs:
            self.stdout.write("A demo organisation remains, so deploy_check still fails: start from a fresh database "
                              "(docs/PRODUCTION_SETUP.md).")
