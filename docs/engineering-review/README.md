# Engineering review (started 19 Nov 2026)

- **Branch:** `review/engineering-2026-11-19`.
- **Starting revision:** `6914146`. It is `4b0e3fc` plus the review fixes of 19 Nov, committed first so nothing was
  lost.
- **Scope:** every project-owned file in the repository, plus production readiness (section 6 of the request).
- **Not done here:** merge, deploy, push, or any message to a real customer.

## Files
- `coverage.csv`: one row per file (`python3 docs/engineering-review/coverage.py` rebuilds it and keeps statuses).
  Columns: path, category, review_status (`pending`, `reviewed`, `excluded: reason`, `removed`), findings (ids),
  action, verification.
- `inventory.md`: generated files, lockfiles, binaries and evidence, how each is verified, and every exclusion.
- `batches/<id>.md`: one report per review batch. It holds a per-file table and findings with file:line evidence.
- `findings.md`: the prioritised list across batches, with the status of each finding.
- `progress.md`: the ledger. **Read it first when resuming.**

## Method
1. **Baseline:** the checks on the starting revision (`progress.md`).
2. **Review batches:**
   - Each batch is a fixed list of files given to one agent of the matching type.
   - The agent reads every file fully and reviews every function, class and component.
   - Agents never edit project files. They write only their own batch report.
   - Scanner output (Knip, Vulture, Semgrep, CodeQL, Ruff, tsc) is input to a batch, not a substitute for reading the
     file.
3. **Fixes:** applied by the coordinating session in small batches, so edits never overlap.
   - Bugs come first, each with a regression test that failed first.
   - Structural clean-up comes in separate commits.
   - Relevant checks run after each batch.
4. **Re-review:** files changed after their batch review are re-read before the review closes. The `verification`
   column records it.
5. **Closing:** all checks run, `coverage.csv` is reconciled against `git ls-files`, and the final report is written.

## Protected behaviour (never weakened)
- Queue fairness (oldest first).
- One live job and one live registration per valet.
- One open request per ticket.
- Custody: no automatic reassignment after acceptance.
- Append-only audit.
- Inbound webhook idempotency and signature verification.
- Outbox delivery semantics.
- The handover checks as approved in ADR-0014: holds block it, and it is audited.
- The approved pilot scope (ADR-0011 to ADR-0015) and the brand.
