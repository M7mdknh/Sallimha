"""WhatsApp transport adapter. Business code never sees provider payloads.

FakeTransport (local simulator) results are SIMULATED. CloudApiTransport builds requests in the
documented Cloud API shapes (docs/11) but has NOT been run against a real provider: BLOCKED
until a staging sender, token and approved templates exist.
"""

import json
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field

from django.conf import settings


@dataclass(frozen=True)
class OutboundPayload:
    outbox_id: int
    to_phone: str
    mode: str  # session | template
    template: str
    language: str
    text: str
    params: dict = field(default_factory=dict)
    buttons: list[tuple[str, str]] = field(default_factory=list)  # (payload, title)
    image: bytes | None = None  # the image header of a photo template (ADR-0016); read from private storage at send
    image_type: str = ""
    descriptions: list[str] = field(default_factory=list)  # list rows' second lines, parallel to `buttons`
    # A special interactive message (ADR-0020 amendment): {"kind": "list"} forces a list even for ≤3 options,
    # {"kind": "location"} asks for the customer's location, {"kind": "flow", ...} opens a WhatsApp Flow form.
    ui: dict = field(default_factory=dict)


@dataclass(frozen=True)
class SendResult:
    provider_message_id: str


class TransientSendError(Exception):
    pass


class SessionWindowClosed(TransientSendError):
    """Meta refused a free-form message because the customer's 24-hour window has closed (Graph code 131047)."""


SEND_TIMEOUT_S = 10  # one Cloud API call; the outbox lease and send budget are sized from it


class PermanentSendError(Exception):
    pass


class UnknownSendOutcome(Exception):
    """The provider may have accepted the message; never assume either way."""


class FakeTransport:
    name = "fake"

    def send(self, payload: OutboundPayload) -> SendResult:
        from messaging.models import SimulatedMessage, SimulatorControl

        if SimulatorControl.outage_active():
            raise TransientSendError("simulated provider outage")
        injected = SimulatorControl.take()
        if injected == "transient":
            raise TransientSendError("simulated transient failure")
        if injected == "permanent":
            raise PermanentSendError("simulated permanent failure")
        message_id = f"wamid.SIM.{uuid.uuid4().hex}"
        media_id = ""
        if payload.image:  # the simulated provider keeps the photo it was given, as Meta keeps an uploaded one
            from messaging.models import SimulatedMedia

            media_id = f"SIMMEDIA.{uuid.uuid4().hex}"
            SimulatedMedia.objects.create(media_id=media_id, content=payload.image, content_type=payload.image_type)
        kind, buttons = payload.ui.get("kind"), [list(b) for b in payload.buttons]
        if kind == "flow":  # the simulator shows the form's button; tapping it sends a sample completed form
            buttons = [[f"__flow__:{payload.ui['token']}", payload.ui["cta"]]]
        elif kind == "location":
            buttons = [["__location__", payload.ui.get("cta", "")]]
        SimulatedMessage.objects.create(
            direction="out", phone=payload.to_phone, kind=payload.mode, body=payload.text,
            buttons=buttons, provider_message_id=message_id, outbox_id=payload.outbox_id, media_id=media_id,
        )
        if injected == "unknown":
            raise UnknownSendOutcome("simulated lost response after provider acceptance")
        return SendResult(provider_message_id=message_id)

    def fetch_media(self, media_id: str) -> tuple[bytes, str]:
        from messaging.models import SimulatedMedia

        media = SimulatedMedia.objects.filter(media_id=media_id).first()
        if media is None:
            raise PermanentSendError("unknown simulated media")
        return bytes(media.content), media.content_type


# Graph error codes (Meta's Cloud API error-code reference, read 2026-11-21; to be confirmed on staging):
# temporary or "retry later" (throttling, overload, unknown); token or permission problems an operator must fix;
# 131047: more than 24 hours since the customer last wrote, so a template must be sent instead.
GRAPH_TRANSIENT = {2, 4, 80007, 130429, 131000, 131016, 131056}
GRAPH_CONFIGURATION = {0, 3, 10, 190, *range(200, 300)}
GRAPH_WINDOW_CLOSED = 131047


def _graph_codes(exc: urllib.error.HTTPError) -> tuple[int | None, int | None]:
    """The Graph `error.code` and `error_subcode` from a refusal (bounded read); never the message text, which can
    contain the customer's number."""
    try:
        error = json.loads(exc.read(4096) or b"{}").get("error") or {}
        return error.get("code"), error.get("error_subcode")
    except Exception:  # noqa: BLE001 - an unreadable body is classed by its HTTP status alone
        return None, None


