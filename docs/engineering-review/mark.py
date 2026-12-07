"""Record a returned batch in coverage.csv: `python3 docs/engineering-review/mark.py B05-messaging-core`.

Reads the batch's file list (batches/plan.json) and the per-file table of batches/<batch>.md. A planned file whose
table row says it was reviewed becomes `reviewed (<batch>)` with the finding ids from that row; a planned file the
table does not cover stays pending and is printed, so a batch can never mark a file nobody read."""

import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "coverage.csv"
ROW = re.compile(r"^\|\s*`?([^|`]+?)`?\s*\|\s*(yes[^|]*)\|(.*)$")


def main(batch: str) -> int:
    planned = json.loads((HERE / "batches" / "plan.json").read_text())[batch]
    table = {}
    for line in (HERE / "batches" / f"{batch}.md").read_text(encoding="utf-8").splitlines():
        if m := ROW.match(line):
            table[m.group(1).strip()] = sorted(set(re.findall(r"\b[AB]\d\d-\d+\b", m.group(3))))
    with OUT.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    by_path = {r["path"]: r for r in rows}
    missing = []
    for path in planned:
        hit = next((ids for name, ids in table.items() if path == name or path.endswith("/" + name)), None)
        if hit is None or path not in by_path:
            missing.append(path)
            continue
        row = by_path[path]
        row["review_status"] = f"reviewed ({batch})"
        row["findings"] = "; ".join(sorted(set(filter(None, row["findings"].split("; "))) | set(hit)))
    with OUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"{batch}: {len(planned) - len(missing)} of {len(planned)} marked reviewed")
    for path in missing:
        print("  not in the report's table (left pending):", path)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
