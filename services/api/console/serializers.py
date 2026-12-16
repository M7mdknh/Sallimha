"""Console API contract. Every endpoint validates input and shapes output with these serializers; the
OpenAPI document (contracts/openapi.yaml) and the web app's TypeScript types are generated from them."""

from rest_framework import serializers

from ops.models import Role
from ops.services.vehicles import COLOURS

ROLES = Role.values
TICKET_STATES = ["RECEIVED", "PARKED", "RETRIEVING", "READY", "DELIVERED", "CANCELLED", "UNCLAIMED"]
REQUEST_STATES = ["WAITING_FOR_PARKING", "QUEUED", "OFFERED", "ACCEPTED", "COMPLETED", "WITHDRAWN"]
CONTACT_STATES = ["UNCONFIRMED", "CONFIRMED_IN_PERSON", "CORRECTION_REQUIRED", "ASSISTED_FALLBACK"]
LANGUAGES = ["ar", "en"]
HANDOVER_METHODS = ["in_person_check", "known_guest", "other"]
RELEASE_METHODS = ["collected_verified", "moved_to_storage", "other"]
EVENT_STATUSES = ["OPEN", "CLOSED"]
TEAM_STATUSES = ["available", "busy", "unavailable"]
WORK_STATUSES = ["available", "busy", "unavailable", "left"]  # who worked in a project, those who left included
INCIDENT_STATUSES = ["OPEN", "IN_REVIEW", "RESOLVED"]
CARRYOVER_STATUSES = ["PROPOSED", "APPROVED", "RELEASED"]
WHATSAPP_STATUSES = ["simulated", "configured", "not_configured", "degraded"]
OUTBOX_ATTENTION_STATUSES = ["DEAD", "DELIVERY_UNKNOWN"]


# --- shared ---------------------------------------------------------------------------------------

class ErrorResponse(serializers.Serializer):
    code = serializers.CharField(help_text="Stable refusal code for the UI (e.g. confirmation_required)")
    fields = serializers.DictField(child=serializers.ListField(child=serializers.CharField()), required=False)


class OkResponse(serializers.Serializer):
    ok = serializers.BooleanField()


class IdResponse(serializers.Serializer):
    id = serializers.IntegerField()


# --- auth -----------------------------------------------------------------------------------------

class CsrfResponse(serializers.Serializer):
    csrfToken = serializers.CharField()  # noqa: N815 — wire name


class LoginRequest(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=512, trim_whitespace=False)


class LoginResponse(serializers.Serializer):
    ok = serializers.BooleanField()
    role = serializers.ChoiceField(choices=ROLES, required=False)


