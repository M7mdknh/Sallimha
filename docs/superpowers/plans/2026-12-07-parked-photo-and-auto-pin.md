# Parked photo message and automatic pin — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.
> Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:**
- The customer's WhatsApp messages say "we've received your car and are parking it".
- When the car is parked, they get "your car is parked" with the first drop-off photo and a **Request my car** button.
- The valet's phone pins the parking location automatically.

**Architecture:**
- **Parked message:** `complete_parking` queues the parked message with a `guest_request` button. The photo is
  referenced through a reserved `__photo_id` parameter, following the `__code_id` precedent in `outbox._resolve_params`,
  so no migration is needed.
- **Sending:** at send time, `outbox.render` reads the private photo into `OutboundPayload.image`. If the photo can't
  be read, it falls back to the text template `guest.parked`.
- **Transports:** the Cloud transport uploads the image to `/{phone-number-id}/media` and sends it as the
  template's or interactive message's image header. The fake transport stores it as `SimulatedMedia`, and the dev
  simulator shows it.
- **Automatic pin:** `LocationPicker` watches the position while the parking form is open.

**Tech stack:**
- Django 6.1 / DRF, pytest.
- React 19 / TypeScript.
- Playwright (geolocation emulation).

**Spec:** `docs/superpowers/specs/2026-12-07-parked-photo-and-auto-pin-design.md` (approved 7 Dec 2026)

## Global constraints

- **WhatsApp results:**
  - Fake transport results are SIMULATED.
  - Cloud sending is not run here; it stays BLOCKED, and the header shape is "to be confirmed on staging".
- **Photo privacy:** the photo never leaves through a public link, and nothing about it is logged.
- **Parked never waits** for a position. The server's pin rules (ADR-0013: gps ≤ 150 m with accuracy, or a placed
  pin) are unchanged.
- **Message limits:**
  - Button titles ≤ 20 characters.
  - Both languages carry the same placeholders.
  - The `TEMPLATE_PARAMS` table matches the onboarding inventory (contract test).
- **Copy:** Arabic first, plain wording. The Arabic parked text keeps the prefix "تم ركن مركبتك".
- **Git:**
  - Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
  - Use explicit `git add` paths.
  - Never commit `.claude/`, `skills-lock.json` or `docs/evidence/screens`.

## Review focus

1. **Photo deleted or unreadable before the send** (retention, or a storage error): the message still goes out as text
   with the button. It is not dead-lettered. Tested in Task 2.
2. **Customer inside the 24-hour window** (session mode): the image goes as the interactive message's header with the
   button. It is not silently dropped. Tested in Task 3.
3. **Ticket corrected after parking** (the binding is revoked and a new one created): the parked message's button token
   belongs to the binding it was sent to. The existing token rules apply. Tested in Task 2 (the token is bound to the
   active binding).
4. **Valet denies location, or no fix arrives:** **Parked** submits with no pin. Tested in Task 4.
5. **Valet places the pin by hand, then a GPS update arrives:** the placed pin stays. Tested in Task 4.

---

### Task 1: Wording, templates and inventory

**Files:**
- `services/api/messaging/catalogue.py`
- `docs/staging/whatsapp-onboarding.md` (section C)
- `docs/04_WhatsApp_and_Messages.md`
- `tests/e2e/operations.spec.ts:174`
- test: `services/api/tests/messaging/test_catalogue_contract.py`

**Interfaces (produces):**
- `MESSAGES["guest.parked_photo"]` with `{ticket}`.
- `TEMPLATE_PARAMS["guest.parked_photo"] == ("ticket",)`.
- `TEMPLATE_IMAGE_HEADER: frozenset[str] = {"guest.parked_photo"}`.

- [ ] Test `test_templates_with_an_image_header_are_documented`: every name in `TEMPLATE_IMAGE_HEADER` is in
  `TEMPLATE_PARAMS`, and its onboarding row mentions "image header".
- [ ] Test `test_ticket_message_says_the_car_is_being_parked`:
  - Arabic contains "استلمنا مركبتك"; English contains "received your car".
  - Both parked texts contain "Request my car" / "اطلب سيارتي".
- [ ] Run both and watch them fail. Add the copy, the template and the inventory rows (the 4-column table:
  recipient cell "Guest; image header: the car's first drop-off photo"). Update docs/04. Change the e2e negative regex
  to the new first-message wording. Run green.

### Task 2: Parking queues the photo message; render attaches the image

**Files:**
- `services/api/ops/services/intake.py` (`complete_parking`)
- `services/api/messaging/outbox.py` (`_resolve_params`, `render`)
- `services/api/messaging/transport.py` (`OutboundPayload`)
- `services/api/ops/services/relevance.py`
- tests: `services/api/tests/ops/test_intake.py` and `services/api/tests/messaging/test_parked_photo.py` (new)