def classify_refusal(exc: urllib.error.HTTPError) -> Exception:
    """Every 4xx used to be permanent, so an expired token or a throttling response killed every queued message
    (B05-08). Token and permission problems now keep messages queued for the retry window while an operator fixes the
    configuration (Operations shows WhatsApp as failing)."""
    code, subcode = _graph_codes(exc)
    label = f"http {exc.code}" + (f" code {code}" if code is not None else "") + (f"/{subcode}" if subcode else "")
    if code == GRAPH_WINDOW_CLOSED:
        return SessionWindowClosed(label)
    if exc.code == 429 or exc.code >= 500 or code in GRAPH_TRANSIENT:
        return TransientSendError(label)
    if code in GRAPH_CONFIGURATION or exc.code in (401, 403):
        return TransientSendError(f"{label} (token or permission: fix the WhatsApp configuration)")
    return PermanentSendError(label)


def build_cloud_request(payload: OutboundPayload, template_name: str | None = None,
                        media_id: str | None = None) -> dict:
    """Cloud API request body (shapes per docs/11). Interactive replies: ≤3 buttons, titles ≤20 chars.

    `media_id` is the photo uploaded for this send (ADR-0016), never a public link. The interactive image header is
    Meta's documented shape (reply-buttons reference, read 2026-12-07); the template header parameter follows the
    messages reference ("either id or link") and is to be confirmed on staging."""
    base = {"messaging_product": "whatsapp", "recipient_type": "individual", "to": payload.to_phone.lstrip("+")}
    if payload.mode == "template":
        from messaging.catalogue import TEMPLATE_PARAMS
        from messaging.catalogue import template_name as approved_name

        order = TEMPLATE_PARAMS.get(payload.template)
        if order is None:
            raise PermanentSendError(f"{payload.template}: no declared variable order for an approved template")
        missing = [name for name in order if name not in payload.params]
        if missing:
            raise PermanentSendError(f"{payload.template}: missing template variables {', '.join(missing)}")
        components = [{"type": "header", "parameters": [{"type": "image", "image": {"id": media_id}}]}] \
            if media_id else []
        components += [{"type": "body", "parameters": [{"type": "text", "text": str(payload.params[name])}
                                                       for name in order]}] if order else []
        components += [
            {"type": "button", "sub_type": "quick_reply", "index": str(i),
             "parameters": [{"type": "payload", "payload": button_payload}]}
            for i, (button_payload, _title) in enumerate(payload.buttons)
        ]
        if payload.ui.get("kind") == "flow":
            # A template approved with a Flow button (guest_delivered's rating form, 2026-12-16): its token rides on
            # the button (Meta's template "flow" button parameter; to be confirmed on a real phone).
            components.append({"type": "button", "sub_type": "flow", "index": str(len(payload.buttons)),
                               "parameters": [{"type": "action", "action": {"flow_token": payload.ui["token"]}}]})
        return base | {"type": "template", "template": {
            "name": template_name or approved_name(payload.template, payload.language),
            "language": {"code": payload.language}, "components": components}}
    kind = payload.ui.get("kind")
    if kind == "url":
        # A link button (ADR-0028), Meta's interactive call-to-action URL message. In a template the link is fixed in
        # the approved template's URL button, so nothing is sent for it there.
        return base | {"type": "interactive", "interactive": {
            "type": "cta_url", "body": {"text": payload.text},
            "action": {"name": "cta_url", "parameters": {"display_text": payload.ui["cta"][:20],
                                                         "url": payload.ui["url"]}}}}
    if kind == "location":
        # Meta location request messages (read 2026-12-11): body text and the one "Send location" button.
        return base | {"type": "interactive", "interactive": {
            "type": "location_request_message", "body": {"text": payload.text}, "action": {"name": "send_location"}}}
    if kind == "flow":
        # Meta "sending a Flow" (read 2026-12-11): a session message; `data` must be a non-empty JSON object string.
        action_payload = {"screen": payload.ui["screen"]}
        if payload.ui.get("data"):
            action_payload["data"] = json.dumps(payload.ui["data"], ensure_ascii=False)
        return base | {"type": "interactive", "interactive": {
            "type": "flow", "body": {"text": payload.text},
            "action": {"name": "flow", "parameters": {
                "flow_message_version": "3", "flow_id": payload.ui["flow_id"], "flow_token": payload.ui["token"],
                "flow_cta": payload.ui["cta"][:30], "flow_action": "navigate",
                "flow_action_payload": action_payload}}}}
    if len(payload.buttons) > 3 or kind == "list":
        # A menu (ADR-0020): an interactive list, ≤10 rows, row titles ≤24 and descriptions ≤72 characters, the open
        # button ≤20 characters.
        from messaging.catalogue import LIST_BUTTON

        rows = []
        for i, (p, t) in enumerate(payload.buttons[:10]):
            description = payload.descriptions[i] if i < len(payload.descriptions) else ""
            rows.append({"id": p, "title": t[:24], **({"description": description[:72]} if description else {})})
        return base | {"type": "interactive", "interactive": {
            "type": "list", "body": {"text": payload.text},
            "action": {"button": LIST_BUTTON.get(payload.language, LIST_BUTTON["ar"]), "sections": [{"rows": rows}]}}}
    if payload.buttons:
        header = {"header": {"type": "image", "image": {"id": media_id}}} if media_id else {}
        return base | {"type": "interactive", "interactive": {
            "type": "button", **header, "body": {"text": payload.text},
            "action": {"buttons": [{"type": "reply", "reply": {"id": p, "title": t[:20]}}
                                   for p, t in payload.buttons[:3]]}}}
    if media_id:
        return base | {"type": "image", "image": {"id": media_id, "caption": payload.text}}
    return base | {"type": "text", "text": {"body": payload.text}}


