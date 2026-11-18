# Evidence: valet choice, corrections and handover without a code (ADR-0014), 18 Nov 2026

Branch `build/phase-0-2`. Local runs only. **CI: NOT RUN** (the commits are not pushed). Nothing is deployed. WhatsApp results are
**PASS (SIMULATED)** (development simulator).

## The report
In the demo, ticket #003 sat at "Start parking" with no plate or description, and the valet could neither fix it nor
leave it.
- **Cause:** the mid-event seed created that registration through an old service path, with a phone number and no
  car. The app's first stage can never produce that state.
- **Fix:** the seed now registers through the app's path. A test proves that every unfinished seeded registration can
  be finished by its valet (red first: `vehicle_unidentified`).
- **The real gap:** the valet had no way to correct or start over. That is fixed by decision 2 of ADR-0014.

## What changed, and the proof
| ADR-0014 | Change | Automated proof |
|---|---|---|
| 1 | Seed registers through the app's path | `tests/console/test_simulator_api.py::test_every_unfinished_seeded_registration_can_be_finished_by_its_valet` |
| 2 | The registering valet corrects the car (until parked), and the number or language (before Start parking); Start over before Start parking | `tests/app/test_corrections.py` (12); Playwright `corrections.spec.ts` |
| 3 | One car to bring back or move plus one registration per valet (two database constraints); break waits for both | `tests/app/test_two_jobs.py` (8); `tests/ops/test_constraints.py`, `test_shifts.py`; real-concurrency race `test_intake_and_retrieval_no_longer_contend_in_the_app` |
| 4 | Open list for everyone at once; the first take wins; parker marked; no automatic offers in the app | `tests/app/test_open_list.py` (14); real-concurrency race `test_two_valets_take_the_same_request_and_exactly_one_gets_it`; Playwright `open-list.spec.ts`, `valet-app.spec.ts` |
| 5 | Untaken request: late marks, supervisor issues, **Hand to a valet** (an offer; on lapse back to the list) | `test_open_list.py` (hand-over, lapse, refusals, valet cannot hand out); `tests/app/test_offer_shown.py` (ADR-0012 rules on handed offers); Playwright `open-list.spec.ts` |
| 6 | Handover without a code: `guest.car_ready`; ticket and car shown large; one tap; holds still block | `tests/app/test_handover_without_code.py`; the app journey and outage tests; Playwright journeys |

The retired valet WhatsApp flow keeps automatic offers, the code and one live task. Its suite was rerun after every
step.

## Results (one run of each on the final commit, after the review fixes)
| Check | Result |
|---|---|
| Backend (`pytest`, staff channel = app) | **637 passed** |
| Retired valet WhatsApp flow (`-m whatsapp_staff`, `SALLIMHA_TEST_ALL_LEGACY=1`) | **88 passed** |
| Browser, full suite (Playwright, installed Chrome, desktop and mobile projects) | **45 passed, 0 failed, 15 skipped** (desktop-only tests with explicit sizes) |
| `makemigrations --check`, contract regenerated (`--fail-on-warn`, no diff), Ruff, TypeScript, production build | PASS |
| CI | **NOT RUN**: nothing is pushed |
| Earlier runs, for the record | **Desktop run 1:** 3 failed. The new open-list test used key hooks 381/382 on a 300-hook board, and the valet it left mid-registration broke two later tests. **Run 2:** that test expected the empty "no task" card while the valet still held a registration (the app was right). Both were test errors. A full run before the review fixes: 44 passed, 0 failed, 14 skipped. |

## Fixed after the final review (tests first)
- **Registration hand-over:** a supervisor can hand a registration to a valet who is bringing a car back, but not to
  one already registering. The team picker follows the same rule.
- **"Car ready" failures:** a failed `guest.car_ready` raises the supervisor's message issue, as the old ready message
  did. A valet's own correction closes an open issue.
- **Template inventory:** `guest_car_ready` is listed for Meta approval.
- **Screens:** the new valet screens (two jobs, corrections, Start over) are captured at 360/390 px in both languages,
  with the overflow check.

## Screenshots
[screens/](screens/) at 360/390/768/1024 px, in Arabic and English:
- `*-valet-list.png`, the open list, replaces `*-valet-offer.png` (removed; the app no longer makes automatic
  offers).
- New: `*-valet-two-jobs.png`, `*-valet-correct.png` and `*-valet-start-over.png` (phones only).
- The other screens were retaken by the same run.

## Security review (automatic, on commit)
Two findings, both on behaviour the user asked for. Each was answered in ADR-0014 ("Security trade-offs"), and V2/V3
are open in `docs/decisions-needed.md`:
- **HIGH, handover without a code:** kept as the user decided. The trade-off was stated before they chose.
- **MEDIUM, valet phone correction:** the valet path became its own explicit function, and the supervisor's function
  again starts with its role check. No extra alert, at the user's request not to over-secure.

## Not verified here
- **Real phones:** taking from the list at the same moment, the alert sound with a locked screen, how long a
  handover takes without the code. NOT RUN; see docs/staging/real-device-checklist.md items 5–9b.
- **Real WhatsApp:** delivery of `guest.car_ready` is BLOCKED until staging. The new template needs Meta approval
  with the others.