**Interfaces:**
- `OutboundPayload.image: bytes | None = None` and `image_type: str = ""`.
- Queued row: kind `guest.parked`; template `guest.parked_photo` when an intake photo exists, otherwise `guest.parked`.
  Params `{"ticket": "#NNN", "__photo_id": <Media.pk>}`. Buttons `[(token, "request_car")]`.
- `render()` → for `__photo_id`, reads `media.read_private(storage_key)`. On a missing, deleted or unreadable photo it
  uses template `guest.parked` and `image=None`.

- [ ] Tests:
  - **Parked with photos** queues `guest.parked_photo` with the first intake photo's id (lowest id, not deleted) and a
    `request_car` button whose token resolves to purpose `guest_request` for the active binding.
  - **Tapping that button** through `guest.handle` creates a retrieval request.
  - **Parked with a photos exception and no photo** queues `guest.parked` with the button.
  - **`render`** returns `image` bytes, `image_type="image/jpeg"`, and text from `guest.parked_photo`.
  - **`render` after the photo's `deleted_at` is set** returns template `guest.parked`, `image is None`, with the
    button still present.
- [ ] Watch them fail, implement, then run them plus `tests/ops/test_intake.py`, `tests/messaging`, and
  `tests/recovery`.

### Task 3: Transports carry the image

**Files:**
- `services/api/messaging/transport.py`
- `services/api/messaging/simulator_api.py`
- `services/api/console/serializers.py` (`SimMessage.photo_url`)
- `services/api/console/urls.py` (`dev/sim/media/<media_id>`)
- `apps/web/src/dev/Simulator.tsx`
- `contracts/openapi.yaml` and `apps/web/src/api/schema.ts` (`make contract`)
- test: `services/api/tests/messaging/test_parked_photo.py`

**Interfaces:**
- `build_cloud_request(payload, template_name=None, media_id: str | None = None)`. With `media_id`:
  - template mode prepends `{"type":"header","parameters":[{"type":"image","image":{"id":media_id}}]}`;
  - session mode, with buttons, adds the interactive `"header": {"type":"image","image":{"id":media_id}}`;
  - session mode, without buttons, sends `type:image` with `caption` = text.
- `CloudApiTransport.upload_media(data: bytes, content_type: str) -> str` posts multipart to
  `https://graph.facebook.com/{v}/{phone_number_id}/media` with the fields `messaging_product=whatsapp`, `type` and
  `file`. Errors are classified like sends; an unknown outcome on upload counts as transient, since an upload is not a
  message.
- `FakeTransport.send` with an image stores `SimulatedMedia` and sets `SimulatedMessage.media_id`.

- [ ] Tests (no network):
  - template body with a header;
  - session interactive with a header;
  - session without buttons → image with caption;
  - `upload_media` builds a multipart request with the three fields (urlopen patched) and returns the id;
  - a Cloud send with an image calls upload then messages with that id;
  - the fake transport records the image and the simulator messages API returns `photo_url`;
  - the dev media endpoint returns the bytes, and returns 404 when the simulator is off.
- [ ] Implement. Run `make contract`, and show the photo (`<img>`, alt text "car photo") in the simulator bubble.
  Run green.

### Task 4: Automatic pin

**Files:**
- `apps/web/src/valet/Location.tsx`
- `apps/web/src/strings*.ts` (if a new string is needed)
- `docs/adr/0016-automatic-parking-pin.md`
- test: `tests/e2e/auto-pin.spec.ts` (new)

**Behaviour:**
- `useCurrentPosition` gains `watch()` / `stop()` (`navigator.geolocation.watchPosition`, high accuracy).
- `LocationPicker` starts watching on mount (when it's a secure context and geolocation exists) and clears the watch on
  unmount.
- Each good or approximate fix replaces the pin while `auto` is true.
- Placing the pin on the map or tapping **Clear** sets `auto=false`. **Locate again** sets `auto=true` and locates.

- [ ] E2E, desktop project, phone viewport:
  - With geolocation granted at 24.7136, 46.6753 and accuracy 10, a valet registers and parks **without tapping Use my
    location**. The pin block shows `data-pin="gps"` before submit. The supervisor ticket panel or the API place has a
    pin with source `gps`.
  - With permission not granted, the valet parks; the pin block shows `none` and parking completes.
  - After placing the pin manually (Clear, then nothing), a new emulated position does not re-pin until Locate again.
    Kept light: Clear then `setGeolocation` → still `none`.
- [ ] Watch the first one fail on the current code, implement, run green. Write ADR-0016. Run the existing location
  tests.

### Task 5: Verification and records

- [ ] Run:
  - the backend suite;
  - lint (ruff, eslint, tsc);
  - `make contract` (no diff);
  - `make deadcode`;
  - the full Playwright suite.
- [ ] Update `docs/engineering-review/progress.md` with a short entry for this feature. Real WhatsApp checks are
  BLOCKED, with the new template added to the staging checklist (`docs/staging/whatsapp-onboarding.md`: photo header
  shown and button opens the window).
- [ ] Commit per task with explicit paths.
