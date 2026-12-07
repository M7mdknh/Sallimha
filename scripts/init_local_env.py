#!/usr/bin/env python3
"""Create or update the git-ignored local .env from .env.example without overwriting anything.

    python3 scripts/init_local_env.py           # create .env, or append the names it lacks
    python3 scripts/init_local_env.py --check   # list missing names only; exit 1 if any; write nothing

- A missing .env is created as a copy of .env.example, readable by its owner only.
- An existing .env keeps every line as it is. Names that are in .env.example but not in .env (set or commented out)
  are appended at the end with their explanation, under a dated marker.
- Only names are printed, never values. Local development only: staging and production take their settings from the
  hosting provider's environment or secret store (docs/PRODUCTION_SETUP.md).
"""

import argparse
import datetime
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSIGNMENT = re.compile(r"^\s*(?:#\s*)?(?:export\s+)?([A-Z][A-Z0-9_]*)\s*=")


def entries(text: str) -> list[tuple[str, list[str]]]:
    """(name, lines) for each assignment in the example: its explanatory comments, then the line itself."""
    found, comments = [], []
    for line in text.splitlines():
        match = ASSIGNMENT.match(line)
        if match and not line.lstrip().startswith("# ["):  # "# [required] …" is an explanation, not a name
            found.append((match.group(1), [*comments, line]))
            comments = []
        elif line.startswith("#") and not set(line) <= {"#", "-", " "}:
            comments.append(line)
        else:
            comments = []  # a blank line or a section rule ends an explanation
    return found


def names_in(text: str) -> set[str]:
    return {m.group(1) for line in text.splitlines() if (m := ASSIGNMENT.match(line))}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="report missing names only; write nothing")
    parser.add_argument("--env", type=Path, default=ROOT / ".env", help=argparse.SUPPRESS)
    parser.add_argument("--example", type=Path, default=ROOT / ".env.example", help=argparse.SUPPRESS)
    args = parser.parse_args()

    example = args.example.read_text(encoding="utf-8")
    if args.env.is_symlink():
        print(f"refused: {args.env} is a symbolic link; edit the file it points to by hand", file=sys.stderr)
        return 2
    if not args.env.exists():
        if args.check:
            print(f"{args.env.name} does not exist; run without --check to create it")
            return 1
        fd = os.open(args.env, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(example)
        print(f"created {args.env.name} from {args.example.name} ({len(entries(example))} names; "
              "secrets left empty use local development defaults)")
        return 0

    current = args.env.read_text(encoding="utf-8")
    present = names_in(current)
    missing = [(name, lines) for name, lines in entries(example) if name not in present]
    if not missing:
        print(f"{args.env.name} already has every name in {args.example.name}; nothing changed")
        return 0
    print(("missing from " if args.check else "adding to ") + f"{args.env.name}: " + ", ".join(n for n, _ in missing))
    if args.check:
        return 1
    block = [f"\n# --- added by scripts/init_local_env.py on {datetime.date.today()} from {args.example.name} ---"]
    for _name, lines in missing:
        block.extend(lines)
    with args.env.open("a", encoding="utf-8") as handle:
        handle.write(("" if current.endswith("\n") or not current else "\n") + "\n".join(block) + "\n")
    print("existing lines and values were left as they were")
    return 0


if __name__ == "__main__":
    sys.exit(main())