def _multipart(fields: dict[str, str], file_name: str, data: bytes, content_type: str) -> tuple[bytes, str]:
    boundary = f"sallimha-{uuid.uuid4().hex}"
    parts = [f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
             for name, value in fields.items()]
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{file_name}"\r\n'
                 f"Content-Type: {content_type}\r\n\r\n".encode() + data + b"\r\n")
    return b"".join(parts) + f"--{boundary}--\r\n".encode(), f"multipart/form-data; boundary={boundary}"


class CloudApiTransport:
    name = "cloud"
    graph_version = "v24.0"

    def upload_media(self, data: bytes, content_type: str) -> str:
        """Uploads a photo privately to Meta (POST /{phone-number-id}/media; kept there 30 days) and returns its id.
        An upload is not a message: any failure, including an unknown outcome, is safe to retry."""
        url = f"https://graph.facebook.com/{self.graph_version}/{settings.WHATSAPP_PHONE_NUMBER_ID}/media"
        extension = "png" if content_type == "image/png" else "jpg"
        body, form_type = _multipart({"messaging_product": "whatsapp", "type": content_type}, f"car.{extension}", data,
                                     content_type)
        request = urllib.request.Request(  # noqa: S310 — fixed https Graph API host
            url, data=body, method="POST",
            headers={"Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}", "Content-Type": form_type},
        )
        try:
            with urllib.request.urlopen(request, timeout=SEND_TIMEOUT_S) as response:  # noqa: S310
                return str(json.loads(response.read())["id"])
        except urllib.error.HTTPError as exc:
            raise classify_refusal(exc) from exc
        except Exception as exc:  # noqa: BLE001 - timeout, network or unreadable answer: no message was sent
            raise TransientSendError("media upload did not complete") from exc

    def send(self, payload: OutboundPayload) -> SendResult:
        if not (settings.WHATSAPP_ACCESS_TOKEN and settings.WHATSAPP_PHONE_NUMBER_ID):
            raise PermanentSendError("WhatsApp Cloud API is not configured")
        # A photo send is two calls of at most SEND_TIMEOUT_S each, well inside the outbox lease (60 s).
        media_id = self.upload_media(payload.image, payload.image_type) if payload.image else None
        url = f"https://graph.facebook.com/{self.graph_version}/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
        request = urllib.request.Request(  # noqa: S310 — fixed https Graph API host
            url, data=json.dumps(build_cloud_request(payload, media_id=media_id)).encode(), method="POST",
            headers={"Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}", "Content-Type": "application/json"},
        )
        try:
            response = urllib.request.urlopen(request, timeout=SEND_TIMEOUT_S)  # noqa: S310
        except urllib.error.HTTPError as exc:
            raise classify_refusal(exc) from exc
        except TimeoutError as exc:
            raise UnknownSendOutcome("timeout after request") from exc
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, ConnectionRefusedError | OSError) and not isinstance(exc.reason, TimeoutError):
                raise TransientSendError("network: request not delivered") from exc
            raise UnknownSendOutcome("network error after request") from exc
        # The request reached the provider: any failure from here on has an unknown outcome.
        try:
            with response:
                body = json.loads(response.read())
            return SendResult(provider_message_id=body["messages"][0]["id"])
        except Exception as exc:  # noqa: BLE001
            raise UnknownSendOutcome("unreadable provider response") from exc

    def fetch_media(self, media_id: str) -> tuple[bytes, str]:
        raise PermanentSendError("Cloud media download not implemented until staging (BLOCKED)")


def get_transport():
    return FakeTransport() if settings.WHATSAPP_TRANSPORT == "fake" else CloudApiTransport()