class MeResponse(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    role = serializers.ChoiceField(choices=ROLES)
    language = serializers.CharField()
    simulator = serializers.BooleanField(help_text="True only in local/test builds; the UI hides it otherwise")


# --- events and live view -------------------------------------------------------------------------

class ProjectCounts(serializers.Serializer):
    parked = serializers.IntegerField(help_text="Cars parked, waiting for their owner")
    waiting = serializers.IntegerField(help_text="Requests not yet ready (queued, offered or being brought)")
    incidents = serializers.IntegerField(help_text="Open incidents")


class EventSummary(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    venue = serializers.CharField()
    venue_id = serializers.IntegerField(help_text="The project's place (ADR-0019)")
    status = serializers.ChoiceField(choices=EVENT_STATUSES)
    starts_at = serializers.DateTimeField()
    time_zone = serializers.CharField(help_text="The venue's IANA time zone; console times are shown in it")
    counts = ProjectCounts(allow_null=True, help_text="Live counts for an open project; null once closed")
    maps_url = serializers.CharField(allow_null=True, help_text="The place's Google Maps link; null while not set")
    archived = serializers.BooleanField(help_text="Archived (ADR-0024): listed only when asked for, read-only")


class EventBrief(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    status = serializers.ChoiceField(choices=EVENT_STATUSES)
    venue = serializers.CharField()
    time_zone = serializers.CharField()
    maps_url = serializers.CharField(allow_null=True, help_text="The place's Google Maps link; null while not set")


class Health(serializers.Serializer):
    worker = serializers.ChoiceField(choices=["ok", "failing", "stale", "missing", "unknown"])
    whatsapp = serializers.ChoiceField(choices=WHATSAPP_STATUSES)


class AttentionItem(serializers.Serializer):
    id = serializers.IntegerField()
    kind = serializers.CharField()
    severity = serializers.ChoiceField(choices=["warning", "critical"])
    created_at = serializers.DateTimeField()
    ticket = serializers.CharField(allow_null=True)
    ticket_id = serializers.IntegerField(allow_null=True)


class LiveRequest(serializers.Serializer):
    request_id = serializers.IntegerField()
    ticket_id = serializers.IntegerField()
    ticket = serializers.CharField()
    vehicle = serializers.CharField()
    plate = serializers.CharField(allow_blank=True, help_text="As entered (ADR-0013)")
    description = serializers.CharField(allow_blank=True)
    state = serializers.ChoiceField(choices=REQUEST_STATES)
    ticket_state = serializers.ChoiceField(choices=TICKET_STATES)
    requested_at = serializers.DateTimeField()
    elapsed_s = serializers.IntegerField()
    assignee = serializers.CharField(allow_null=True)
    location = serializers.CharField(allow_blank=True)
    hook = serializers.IntegerField(allow_null=True)
    failed_offers = serializers.IntegerField()


class LiveWaitingCar(serializers.Serializer):
    """ADR-0031: a car the supervisor took in that no valet holds yet (an offered one shows to whom)."""
    ticket_id = serializers.IntegerField()
    ticket = serializers.CharField()
    vehicle = serializers.CharField()
    since = serializers.DateTimeField()
    elapsed_s = serializers.IntegerField()
    registered_by = serializers.CharField(allow_blank=True)
    offered_to = serializers.CharField(allow_null=True)


class TeamTask(serializers.Serializer):
    type = serializers.ChoiceField(choices=["INTAKE", "RETRIEVAL", "RELOCATION"])
    ticket = serializers.CharField()
    ticket_id = serializers.IntegerField()
    status = serializers.CharField()


class TeamMember(serializers.Serializer):
    staff_id = serializers.IntegerField()
    shift_id = serializers.IntegerField()
    name = serializers.CharField()
    role = serializers.ChoiceField(choices=ROLES)
    status = serializers.ChoiceField(choices=TEAM_STATUSES)
    break_pending = serializers.BooleanField()
    task = TeamTask(allow_null=True)
    also = TeamTask(allow_null=True, help_text="A registration held with a car to bring back (ADR-0014)")
    free_for_job = serializers.BooleanField(help_text="Can be handed a car to bring back or move (ADR-0014)")
    idle_since = serializers.DateTimeField(allow_null=True)
    assisted = serializers.BooleanField(help_text="Device not working: a supervisor records their actions")
    done = serializers.IntegerField(help_text="Tasks completed in this shift")


class StaffBrief(serializers.Serializer):
    staff_id = serializers.IntegerField()
    name = serializers.CharField()
    role = serializers.ChoiceField(choices=ROLES)


class OutageBrief(serializers.Serializer):
    id = serializers.IntegerField()
    since = serializers.DateTimeField()
    declared_by = serializers.CharField()
    reason = serializers.CharField()


class LiveSnapshot(serializers.Serializer):
    event = EventBrief()
    outage = OutageBrief(allow_null=True, help_text="Declared customer WhatsApp outage")
    wait_warning_s = serializers.IntegerField(help_text="A request waiting longer is late")
    wait_critical_s = serializers.IntegerField(help_text="A request waiting longer is critical")
    generated_at = serializers.DateTimeField()
    health = Health()
    attention = AttentionItem(many=True)
    counts = serializers.DictField(child=serializers.IntegerField())
    requests = LiveRequest(many=True)
    waiting = LiveWaitingCar(many=True, help_text="Cars waiting to be parked (ADR-0031), oldest first")
    team = TeamMember(many=True)
    not_started = StaffBrief(many=True)
    addable = StaffBrief(many=True, help_text="Organisation valets not yet on this event who can start a shift")
    joinable = StaffBrief(many=True, help_text="Valets and supervisors who can be put on this project's team")


# --- tickets ---------------------------------------------------------------------------------------

class TicketRequestBrief(serializers.Serializer):
    id = serializers.IntegerField()
    state = serializers.ChoiceField(choices=REQUEST_STATES)
    requested_at = serializers.DateTimeField()


class MediaBrief(serializers.Serializer):
    id = serializers.IntegerField()
    received_at = serializers.DateTimeField()
    kind = serializers.ChoiceField(choices=["INTAKE", "INCIDENT"])


class TimelineEntry(serializers.Serializer):
    at = serializers.DateTimeField()
    action = serializers.CharField()
    actor = serializers.CharField()


class HoldBrief(serializers.Serializer):
    id = serializers.IntegerField()
    reason = serializers.CharField()
    blocks_dispatch = serializers.BooleanField()
    blocks_handover = serializers.BooleanField()
    created_at = serializers.DateTimeField()


class IncidentBrief(serializers.Serializer):
    id = serializers.IntegerField()
    category = serializers.CharField()
    status = serializers.ChoiceField(choices=INCIDENT_STATUSES)
    created_at = serializers.DateTimeField()


class MoveBrief(serializers.Serializer):
    status = serializers.ChoiceField(choices=["OFFERED", "ACCEPTED"])
    valet = serializers.CharField()


class GuestMessageOut(serializers.Serializer):
    text = serializers.CharField()
    received_at = serializers.DateTimeField()



PIN_SOURCES = ["gps", "pin"]


class PlacePin(serializers.Serializer):
    lat = serializers.FloatField()
    lng = serializers.FloatField()
    source = serializers.ChoiceField(choices=PIN_SOURCES)
    accuracy_m = serializers.FloatField(allow_null=True)
    recorded_at = serializers.DateTimeField()


class Place(serializers.Serializer):
    """Zone and spot are always there; floor and description if given; a pin only if one was confirmed."""

    zone = serializers.CharField()
    spot = serializers.CharField(allow_blank=True)
    floor = serializers.CharField(allow_blank=True)
    note = serializers.CharField(allow_blank=True)
    pin = PlacePin(allow_null=True)


class MapsConfig(serializers.Serializer):
    """The browser key is restricted to approved sites and the Maps JavaScript API (docs/staging/google-maps.md)."""

    configured = serializers.BooleanField()
    api_key = serializers.CharField(allow_blank=True)
    map_id = serializers.CharField(allow_blank=True)


MESSAGE_STATUSES = ["queued", "sent", "delivered", "read", "failed", "unknown", "not_sent"]


class GuestMessageStatus(serializers.Serializer):
    """Queued is not sent; sent is not delivered; unknown is neither (ADR-0013)."""

    status = serializers.ChoiceField(choices=MESSAGE_STATUSES)
    queued_at = serializers.DateTimeField()
    error = serializers.CharField(allow_blank=True)

class TicketDetail(serializers.Serializer):
    id = serializers.IntegerField()
    ticket = serializers.CharField()
    event_id = serializers.IntegerField()
    state = serializers.ChoiceField(choices=TICKET_STATES)
    contact_state = serializers.ChoiceField(choices=CONTACT_STATES)
    phone_masked = serializers.CharField(allow_null=True)
    vehicle = serializers.CharField()
    plate = serializers.CharField(allow_blank=True)
    location = serializers.CharField(allow_blank=True)
    hook = serializers.IntegerField(allow_null=True)
    registered_by = serializers.CharField()
    parked_by = serializers.CharField(allow_null=True)
    assignee = serializers.CharField(allow_null=True)
    parking_started = serializers.BooleanField()
    request = TicketRequestBrief(allow_null=True)
    media = MediaBrief(many=True)
    holds = HoldBrief(many=True)
    incidents = IncidentBrief(many=True)
    move = MoveBrief(allow_null=True, help_text="A supervisor-initiated relocation in progress")
    offered_to = serializers.CharField(allow_null=True, help_text="Valet the system offered the open task to")
    timeline = TimelineEntry(many=True)
    allowed_actions = serializers.ListField(child=serializers.CharField(),
                                            help_text="Exception actions the server will accept now")
    primary_action = serializers.CharField(allow_null=True, help_text="The one action to offer first, if any")
    guest_messages = GuestMessageOut(many=True, help_text="What the customer wrote on WhatsApp (stored here)")
    can_contact = serializers.BooleanField(help_text="A number exists and may be opened (audited)")
    guest_message = GuestMessageStatus(allow_null=True, help_text="The customer's ticket message, from the provider")
    place = Place(allow_null=True)


class StartShiftRequest(serializers.Serializer):
    staff_id = serializers.IntegerField()


class ShiftResponse(serializers.Serializer):
    id = serializers.IntegerField()
    staff_id = serializers.IntegerField(required=False)
    ended = serializers.BooleanField(required=False)


class AlertAckResponse(serializers.Serializer):
    id = serializers.IntegerField()
    acknowledged = serializers.BooleanField()


class ReasonRequest(serializers.Serializer):
    reason = serializers.CharField(max_length=200)


class CancelRequest(ReasonRequest):
    guest_has_vehicle_and_keys = serializers.BooleanField()


class TicketStateResponse(serializers.Serializer):
    id = serializers.IntegerField()
    state = serializers.ChoiceField(choices=TICKET_STATES)


class RequestStateResponse(serializers.Serializer):
    request_id = serializers.IntegerField()
    state = serializers.ChoiceField(choices=REQUEST_STATES)


class WithdrawWithCustodyRequest(ReasonRequest):
    zone_code = serializers.CharField(max_length=20)
    detail = serializers.CharField(max_length=80, required=False, allow_blank=True)
    hook_number = serializers.IntegerField(min_value=1)


class TransferResponse(serializers.Serializer):
    transfer_id = serializers.IntegerField()
    state = serializers.CharField(required=False)


class CustodyTransferRequest(ReasonRequest):
    to_staff_id = serializers.IntegerField()
    vehicle_location = serializers.CharField(max_length=160)
    key_location = serializers.CharField(max_length=160)


class IntakeTransferRequest(ReasonRequest):
    to_staff_id = serializers.IntegerField()


def _guest_region():
    return serializers.CharField(max_length=2, required=False, default="SA",
                                 help_text="Country the number is read in when it has no + (ISO 3166-1 alpha-2)")


class VehicleEntryFields(serializers.Serializer):
    """How the car is identified (ADR-0013). The server validates and normalises; nothing is transliterated."""

    plate_kind = serializers.ChoiceField(choices=["SAUDI", "OTHER", "NONE"])
    plate_letters = serializers.CharField(max_length=20, required=False, allow_blank=True,
                                          help_text="Saudi plate: three letters, Arabic or Latin, in reading order")
    plate_digits = serializers.CharField(max_length=10, required=False, allow_blank=True,
                                         help_text="Saudi plate: one to four digits, any digit shapes")
    plate_text = serializers.CharField(max_length=40, required=False, allow_blank=True,
                                       help_text="Other plate, as written on it")
    vehicle_description = serializers.CharField(max_length=200, required=False, allow_blank=True,
                                                help_text="Free text; only the supervisor's relayed registration")
    plate_missing_reason = serializers.CharField(max_length=200, required=False, allow_blank=True)
    # ADR-0015: the car from the catalogue (required in the valet app: a make picked or typed)
    make_id = serializers.IntegerField(required=False, allow_null=True)
    make_other = serializers.CharField(max_length=60, required=False, allow_blank=True,
                                       help_text="A make missing from the list, as typed")
    model_id = serializers.IntegerField(required=False, allow_null=True)
    model_other = serializers.CharField(max_length=80, required=False, allow_blank=True,
                                        help_text="A model missing from the list, as typed")
    colour = serializers.ChoiceField(choices=["", *COLOURS], required=False, allow_blank=True)
    display_language = serializers.ChoiceField(choices=["ar", "en"], required=False, default="ar",
                                               help_text="The valet's language, for the composed description")


class CorrectPhoneRequest(ReasonRequest):
    phone = serializers.CharField(max_length=40)
    guest_region = _guest_region()


class CorrectPhoneResponse(serializers.Serializer):
    masked = serializers.CharField()
    revision = serializers.IntegerField()


class ConfirmReceiptRequest(serializers.Serializer):
    received = serializers.BooleanField()


class ContactStateResponse(serializers.Serializer):
    id = serializers.IntegerField()
    contact_state = serializers.ChoiceField(choices=CONTACT_STATES)


class ExceptIntakeRequest(ReasonRequest):
    kind = serializers.ChoiceField(choices=["photos", "vehicle"])


# --- development simulator --------------------------------------------------------------------------

class SimPhone(serializers.Serializer):
    phone = serializers.CharField()
    label = serializers.CharField()
    role = serializers.CharField()


class SimButton(serializers.ListField):
    child = serializers.CharField()


class SimMessage(serializers.Serializer):
    id = serializers.IntegerField()
    direction = serializers.ChoiceField(choices=["in", "out"])
    body = serializers.CharField(allow_blank=True)
    buttons = serializers.ListField(child=serializers.ListField(child=serializers.CharField()))
    kind = serializers.CharField()
    provider_message_id = serializers.CharField(allow_blank=True)
    photo_url = serializers.CharField(allow_blank=True)  # a photo the simulated provider was given (ADR-0016)
    created_at = serializers.DateTimeField()


class SimSendRequest(serializers.Serializer):
    phone = serializers.RegexField(r"^\+\d{8,15}$")
    text = serializers.CharField(required=False, allow_blank=True, max_length=1000)
    button_payload = serializers.CharField(required=False, max_length=256)
    button_title = serializers.CharField(required=False, max_length=40)
    context_id = serializers.CharField(required=False, max_length=128)
    photo = serializers.BooleanField(required=False)
    location = serializers.BooleanField(required=False, help_text="Share a synthetic location pin")
    sample_form = serializers.BooleanField(required=False, help_text="Submit the booking form with synthetic answers")
    form_token = serializers.CharField(required=False, allow_blank=True, max_length=80,
                                       help_text="The form's flow_token: the rating form gets a synthetic rating")


class SimSendResponse(serializers.Serializer):
    ok = serializers.BooleanField()
    simulated = serializers.BooleanField()


# --- Phase 2: exceptions, incidents, directory, configuration, reports -----------------------------

INCIDENT_CATEGORIES = ["missing_vehicle", "key_issue", "damage", "identity_dispute", "notification_failure",
                       "operational_delay", "complaint"]


class OpenIncidentRequest(serializers.Serializer):
    category = serializers.ChoiceField(choices=INCIDENT_CATEGORIES)
    description = serializers.CharField(max_length=2000)


class PlaceHoldRequest(ReasonRequest):
    blocks_dispatch = serializers.BooleanField()
    blocks_handover = serializers.BooleanField()


class ClearHoldRequest(ReasonRequest):
    hold_id = serializers.IntegerField()


class AssistedHandoverRequest(ReasonRequest):
    method = serializers.ChoiceField(choices=HANDOVER_METHODS)


class RelocateStartRequest(ReasonRequest):
    to_staff_id = serializers.IntegerField()


class OfferToRequest(serializers.Serializer):
    valet_id = serializers.IntegerField(help_text="The valet the waiting request is handed to (ADR-0014)")


class RelocateCompleteRequest(serializers.Serializer):
    zone_code = serializers.CharField(max_length=20)
    detail = serializers.CharField(max_length=80, required=False, allow_blank=True)
    hook_number = serializers.IntegerField(min_value=1)
    confirmed_via = serializers.ChoiceField(choices=["in_person", "radio"],
                                            help_text="How the supervisor confirmed the completed move")


class RelocateCancelRequest(ReasonRequest):
    car_returned = serializers.BooleanField(
        help_text="Required true once a valet accepted: car and key are back at the recorded location and hook")


class ProposeUnclaimedRequest(serializers.Serializer):
    custodian = serializers.CharField(max_length=160)
    plan = serializers.CharField(max_length=2000)


class ReleaseCarryoverRequest(serializers.Serializer):
    method = serializers.ChoiceField(choices=RELEASE_METHODS)
    note = serializers.CharField(max_length=2000)


class IncidentSummary(serializers.Serializer):
    id = serializers.IntegerField()
    category = serializers.ChoiceField(choices=INCIDENT_CATEGORIES)
    status = serializers.ChoiceField(choices=INCIDENT_STATUSES)
    description = serializers.CharField()
    ticket = serializers.CharField(allow_null=True)
    ticket_id = serializers.IntegerField(allow_null=True)
    created_at = serializers.DateTimeField()


class IncidentNoteOut(serializers.Serializer):
    author = serializers.CharField()
    text = serializers.CharField()
    created_at = serializers.DateTimeField()


class IncidentDetail(IncidentSummary):
    notes = IncidentNoteOut(many=True)
    resolution = serializers.CharField(allow_blank=True)
    resolved_by = serializers.CharField(allow_null=True)
    resolved_at = serializers.DateTimeField(allow_null=True)


class NoteRequest(serializers.Serializer):
    text = serializers.CharField(max_length=2000)


class ResolveRequest(serializers.Serializer):
    outcome = serializers.CharField(max_length=2000)


class StaffRow(serializers.Serializer):
    id = serializers.IntegerField()
    full_name = serializers.CharField()
    phone_masked = serializers.CharField()
    role = serializers.ChoiceField(choices=ROLES)
    enabled = serializers.BooleanField()
    username = serializers.CharField(allow_null=True)
    can_sign_in = serializers.BooleanField(help_text="A password has been set")
    event_ids = serializers.ListField(child=serializers.IntegerField(), help_text="Operations they are on")


class CreateStaffRequest(serializers.Serializer):
    """The admin gives the person this password in person (ADR-0018)."""

    full_name = serializers.CharField(max_length=120)
    phone = serializers.CharField(max_length=40)
    role = serializers.ChoiceField(choices=ROLES)
    password = serializers.CharField(max_length=512, trim_whitespace=False,
                                     help_text="Valets 8+ characters; supervisors and admins 12+")
    username = serializers.CharField(max_length=150, required=False, allow_blank=True,
                                     help_text="Sign-in name; the mobile number when left empty")
    event_id = serializers.IntegerField(required=False, allow_null=True, help_text="Also put them on this team")


class RoleRequest(serializers.Serializer):
    role = serializers.ChoiceField(choices=ROLES)
    password = serializers.CharField(max_length=512, required=False, trim_whitespace=False,
                                     help_text="Required when a valet becomes a supervisor or admin (12+ characters)")


class LatLng(serializers.Serializer):
    lat = serializers.FloatField()
    lng = serializers.FloatField()


class TemplateCopyOut(serializers.Serializer):
    ar = serializers.CharField()
    en = serializers.CharField()


class TemplateCopyIn(serializers.Serializer):
    ar = serializers.CharField(max_length=1000)
    en = serializers.CharField(max_length=1000)


class PlaceZone(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField()
    label_ar = serializers.CharField()
    label_en = serializers.CharField()
    active = serializers.BooleanField(help_text="Off: no new car is parked there; parked cars keep it")


class ZoneRequest(serializers.Serializer):
    code = serializers.CharField(max_length=20, allow_blank=True,
                                 help_text="1-6 Latin letters or digits, unique in the venue (stored upper-case)")
    label_ar = serializers.CharField(max_length=80)
    label_en = serializers.CharField(max_length=80)


class VenueRow(serializers.Serializer):
    """A place (ADR-0019) with the defaults its projects follow."""

    id = serializers.IntegerField()
    name = serializers.CharField()
    time_zone = serializers.CharField()
    zones = PlaceZone(many=True, help_text="The place's zones, on and off (a project's extra zones are not listed)")
    key_hooks = serializers.IntegerField()
    pickup_point_ar = serializers.CharField()
    pickup_point_en = serializers.CharField()
    timings = serializers.DictField(child=serializers.IntegerField(), help_text="The place's own timing changes")
    template_overrides = serializers.DictField(child=TemplateCopyOut(), help_text="The place's own text changes")
    centre = LatLng(allow_null=True, help_text="Where the parking map opens")
    archived = serializers.BooleanField(help_text="Archived (ADR-0024): listed only when asked for, read-only")


class PlaceLocation(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lng = serializers.FloatField(min_value=-180, max_value=180)


class CreatePlaceRequest(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    location = PlaceLocation(help_text="Where the place is (required): the map pin chosen when adding it")
    time_zone = serializers.CharField(max_length=64, default="Asia/Riyadh")
    hooks = serializers.IntegerField(min_value=1, max_value=5000, help_text="Hooks on the key board")
    pickup_point_ar = serializers.CharField(max_length=120, allow_blank=True, default="")
    pickup_point_en = serializers.CharField(max_length=120, allow_blank=True, default="")


class UpdatePlaceRequest(serializers.Serializer):
    name = serializers.CharField(max_length=120, required=False)
    pickup_point_ar = serializers.CharField(max_length=120, required=False)
    pickup_point_en = serializers.CharField(max_length=120, required=False)
    hooks = serializers.IntegerField(min_value=1, max_value=5000, required=False,
                                     help_text="Lowered only while no key hangs above the new count")
    location = PlaceLocation(required=False, help_text="Move the place's map pin")


class ZoneUpdateRequest(serializers.Serializer):
    label_ar = serializers.CharField(max_length=80, required=False)
    label_en = serializers.CharField(max_length=80, required=False)
    active = serializers.BooleanField(required=False)


class ScopedTimingsRequest(serializers.Serializer):
    timings = serializers.DictField(child=serializers.IntegerField(allow_null=True),
                                    help_text="null: follow the parent again (ADR-0019)")


class ScopedTemplatesRequest(serializers.Serializer):
    overrides = serializers.DictField(child=TemplateCopyIn(allow_null=True),
                                      help_text="null: follow the parent again (ADR-0019)")


class PickupRequest(serializers.Serializer):
    pickup_point_ar = serializers.CharField(max_length=120, allow_blank=True)
    pickup_point_en = serializers.CharField(max_length=120, allow_blank=True)


class HiddenRequest(serializers.Serializer):
    hidden = serializers.BooleanField()


class ProjectZone(PlaceZone):
    source = serializers.ChoiceField(choices=["place", "project"])
    hidden = serializers.BooleanField(help_text="A place zone hidden in this project")
    parked = serializers.IntegerField(help_text="This project's cars parked there now (shown before hiding a zone)")


class ProjectSettings(serializers.Serializer):
    """A project's own values and what it follows from its place (ADR-0019). Empty or absent: follows the place."""

    id = serializers.IntegerField()
    name = serializers.CharField()
    status = serializers.ChoiceField(choices=EVENT_STATUSES)
    starts_at_local = serializers.CharField(help_text="Start in the place's wall-clock time, e.g. 2026-12-01T19:00")
    archived = serializers.BooleanField()
    venue_id = serializers.IntegerField()
    venue_name = serializers.CharField()
    pickup_point_ar = serializers.CharField(allow_blank=True)
    pickup_point_en = serializers.CharField(allow_blank=True)
    place_pickup_point_ar = serializers.CharField()
    place_pickup_point_en = serializers.CharField()
    timings = serializers.DictField(child=serializers.IntegerField(), help_text="This project's own changes")
    place_timings = serializers.DictField(child=serializers.IntegerField(), help_text="What it follows otherwise")
    template_overrides = serializers.DictField(child=TemplateCopyOut())
    place_templates = serializers.DictField(child=TemplateCopyOut(),
                                            help_text="Company and place texts this project follows otherwise")
    zones = ProjectZone(many=True)


class VenueCentreRequest(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lng = serializers.FloatField(min_value=-180, max_value=180)


class MapLinkRequest(serializers.Serializer):
    url = serializers.CharField(max_length=2000, help_text="A Google Maps link, full or shared from the app")


class RemovalCheck(serializers.Serializer):
    """What Delete would do now (ADR-0024)."""

    action = serializers.ChoiceField(choices=["delete", "archive", "refused"])
    reason = serializers.ChoiceField(choices=["empty", "has_history", "project_open", "place_has_open_project",
                                              "already_archived"])


class RemovalResult(serializers.Serializer):
    result = serializers.ChoiceField(choices=["deleted", "archived"])


class UpdateProjectRequest(serializers.Serializer):
    name = serializers.CharField(max_length=160, required=False)
    starts_at_local = serializers.CharField(max_length=32, required=False,
                                            help_text="Venue wall-clock time without an offset, e.g. 2026-12-01T19:00")


class CreateEventRequest(serializers.Serializer):
    venue_id = serializers.IntegerField()
    name = serializers.CharField(max_length=160)
    starts_at_local = serializers.CharField(max_length=32,
                                            help_text="Venue wall-clock time without an offset, e.g. 2026-12-01T19:00")


class StageStat(serializers.Serializer):
    count = serializers.IntegerField()
    median_s = serializers.IntegerField(allow_null=True)
    p95_s = serializers.IntegerField(allow_null=True)


class Stages(serializers.Serializer):
    request_to_accept = StageStat()
    accept_to_ready = StageStat()
    ready_to_delivered = StageStat()
    received_to_parked = StageStat()


class HoursRow(serializers.Serializer):
    staff_id = serializers.IntegerField()
    name = serializers.CharField()
    started_at = serializers.DateTimeField()
    ended_at = serializers.DateTimeField(allow_null=True)
    worked_s = serializers.IntegerField(allow_null=True)
    break_s = serializers.IntegerField()


class EventReport(serializers.Serializer):
    event_id = serializers.IntegerField()
    outcomes = serializers.DictField(child=serializers.IntegerField())
    stages = Stages()
    oldest_queued_at = serializers.DateTimeField(allow_null=True)
    unresolved_incidents = serializers.IntegerField()
    ratings = serializers.DictField(child=serializers.IntegerField())
    hours = HoursRow(many=True)


class OpeningCheck(serializers.Serializer):
    ok = serializers.BooleanField()
    causes = serializers.ListField(child=serializers.CharField())
    worker = serializers.CharField()
    whatsapp = serializers.CharField()
    zones = serializers.IntegerField()
    key_hooks = serializers.IntegerField()
    assigned_not_started = serializers.IntegerField()
    carryover_unresolved = serializers.IntegerField()
    dead_letters = serializers.IntegerField()


class DeadLetter(serializers.Serializer):
    id = serializers.IntegerField()
    status = serializers.ChoiceField(choices=OUTBOX_ATTENTION_STATUSES,
                                     help_text="DELIVERY_UNKNOWN: the recipient may already have it")
    kind = serializers.CharField()
    recipient = serializers.CharField()
    ticket = serializers.CharField(allow_null=True)
    failure_class = serializers.CharField(allow_blank=True)
    last_error = serializers.CharField(allow_blank=True)
    created_at = serializers.DateTimeField()


class CarryoverRow(serializers.Serializer):
    id = serializers.IntegerField()
    ticket = serializers.CharField()
    ticket_id = serializers.IntegerField()
    event = serializers.CharField()
    event_id = serializers.IntegerField()
    status = serializers.ChoiceField(choices=CARRYOVER_STATUSES)
    custodian = serializers.CharField()
    plan = serializers.CharField()
    location = serializers.CharField(allow_blank=True)
    hook = serializers.IntegerField(allow_null=True)
    proposed_at = serializers.DateTimeField()


class RetentionCategory(serializers.Serializer):
    days = serializers.IntegerField()
    eligible = serializers.IntegerField()


class RetentionPreview(serializers.Serializer):
    guest_contact = RetentionCategory()
    intake_photos = RetentionCategory()
    incident_evidence = RetentionCategory()


class RetentionResult(serializers.Serializer):
    guest_contact = serializers.IntegerField()
    intake_photos = serializers.IntegerField()
    incident_evidence = serializers.IntegerField()
    guest_inbox = serializers.IntegerField(help_text="Received WhatsApp items whose number and text were removed")
    guest_replies = serializers.IntegerField(help_text="Replies to senders without a ticket whose number was removed")
    front_desk = serializers.IntegerField(help_text="Bookings, car-help requests and conversations emptied (ADR-0020)")


class TemplateCopy(serializers.Serializer):
    ar = serializers.CharField(max_length=1000)
    en = serializers.CharField(max_length=1000)


class ConfigResponse(serializers.Serializer):
    version = serializers.IntegerField()
    timings = serializers.DictField(child=serializers.IntegerField())
    retention_days = serializers.DictField(child=serializers.IntegerField())
    template_overrides = serializers.DictField(child=TemplateCopy())
    catalogue = serializers.DictField(child=TemplateCopy())
    retention_preview = RetentionPreview()


class SettingsVersion(serializers.Serializer):
    version = serializers.IntegerField(min_value=1, help_text="The settings version this change was based on")


class TimingsRequest(SettingsVersion):
    timings = serializers.DictField(child=serializers.IntegerField())


class RetentionRequest(SettingsVersion):
    retention_days = serializers.DictField(child=serializers.IntegerField(min_value=0))


class TemplatesRequest(SettingsVersion):
    overrides = serializers.DictField(child=TemplateCopy(allow_null=True),
                                      help_text="null restores the catalogue wording for that message")


class WhatsAppIntegration(serializers.Serializer):
    status = serializers.ChoiceField(choices=WHATSAPP_STATUSES)
    transport = serializers.CharField()
    sender_ready = serializers.BooleanField()
    signature_secret_set = serializers.BooleanField()
    webhook_verification_set = serializers.BooleanField()


class TicketSearchRow(serializers.Serializer):
    id = serializers.IntegerField()
    ticket = serializers.CharField()
    state = serializers.ChoiceField(choices=TICKET_STATES)
    vehicle = serializers.CharField()
    location = serializers.CharField(allow_blank=True)
    hook = serializers.IntegerField(allow_null=True)


# --- outages (ADR-0008) ------------------------------------------------------------------------------------

CONFIRMED_VIA = ["in_person", "radio"]


class OutageRow(serializers.Serializer):
    id = serializers.IntegerField()
    kind = serializers.ChoiceField(choices=["WHATSAPP", "SYSTEM"])
    started_at = serializers.DateTimeField()
    ended_at = serializers.DateTimeField(allow_null=True)
    reason = serializers.CharField()
    declared_by = serializers.CharField()
    reconciliations = serializers.IntegerField()


class OutageStatus(serializers.Serializer):
    whatsapp = OutageBrief(allow_null=True)
    windows = OutageRow(many=True)
    time_zone = serializers.CharField(help_text="Zone the console's local times are entered in")


class SystemOutageRequest(ReasonRequest):
    started_at_local = serializers.CharField(max_length=32, help_text="Venue wall-clock time, e.g. 2026-11-16T20:30")
    ended_at_local = serializers.CharField(max_length=32)


class RelayRequest(serializers.Serializer):
    confirmed_via = serializers.ChoiceField(choices=CONFIRMED_VIA)


class ReconcileHandoverRequest(ReasonRequest):
    occurred_at_local = serializers.CharField(max_length=32, help_text="When the handover actually happened")
    delivered_by_id = serializers.IntegerField()
    verified_by_id = serializers.IntegerField()
    method = serializers.ChoiceField(choices=HANDOVER_METHODS)
    evidence = serializers.CharField(max_length=2000)


class IntakeOnBehalfRequest(ReasonRequest, VehicleEntryFields):
    """Registers the car in the valet's custody (RECEIVED). Parking is confirmed separately (relay-parked)."""
    valet_id = serializers.IntegerField()
    guest_phone = serializers.CharField(max_length=40)
    guest_region = _guest_region()
    confirmed_via = serializers.ChoiceField(choices=CONFIRMED_VIA)
    confirm_duplicate = serializers.BooleanField(required=False, default=False)


class RelayPhotoRequest(serializers.Serializer):
    photo = serializers.FileField(help_text="JPEG, PNG or WebP intake photo (size and content are checked)")
    confirmed_via = serializers.ChoiceField(choices=CONFIRMED_VIA)


class RelayParkedRequest(serializers.Serializer):
    valet_id = serializers.IntegerField(help_text="The responsible valet: must be the one holding the intake")
    zone_code = serializers.CharField(max_length=20)
    detail = serializers.CharField(max_length=80, required=False, allow_blank=True)
    hook_number = serializers.IntegerField(min_value=1)
    confirmed_via = serializers.ChoiceField(choices=CONFIRMED_VIA)


class ReconcileIntakeRequest(ReasonRequest):
    valet_id = serializers.IntegerField()
    guest_phone = serializers.CharField(max_length=40)
    guest_region = _guest_region()
    plate = serializers.CharField(max_length=40)
    description = serializers.CharField(max_length=200, required=False, allow_blank=True)
    zone_code = serializers.CharField(max_length=20)
    detail = serializers.CharField(max_length=80, required=False, allow_blank=True)
    hook_number = serializers.IntegerField(min_value=1)
    received_at_local = serializers.CharField(max_length=32)
    parked_at_local = serializers.CharField(max_length=32)
    evidence = serializers.CharField(max_length=2000)


class PersonRow(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    role = serializers.ChoiceField(choices=ROLES)


class SimNextSendRequest(serializers.Serializer):
    mode = serializers.ChoiceField(choices=["permanent", "unknown", "transient"])


class SimOutageRequest(serializers.Serializer):
    down = serializers.BooleanField()


class SimOutage(serializers.Serializer):
    down = serializers.BooleanField(help_text="SIMULATED provider outage in progress")


# --- staff app (ADR-0011) -------------------------------------------------------------------------------

AVAILABILITY = ["available", "unavailable", "break_pending"]
TASK_TYPES = ["INTAKE", "RETRIEVAL", "RELOCATION"]
VALET_STEPS = ["photos", "start_parking", "park", "offer", "custody_ack", "bring", "deliver", "move"]


class PasswordRequest(serializers.Serializer):
    password = serializers.CharField(max_length=512, trim_whitespace=False,
                                     help_text="Valets 8+ characters; supervisors and admins 12+")


class ProjectTeamRequest(serializers.Serializer):
    staff_id = serializers.IntegerField()
    member = serializers.BooleanField()


class TeamMembershipRequest(serializers.Serializer):
    event_id = serializers.IntegerField()
    member = serializers.BooleanField(help_text="On this operation's team or not")


class AssistRequest(serializers.Serializer):
    on = serializers.BooleanField()
    reason = serializers.CharField(max_length=200, required=False, allow_blank=True)


class ContactResponse(serializers.Serializer):
    phone = serializers.CharField(help_text="E.164; opened on request and audited. Contact happens outside Sallimha")


class ValetEventBrief(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    venue = serializers.CharField()
    maps_url = serializers.CharField(allow_null=True, help_text="The place's Google Maps link; null while not set")


class ValetShift(serializers.Serializer):
    id = serializers.IntegerField()
    availability = serializers.ChoiceField(choices=AVAILABILITY)
    assisted = serializers.BooleanField(help_text="A supervisor records this valet's actions (device not working)")
    event = ValetEventBrief()


class ValetAssigned(serializers.Serializer):
    event = serializers.CharField()
    venue = serializers.CharField()
    maps_url = serializers.CharField(allow_null=True, help_text="The place's Google Maps link; null while not set")


class ValetProject(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    venue = serializers.CharField()
    maps_url = serializers.CharField(allow_null=True)
    starts_at = serializers.DateTimeField()


class CheckInRequest(serializers.Serializer):
    event_id = serializers.IntegerField()


class CheckInResponse(serializers.Serializer):
    shift_id = serializers.IntegerField()
    event_id = serializers.IntegerField()


class CheckOutResponse(serializers.Serializer):
    left = serializers.BooleanField(help_text="False when there was no project to leave")


class ZoneOut(serializers.Serializer):
    code = serializers.CharField()
    label_ar = serializers.CharField(allow_blank=True)
    label_en = serializers.CharField(allow_blank=True)


class ValetVenue(serializers.Serializer):
    zones = ZoneOut(many=True)
    hook_count = serializers.IntegerField()
    centre = LatLng(allow_null=True, help_text="Where the map opens; never a car's position")


class CatalogueModel(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()


class CatalogueMake(serializers.Serializer):
    id = serializers.IntegerField()
    en = serializers.CharField()
    ar = serializers.CharField(allow_blank=True, help_text="Empty when no verified Arabic name exists")
    aliases = serializers.ListField(child=serializers.CharField(), help_text="Search-only spellings")
    models = CatalogueModel(many=True)


class CatalogueColour(serializers.Serializer):
    code = serializers.CharField()
    ar = serializers.CharField()
    en = serializers.CharField()


class VehicleCatalogue(serializers.Serializer):
    makes = CatalogueMake(many=True)
    colours = CatalogueColour(many=True)


class ValetEntry(serializers.Serializer):
    """The car as the registering valet entered it, so a correction starts from it (ADR-0014)."""
    plate_kind = serializers.ChoiceField(choices=["SAUDI", "OTHER", "NONE"])
    plate_letters = serializers.CharField(allow_blank=True)
    plate_digits = serializers.CharField(allow_blank=True)
    plate_text = serializers.CharField(allow_blank=True)
    vehicle_description = serializers.CharField(allow_blank=True)
    plate_missing_reason = serializers.CharField(allow_blank=True)
    language = serializers.ChoiceField(choices=["ar", "en"], help_text="The customer's message language")
    make_id = serializers.IntegerField(allow_null=True)
    make_other = serializers.CharField(allow_blank=True)
    model_id = serializers.IntegerField(allow_null=True)
    model_other = serializers.CharField(allow_blank=True)
    colour = serializers.ChoiceField(choices=["", *COLOURS], allow_blank=True)


class ValetTicket(serializers.Serializer):
    id = serializers.IntegerField()
    number = serializers.CharField()
    vehicle = serializers.CharField()
    location = serializers.CharField(allow_blank=True)
    hook = serializers.IntegerField(allow_null=True)
    phone_masked = serializers.CharField(allow_null=True, help_text="Never the full number")
    photos = serializers.IntegerField()
    photos_required = serializers.IntegerField()
    contact_state = serializers.ChoiceField(choices=CONTACT_STATES)
    state = serializers.ChoiceField(choices=TICKET_STATES)
    early_request = serializers.BooleanField(help_text="The customer already asked for the car")
    message = serializers.ChoiceField(choices=MESSAGE_STATUSES, allow_null=True,
                                      help_text="The customer's ticket message, as the provider reports it")
    place = Place(allow_null=True)
    handover_blocked = serializers.BooleanField()
    entry = ValetEntry(allow_null=True, help_text="Only while the valet is registering this car")
    parking_started = serializers.BooleanField()


class ValetCustody(serializers.Serializer):
    transfer_id = serializers.IntegerField()
    vehicle_location = serializers.CharField()
    key_location = serializers.CharField()
    from_name = serializers.CharField(allow_blank=True)


class ValetTask(serializers.Serializer):
    id = serializers.IntegerField()
    type = serializers.ChoiceField(choices=TASK_TYPES)
    status = serializers.ChoiceField(choices=["RESERVED", "OFFERED", "ACCEPTED"])
    step = serializers.ChoiceField(choices=VALET_STEPS, help_text="The valet's next action")
    deadline = serializers.DateTimeField(allow_null=True, help_text="When an offer lapses")
    shown = serializers.BooleanField(help_text="A retrieval offer's window has started: the app acknowledged it")
    reason = serializers.CharField(allow_blank=True)
    ticket = ValetTicket()
    custody = ValetCustody(allow_null=True)


class OfferShownResponse(serializers.Serializer):
    outcome = serializers.ChoiceField(choices=["shown", "already_shown"])
    deadline = serializers.DateTimeField(help_text="When the offer lapses; the same for every repeat")


class ValetRecent(serializers.Serializer):
    ticket = serializers.CharField()
    type = serializers.ChoiceField(choices=TASK_TYPES)
    at = serializers.DateTimeField()


class ValetMe(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()


class ValetRequest(serializers.Serializer):
    """A waiting request on the open list (ADR-0014): any free valet may take it."""
    request_id = serializers.IntegerField()
    ticket = serializers.CharField()
    vehicle = serializers.CharField()
    location = serializers.CharField(allow_blank=True)
    hook = serializers.IntegerField(allow_null=True)
    waited_s = serializers.IntegerField(help_text="Since the customer asked")
    level = serializers.ChoiceField(choices=["ok", "late", "very_late"], help_text="Against the wait limits")
    mine = serializers.BooleanField(help_text="This valet parked the car")


class ValetWaitingCar(serializers.Serializer):
    ticket_id = serializers.IntegerField()
    ticket = serializers.CharField()
    vehicle = serializers.CharField()
    waited_s = serializers.IntegerField()


class ValetWork(serializers.Serializer):
    server_time = serializers.DateTimeField()
    me = ValetMe()
    shift = ValetShift(allow_null=True)
    assigned = ValetAssigned(allow_null=True)
    projects = ValetProject(many=True, help_text="Without a shift: the open projects this valet may enter (ADR-0030)")
    venue = ValetVenue(allow_null=True)
    customer_messages = serializers.ChoiceField(choices=["ok", "delayed"])
    task = ValetTask(allow_null=True, help_text="The car to bring back or move (ADR-0014)")
    intake = ValetTask(allow_null=True, help_text="The car being registered (ADR-0014)")
    requests = ValetRequest(many=True, help_text="Waiting requests of this operation, longest wait first")
    can_take = serializers.BooleanField(help_text="On duty and not already bringing back or moving a car")
    waiting = ValetWaitingCar(many=True, help_text="Cars the supervisor took in, waiting to be parked (ADR-0031)")
    can_park = serializers.BooleanField(help_text="On duty and not already registering a car")
    recent = ValetRecent(many=True)


class AvailabilityRequest(serializers.Serializer):
    available = serializers.BooleanField()


class AvailabilityResponse(serializers.Serializer):
    availability = serializers.ChoiceField(choices=AVAILABILITY)


class ValetIntakeRequest(VehicleEntryFields):
    card_number = serializers.IntegerField(min_value=1, max_value=999,
                                           help_text="The paired card handed to the customer; the ticket takes it")
    guest_phone = serializers.CharField(max_length=40)
    guest_region = _guest_region()
    language = serializers.ChoiceField(choices=["ar", "en"], required=False, default="ar")
    confirm_duplicate = serializers.BooleanField(required=False, default=False,
                                                 help_text="Register although the same plate is active here")


class ValetVehicleRequest(VehicleEntryFields):
    confirm_duplicate = serializers.BooleanField(required=False, default=False,
                                                 help_text="Keep the correction although the same plate is active here")


class ValetVehicleResponse(serializers.Serializer):
    id = serializers.IntegerField()
    vehicle = serializers.CharField()


class ValetPhoneRequest(serializers.Serializer):
    guest_phone = serializers.CharField(max_length=40)
    guest_region = _guest_region()
    language = serializers.ChoiceField(choices=["ar", "en"], required=False)


class StartOverRequest(serializers.Serializer):
    reason = serializers.ChoiceField(choices=["mistake", "customer_left"])
    guest_has_vehicle_and_keys = serializers.BooleanField()


class ValetIntakeResponse(serializers.Serializer):
    id = serializers.IntegerField()
    ticket = serializers.CharField()


class ValetPhotoRequest(serializers.Serializer):
    photo = serializers.FileField()


class PhotoCountResponse(serializers.Serializer):
    count = serializers.IntegerField()
    required = serializers.IntegerField()


class ReceiptRequest(serializers.Serializer):
    received = serializers.BooleanField()


class ParkRequest(serializers.Serializer):
    """The place and the key hook (ADR-0013). The pin is optional and only ever a confirmed one."""

    zone_code = serializers.CharField(max_length=20)
    detail = serializers.CharField(max_length=80, required=False, allow_blank=True, help_text="Spot")
    floor = serializers.CharField(max_length=20, required=False, allow_blank=True)
    note = serializers.CharField(max_length=120, required=False, allow_blank=True,
                                 help_text="Short description, e.g. beside pillar 12")
    hook_number = serializers.IntegerField(min_value=1)
    lat = serializers.FloatField(required=False, allow_null=True, default=None)
    lng = serializers.FloatField(required=False, allow_null=True, default=None)
    location_source = serializers.ChoiceField(choices=PIN_SOURCES, required=False, default="", allow_blank=True,
                                              help_text="gps: the device beside the car; pin: placed on the map")
    accuracy_m = serializers.FloatField(required=False, allow_null=True, default=None,
                                        help_text="As the browser reported it (gps only)")
    location_device_at = serializers.DateTimeField(required=False, allow_null=True, default=None,
                                                   help_text="Capture time reported by the device")


class OutcomeResponse(serializers.Serializer):
    outcome = serializers.CharField()




class DashboardCars(serializers.Serializer):
    receiving = serializers.IntegerField()
    parked = serializers.IntegerField()
    retrieving = serializers.IntegerField()
    ready = serializers.IntegerField()
    delivered = serializers.IntegerField()


class DashboardProblems(serializers.Serializer):
    alerts = serializers.IntegerField(help_text="Items needing attention that nobody has acknowledged")
    critical = serializers.IntegerField()
    incidents = serializers.IntegerField(help_text="Incidents not yet resolved")
    holds = serializers.IntegerField(help_text="Active safety holds")


class WorkMember(serializers.Serializer):
    """One person who worked a shift in the project (ADR-0030); `left` once their last shift there ended."""
    staff_id = serializers.IntegerField()
    name = serializers.CharField()
    status = serializers.ChoiceField(choices=WORK_STATUSES)
    task = serializers.CharField(allow_null=True, help_text="Tickets they are handling now")
    since = serializers.DateTimeField(help_text="Their first shift's start in this project")
    left_at = serializers.DateTimeField(allow_null=True)
    registered = serializers.IntegerField()
    parked = serializers.IntegerField()
    delivered = serializers.IntegerField()


class WorkCar(serializers.Serializer):
    """One car's people and times in the project, the latest activity first."""
    ticket_id = serializers.IntegerField()
    ticket = serializers.CharField()
    plate = serializers.CharField(allow_blank=True)
    vehicle = serializers.CharField(allow_blank=True)
    state = serializers.ChoiceField(choices=TICKET_STATES)
    registered_by = serializers.CharField(allow_null=True)
    registered_at = serializers.DateTimeField()
    parked_by = serializers.CharField(allow_null=True)
    parked_at = serializers.DateTimeField(allow_null=True)
    bringing = serializers.CharField(allow_null=True, help_text="Who is bringing it back now")
    ready_at = serializers.DateTimeField(allow_null=True)
    delivered_by = serializers.CharField(allow_null=True)
    delivered_at = serializers.DateTimeField(allow_null=True)


class TeamWork(serializers.Serializer):
    generated_at = serializers.DateTimeField()
    members = WorkMember(many=True)
    cars = WorkCar(many=True, help_text="Up to 100, the latest activity first")


class DashboardTeam(serializers.Serializer):
    available = serializers.IntegerField()
    busy = serializers.IntegerField()
    unavailable = serializers.IntegerField()
    not_started = serializers.IntegerField()
    members = WorkMember(many=True)


class EventPeriod(serializers.Serializer):
    start = serializers.DateTimeField()
    end = serializers.DateTimeField(allow_null=True, help_text="Closed or planned end; null while open-ended")


class DashboardEvent(EventBrief):
    period = EventPeriod()


class ActivityHour(serializers.Serializer):
    hour = serializers.DateTimeField(help_text="Start of the hour, venue time")
    received = serializers.IntegerField()
    requested = serializers.IntegerField()
    delivered = serializers.IntegerField()


class Dashboard(serializers.Serializer):
    event = DashboardEvent()
    generated_at = serializers.DateTimeField()
    activity = ActivityHour(many=True, help_text="Per hour, from recorded times; empty when nothing happened yet")
    cars = DashboardCars()
    waiting_requests = serializers.IntegerField(help_text="Requested and not yet accepted by a valet")
    delayed_requests = serializers.IntegerField(help_text="Waiting longer than delay_threshold_s")
    delay_threshold_s = serializers.IntegerField()
    oldest_wait_s = serializers.IntegerField(allow_null=True)
    request_to_ready = StageStat(help_text="From the customer's request to the car ready at the pickup point")
    problems = DashboardProblems()
    team = DashboardTeam()
    cars_log = WorkCar(many=True, help_text="Who registered, parked and handed over each car (ADR-0030)")


# --- WhatsApp front desk (ADR-0020) --------------------------------------------------------------------------------

BOOKING_STATUSES = ["NEW", "CONTACTED", "CONVERTED", "DECLINED"]


class SharedLocation(serializers.Serializer):
    """A pin the customer shared on WhatsApp (ADR-0020 amendment)."""

    latitude = serializers.FloatField()
    longitude = serializers.FloatField()
    name = serializers.CharField(allow_blank=True)
    address = serializers.CharField(allow_blank=True)
    maps_url = serializers.URLField(help_text="Opens the pin in Google Maps (no key needed)")


class BookingRow(serializers.Serializer):
    id = serializers.IntegerField()
    reference = serializers.CharField(help_text="As told to the customer, e.g. B-12")
    contact_name = serializers.CharField()
    event_type = serializers.ChoiceField(choices=["wedding", "conference", "party", "hospitality", "other"])
    place_text = serializers.CharField()
    date_text = serializers.CharField()
    start_text = serializers.CharField()
    end_text = serializers.CharField()
    event_date = serializers.DateField(allow_null=True, help_text="From the booking form; null when typed in the chat")
    start_time = serializers.CharField(allow_null=True, help_text="HH:MM, from the booking form")
    end_time = serializers.CharField(allow_null=True, help_text="HH:MM, from the booking form")
    ends_next_day = serializers.BooleanField()
    source = serializers.ChoiceField(choices=["WHATSAPP", "WEB"],
                                     help_text="WEB: the customer page's form; its number is not confirmed (ADR-0029)")
    location = SharedLocation(allow_null=True)
    location_text = serializers.CharField(allow_blank=True, help_text="A place typed instead of a pin")
    cars_range = serializers.ChoiceField(choices=["lt50", "50_150", "150_300", "300"])
    notes = serializers.CharField(allow_blank=True)
    status = serializers.ChoiceField(choices=BOOKING_STATUSES)
    phone_masked = serializers.CharField()
    language = serializers.CharField()
    event_id = serializers.IntegerField(allow_null=True, help_text="The project it became")
    created_at = serializers.DateTimeField()


class BookingStatusRequest(serializers.Serializer):
    status = serializers.ChoiceField(choices=["NEW", "CONTACTED", "DECLINED"])
    notify_customer = serializers.BooleanField(
        default=True, help_text="Declining: false only for a request the admin marks as spam (no WhatsApp apology)")


class ConvertBookingRequest(serializers.Serializer):
    name = serializers.CharField(max_length=160)
    starts_at_local = serializers.CharField(max_length=32, help_text="Place wall-clock time, e.g. 2026-12-20T19:00")
    venue_id = serializers.IntegerField(required=False, allow_null=True, help_text="An existing place, or")
    new_place_name = serializers.CharField(max_length=120, required=False, allow_blank=True)
    new_place_hooks = serializers.IntegerField(min_value=1, max_value=5000, required=False)
    new_place_location = PlaceLocation(required=False, allow_null=True,
                                       help_text="The new place's pin; defaults to the one the customer shared")


class CarHelpTicket(serializers.Serializer):
    id = serializers.IntegerField()
    number = serializers.CharField()
    plate = serializers.CharField()
    event_id = serializers.IntegerField()
    event_name = serializers.CharField()
    state = serializers.CharField()


class CarHelpRow(serializers.Serializer):
    id = serializers.IntegerField()
    reference = serializers.CharField(help_text="As told to the customer, e.g. H-7")
    place = serializers.CharField()
    location = SharedLocation(allow_null=True)
    plate_text = serializers.CharField()
    original_phone_masked = serializers.CharField()
    phone_masked = serializers.CharField(help_text="The number writing now")
    status = serializers.ChoiceField(choices=["NEW", "MOVED", "REJECTED"])
    ticket = CarHelpTicket(allow_null=True, help_text="The matching active ticket, if found")
    note = serializers.CharField(allow_blank=True)
    created_at = serializers.DateTimeField()


class MoveTicketRequest(serializers.Serializer):
    reason = serializers.CharField(max_length=200, help_text="How the person was checked")
    identity_checked = serializers.BooleanField(
        help_text="The supervisor confirms ID and car key were checked in person")
    ticket_id = serializers.IntegerField(required=False, allow_null=True,
                                         help_text="Only when no ticket matched and staff found it themselves")


class ConversationRow(serializers.Serializer):
    id = serializers.IntegerField()
    phone_masked = serializers.CharField()
    language = serializers.CharField()
    status = serializers.ChoiceField(choices=["OPEN", "CLOSED"])
    window_open = serializers.BooleanField(help_text="WhatsApp allows typed replies for 24 h after the customer wrote")
    last_text = serializers.CharField(allow_blank=True)
    last_at = serializers.DateTimeField(allow_null=True)
    created_at = serializers.DateTimeField()
    rating = serializers.ChoiceField(choices=["EXCELLENT", "OKAY", "POOR"], allow_null=True,
                                     help_text="The customer's optional rating after the conversation ended")
    rating_note = serializers.CharField(allow_blank=True)
    awaiting_reply = serializers.BooleanField(help_text="Open, and the last message is the customer's")


class ConversationMessage(serializers.Serializer):
    id = serializers.IntegerField()
    source = serializers.ChoiceField(choices=["CUSTOMER", "APP", "BUSINESS_APP"])
    text = serializers.CharField()
    staff_name = serializers.CharField(allow_null=True)
    created_at = serializers.DateTimeField()


class ConversationDetail(ConversationRow):
    messages = ConversationMessage(many=True)


class ReplyRequest(serializers.Serializer):
    text = serializers.CharField(max_length=2000)


class RequestsSummary(serializers.Serializer):
    bookings_new = serializers.IntegerField()
    car_help_new = serializers.IntegerField()
    conversations_open = serializers.IntegerField()
    conversations_waiting = serializers.IntegerField(help_text="Open ones whose last message is the customer's")


class FrontDeskEntry(serializers.Serializer):
    number = serializers.CharField(allow_blank=True, help_text="Empty until WHATSAPP_DISPLAY_NUMBER is set")
    text = serializers.CharField(help_text="The ready message customers send")
    link = serializers.CharField(allow_blank=True)
    qr_svg_data_uri = serializers.CharField(allow_blank=True)


EVENT_TYPES = ["wedding", "conference", "party", "hospitality", "other"]
CAR_RANGES = ["lt50", "50_150", "150_300", "300"]


class PublicBookingRequest(serializers.Serializer):
    """The customer page's booking form (ADR-0029): the WhatsApp form's answers plus the number
    the team will contact. Choices and times are the WhatsApp form's own."""

    name = serializers.CharField(max_length=120)
    phone = serializers.CharField(max_length=32, help_text="Any common format; read as Saudi without a country code")
    event_type = serializers.ChoiceField(choices=EVENT_TYPES)
    place = serializers.CharField(max_length=160)
    date = serializers.DateField()
    start = serializers.RegexField(r"^([01]\d|2[0-3]):(00|30)$", help_text="HH:MM, on the half hour")
    end = serializers.RegexField(r"^([01]\d|2[0-3]):(00|30)$", help_text="HH:MM; at or before the start is next day")
    cars = serializers.ChoiceField(choices=CAR_RANGES)
    notes = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
    language = serializers.ChoiceField(choices=["ar", "en"], default="ar")
    website = serializers.CharField(required=False, allow_blank=True, default="",
                                    help_text="Left empty by people; a filled one is refused (automated sending)")


class PublicBookingReceived(serializers.Serializer):
    reference = serializers.CharField(help_text="As shown to the customer, e.g. B-12")
