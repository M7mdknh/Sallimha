import string

import pytest

from messaging.catalogue import BUTTONS, MESSAGES, button_title, render_text
from messaging.transport import OutboundPayload, build_cloud_request


def _fields(template: str) -> set[str]:
    return {f for _, f, _, _ in string.Formatter().parse(template) if f}


@pytest.mark.parametrize("key", sorted(MESSAGES))
def test_every_message_has_both_languages_with_same_placeholders(key):
    entry = MESSAGES[key]
    assert set(entry) == {"ar", "en"}
    assert _fields(entry["ar"]) == _fields(entry["en"])
    sample = {f: "#024" for f in _fields(entry["ar"])}
    assert render_text(key, "ar", sample) and render_text(key, "en", sample)


@pytest.mark.parametrize("key", sorted(BUTTONS))
def test_button_titles_fit_whatsapp_limit(key):
    for lang in ("ar", "en"):
        assert len(button_title(key, lang, {"ticket": "#1024", "incident": "#1024", "place": "Main hall",
                                       "title": "8:00 م"})) <= 20


def _payload(mode, buttons):
    return OutboundPayload(outbox_id=1, to_phone="+966501234567", mode=mode, template="guest.parked", language="ar",
                           text="body", params={"ticket": "#024"}, buttons=buttons)


def test_cloud_session_request_uses_interactive_reply_buttons():
    body = build_cloud_request(_payload("session", [("v1:a", "قبول"), ("v1:b", "اعتذار")]))
    assert body["to"] == "966501234567" and body["type"] == "interactive"
    buttons = body["interactive"]["action"]["buttons"]
    assert [b["reply"]["id"] for b in buttons] == ["v1:a", "v1:b"]


def test_cloud_template_request_carries_quick_reply_payloads():
    body = build_cloud_request(_payload("template", [("v1:a", "قبول")]))
    components = body["template"]["components"]
    quick = [c for c in components if c["type"] == "button"]
    assert quick == [{"type": "button", "sub_type": "quick_reply", "index": "0",
                      "parameters": [{"type": "payload", "payload": "v1:a"}]}]
    assert body["template"]["language"] == {"code": "ar"}


def test_more_than_three_options_go_as_a_list_message():
    """ADR-0020: WhatsApp allows three reply buttons; a longer menu is an interactive list (≤10 rows, titles ≤24)."""
    options = [(f"desk:o:{i}", f"Option {i} with a rather long title") for i in range(4)]
    body = build_cloud_request(_payload("session", options))
    interactive = body["interactive"]
    assert interactive["type"] == "list" and interactive["action"]["button"] == "الخيارات"
    rows = interactive["action"]["sections"][0]["rows"]
    assert [r["id"] for r in rows] == [p for p, _t in options]
    assert all(len(r["title"]) <= 24 for r in rows)


def test_cloud_plain_text_without_buttons():
    assert build_cloud_request(_payload("session", []))["type"] == "text"


DOC = __import__("pathlib").Path(__file__).resolve().parents[4] / "docs" / "staging" / "whatsapp-onboarding.md"


def _documented_variables() -> dict[str, tuple[str, ...]]:
    """The template inventory the owner submits to Meta: `{{1}}, {{2}}…` are the variables in the order listed."""
    rows = {}
    for line in DOC.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 4 and cells[0].startswith(("`guest_", "`valet_", "`booking_")):
            names = cells[2]
            rows[cells[0].strip("`").replace("_", ".", 1)] = () if names == "—" else tuple(
                n.strip() for n in names.split(","))
    return rows


def test_the_code_sends_template_variables_in_the_documented_order():
    from messaging.catalogue import TEMPLATE_PARAMS

    documented = _documented_variables()
    assert documented, "the template inventory table was not found in the onboarding guide"
    assert TEMPLATE_PARAMS == documented
    for name, variables in TEMPLATE_PARAMS.items():
        for language in ("ar", "en"):
            assert _fields(MESSAGES[name][language]) == set(variables), (name, language)


@pytest.mark.django_db
def test_template_variables_keep_their_order_after_the_database_round_trip():
    """B05-03: params are stored as jsonb, which returns keys shortest first ({"ticket", "venue"} comes back as venue,
    ticket). The Cloud request must follow the template's declared order, not the stored key order."""
    from django.utils import timezone

    from messaging.models import MessageOutbox
    from messaging.outbox import enqueue, render

    enqueue("guest.ticket", to_phone="+966501234567", template="guest.ticket",
            params={"ticket": "#012", "venue": "Main Hall"}, dedupe_key="order-test", language="ar")
    row = MessageOutbox.objects.get(dedupe_key="order-test")
    assert list(row.params) == ["venue", "ticket"]  # what PostgreSQL actually returns
    payload = render(row, timezone.now())
    assert payload.mode == "template"  # first message: no customer service window
    body = build_cloud_request(payload)["template"]["components"][0]
    assert [p["text"] for p in body["parameters"]] == ["\u2066#012\u2069", "Main Hall"]  # ticket isolated (AT-38)


def test_a_template_without_a_declared_order_is_never_sent_with_guessed_variables():
    from messaging.transport import PermanentSendError

    with pytest.raises(PermanentSendError, match="no declared variable order"):
        build_cloud_request(OutboundPayload(outbox_id=1, to_phone="+966501234567", mode="template",
                                            template="valet.offer", language="ar", text="body",
                                            params={"ticket": "#024"}, buttons=[]))


def test_a_missing_template_variable_is_refused_not_sent_blank():
    from messaging.transport import PermanentSendError

    with pytest.raises(PermanentSendError, match="venue"):
        build_cloud_request(OutboundPayload(outbox_id=1, to_phone="+966501234567", mode="template",
                                            template="guest.ticket", language="ar", text="body",
                                            params={"ticket": "#024"}, buttons=[]))


def test_template_variables_are_numbered_in_the_order_they_appear_in_the_copy():
    """{{1}} is the first variable a reader meets, in both languages (B11-25)."""
    from messaging.catalogue import TEMPLATE_PARAMS

    for name, variables in TEMPLATE_PARAMS.items():
        for language in ("ar", "en"):
            text = MESSAGES[name][language]
            in_copy = sorted(variables, key=lambda v: text.index("{" + v + "}"))
            assert tuple(in_copy) == variables, (name, language)


ISOLATE = "⁦", "⁩"  # LEFT-TO-RIGHT ISOLATE ... POP DIRECTIONAL ISOLATE


@pytest.mark.parametrize("key", sorted(k for k in MESSAGES if k.startswith("guest.")))
def test_guest_messages_promise_no_time(key):
    """AT-38: no estimated time of arrival in any guest message, in either language."""
    import re

    for language in ("ar", "en"):
        text = MESSAGES[key][language]
        assert not re.search(r"\\d+\\s*(دقيقة|دقائق|min|minute)|ETA|خلال \\d", text), (key, language)


@pytest.mark.django_db
def test_identifiers_in_guest_messages_are_isolated_left_to_right():
    """AT-38 / R-19: a ticket number or code inside Arabic text is shown as written, never reordered by the
    surrounding right-to-left text, both in free-form messages and in template parameters."""
    from django.utils import timezone

    from messaging.outbox import enqueue, render

    enqueue("guest.ticket", to_phone="+966501234567", template="guest.ticket",
            params={"ticket": "#012", "venue": "قاعة العرض"}, dedupe_key="bidi", language="ar")
    from messaging.models import MessageOutbox

    payload = render(MessageOutbox.objects.get(dedupe_key="bidi"), timezone.now())
    assert f"{ISOLATE[0]}#012{ISOLATE[1]}" in payload.text
    assert payload.params["ticket"] == f"{ISOLATE[0]}#012{ISOLATE[1]}"
    assert payload.params["venue"] == "قاعة العرض"  # words are left as they are


def test_templates_with_an_image_header_are_documented():
    from messaging.catalogue import TEMPLATE_IMAGE_HEADER, TEMPLATE_PARAMS

    assert TEMPLATE_IMAGE_HEADER == {"guest.parked_photo"}
    rows = {line.split("|")[1].strip().strip("`"): line for line in DOC.read_text(encoding="utf-8").splitlines()
            if line.startswith("| `guest_")}
    for name in TEMPLATE_IMAGE_HEADER:
        assert name in TEMPLATE_PARAMS
        assert "image header" in rows[name.replace(".", "_")]


def test_the_ticket_says_the_car_is_being_parked_and_the_parked_message_offers_the_button():
    assert "استلمنا مركبتك" in MESSAGES["guest.ticket"]["ar"]
    assert "received your car" in MESSAGES["guest.ticket"]["en"]
    for name in ("guest.parked", "guest.parked_photo"):
        assert MESSAGES[name]["ar"].startswith("تم ركن مركبتك") and "اطلب سيارتي" in MESSAGES[name]["ar"]
        assert "Request my car" in MESSAGES[name]["en"]
    rows = {line.split("|")[1].strip().strip("`"): line for line in DOC.read_text(encoding="utf-8").splitlines()
            if line.startswith("| `guest_")}
    assert rows["guest_parked"].rstrip(" |").endswith("Request my car")
    assert rows["guest_parked_photo"].rstrip(" |").endswith("Request my car")


@pytest.mark.parametrize("kind", ["guest.ticket", "guest.parked_photo", "guest.parked", "guest.accepted",
                                  "guest.car_ready", "guest.delivered", "guest.withdrawn", "guest.cancelled"])
def test_customer_templates_are_one_per_language_arabic_under_ar(kind):
    """As submitted in WhatsApp Manager (2026-12-16): `guest_delivered` is English, `guest_delivered_ar` Arabic."""
    from messaging.catalogue import template_name

    base = kind.replace(".", "_")
    renamed = {("guest.ticket", "ar"): "guest_ticket2_ar", ("guest.parked", "ar"): "guest_parked2_ar",
               ("guest.parked_photo", "en"): "guest_parked_photo2"}  # resubmitted under new names
    assert (template_name(kind, "en"), template_name(kind, "ar")) == (
        renamed.get((kind, "en"), base), renamed.get((kind, "ar"), f"{base}_ar"))
    params = {"ticket": "#012", "venue": "Hall A", "pickup_point": "Gate 1"}
    body = build_cloud_request(OutboundPayload(outbox_id=1, to_phone="+966501234567", mode="template", template=kind,
                                               language="ar", text="", params=params, buttons=[]))
    assert body["template"]["name"] == renamed.get((kind, "ar"), f"{base}_ar")
    assert body["template"]["language"] == {"code": "ar"}
