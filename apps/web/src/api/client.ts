// Typed console API client. Types come from src/api/schema.ts, generated from contracts/openapi.yaml.
import type { components } from "./schema";

export type Schemas = components["schemas"];
export type LiveSnapshot = Schemas["LiveSnapshot"];
export type TicketDetail = Schemas["TicketDetail"];
export type EventSummary = Schemas["EventSummary"];
export type Me = Schemas["MeResponse"];
export type LoginResult = Schemas["LoginResponse"];
export type Role = Schemas["RoleEnum"];
export type ValetWork = Schemas["ValetWork"];
export type ValetTask = Schemas["ValetTask"];
export type Dashboard = Schemas["Dashboard"];

/** Rank used only to decide which links to show; the server enforces every permission itself. */
const ROLE_RANK: Record<Role, number> = { VALET: 0, SUPERVISOR: 1, ADMIN: 2 };
export const atLeast = (me: Me, role: Role) => ROLE_RANK[me.role] >= ROLE_RANK[role];
export const isAdmin = (me: Me) => me.role === "ADMIN";

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    public fields?: Record<string, string[]>,
    public detail: Record<string, unknown> = {},  // extra facts the server attached to a refusal
  ) {
    super(code);
  }
}

function cookie(name: string): string {
  const match = document.cookie.match(new RegExp(`(?:^|; )${name}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : "";
}

let csrfReady: Promise<void> | null = null;
/** Gets the CSRF cookie once. A failure is not remembered (B07-05): the next command asks again, and it is reported
 *  as the offline or unavailable state rather than a generic error. */
function ensureCsrf(): Promise<void> {
  if (cookie("csrftoken")) return Promise.resolve();
  csrfReady ??= fetch("/api/auth/csrf", { credentials: "same-origin" })
    .then((response) => {
      if (!cookie("csrftoken")) {
        throw new ApiError(response.status, response.status >= 500 ? "service_unavailable" : "generic");
      }
    })
    .catch((err) => {
      csrfReady = null;
      throw err instanceof ApiError ? err : new ApiError(0, "offline");
    });
  return csrfReady;
}

/** Fired when a request is refused as not signed in or not allowed (401/403). The app then asks once who is signed
 *  in, and returns to the sign-in page if the session has ended (B07-04, B08-01). */
export const SESSION_CHECK_EVENT = "sallimha:session-check";

function refused(status: number, url: string) {
  if ((status === 401 || status === 403) && !url.startsWith("/api/auth/")) {
    window.dispatchEvent(new Event(SESSION_CHECK_EVENT));
  }
}

const READ_TIMEOUT_MS = 15_000;

export async function call<T>(method: string, url: string, body?: unknown, idempotencyKey?: string): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (method !== "GET") {
    await ensureCsrf();
    headers["Content-Type"] = "application/json";
    headers["X-CSRFToken"] = cookie("csrftoken");
    if (idempotencyKey) headers["Idempotency-Key"] = idempotencyKey;
  }
  let response: Response;
  try {
    response = await fetch(url, {
      method,
      headers,
      credentials: "same-origin",
      body: body === undefined ? undefined : JSON.stringify(body),
      // A read that never answers must not freeze a page's polling, which waits for the previous answer (B13-06).
      // Commands keep no limit: their outcome is confirmed by the server, and a retry reuses the idempotency key.
      signal: method === "GET" ? AbortSignal.timeout(READ_TIMEOUT_MS) : undefined,
    });
  } catch {
    throw new ApiError(0, "offline");
  }
  const data = response.headers.get("content-type")?.includes("json") ? await response.json() : null;
  if (!response.ok) {
    refused(response.status, url);
    throw new ApiError(response.status, data?.code ?? (response.status === 404 ? "not_found" : "generic"), data?.fields,
      data ?? {});
  }
  return data as T;
}

/** Multipart command (file upload): same CSRF and idempotency rules as call(), without a JSON body. */
async function callForm<T>(url: string, form: FormData, idempotencyKey: string): Promise<T> {
  await ensureCsrf();
  let response: Response;
  try {
    response = await fetch(url, { method: "POST", credentials: "same-origin", body: form,
      headers: { Accept: "application/json", "X-CSRFToken": cookie("csrftoken"), "Idempotency-Key": idempotencyKey } });
  } catch {
    throw new ApiError(0, "offline");
  }
  const data = response.headers.get("content-type")?.includes("json") ? await response.json() : null;
  if (!response.ok) {
    refused(response.status, url);
    throw new ApiError(response.status, data?.code ?? "generic", data?.fields);
  }
  return data as T;
}

export const newKey = () => crypto.randomUUID();

const valetTask = (taskId: number, action: string, key: string, body: unknown = {}) =>
  call<Schemas["OutcomeResponse"]>("POST", `/api/valet/tasks/${taskId}/${action}`, body, key);

export const api = {
  login: (body: Schemas["LoginRequestRequest"]) => call<LoginResult>("POST", "/api/auth/login", body),
  // --- valet app: every command needs a key, so a double tap or a retry never repeats an action ---
  valet: {
    work: () => call<ValetWork>("GET", "/api/valet/work"),
    checkIn: (eventId: number, key: string) =>
      call<Schemas["CheckInResponse"]>("POST", "/api/valet/check-in", { event_id: eventId }, key),
    checkOut: (key: string) => call<Schemas["CheckOutResponse"]>("POST", "/api/valet/check-out", undefined, key),
    availability: (available: boolean, key: string) =>
      call<Schemas["AvailabilityResponse"]>("POST", "/api/valet/availability", { available }, key),
    intake: (body: Schemas["ValetIntakeRequestRequest"], key: string) =>
      call<Schemas["ValetIntakeResponse"]>("POST", "/api/valet/intake", body, key),
    takeWaiting: (ticketId: number, key: string) =>
      call<Schemas["OutcomeResponse"]>("POST", `/api/valet/waiting/${ticketId}/take`, {}, key),
    photo: (ticketId: number, photo: Blob, key: string) => {
      const form = new FormData();
      form.append("photo", photo, "car.jpg");
      return callForm<Schemas["PhotoCountResponse"]>(`/api/valet/tickets/${ticketId}/photo`, form, key);
    },
    startParking: (ticketId: number, key: string) =>
      call<Schemas["OkResponse"]>("POST", `/api/valet/tickets/${ticketId}/start-parking`, {}, key),
    correctVehicle: (ticketId: number, body: Schemas["ValetVehicleRequestRequest"], key: string) =>
      call<Schemas["ValetVehicleResponse"]>("POST", `/api/valet/tickets/${ticketId}/vehicle`, body, key),
    correctPhone: (ticketId: number, body: Schemas["ValetPhoneRequestRequest"], key: string) =>
      call<Schemas["CorrectPhoneResponse"]>("POST", `/api/valet/tickets/${ticketId}/phone`, body, key),
    startOver: (ticketId: number, body: Schemas["StartOverRequestRequest"], key: string) =>
      call<Schemas["TicketStateResponse"]>("POST", `/api/valet/tickets/${ticketId}/start-over`, body, key),
    park: (ticketId: number, body: Schemas["ParkRequestRequest"], key: string) =>
      call<Schemas["TicketStateResponse"]>("POST", `/api/valet/tickets/${ticketId}/park`, body, key),
    offerShown: (taskId: number, key: string) =>
      call<Schemas["OfferShownResponse"]>("POST", `/api/valet/tasks/${taskId}/shown`, {}, key),
    accept: (taskId: number, key: string) => valetTask(taskId, "accept", key),
    decline: (taskId: number, key: string) => valetTask(taskId, "decline", key),
    take: (requestId: number, key: string) =>
      call<Schemas["OutcomeResponse"]>("POST", `/api/valet/requests/${requestId}/take`, {}, key),
    ready: (taskId: number, key: string) => valetTask(taskId, "ready", key),
    deliver: (taskId: number, key: string) => valetTask(taskId, "deliver", key),
    custodyAck: (taskId: number, key: string) =>
      call<Schemas["OkResponse"]>("POST", `/api/valet/tasks/${taskId}/custody-ack`, {}, key),
    moved: (taskId: number, body: Schemas["ParkRequestRequest"], key: string) =>
      call<Schemas["TicketStateResponse"]>("POST", `/api/valet/tasks/${taskId}/moved`, body, key),
  },
  dashboard: (eventId?: number) => call<Dashboard>("GET", `/api/dashboard${eventId ? `?event=${eventId}` : ""}`),
  // Not replay-stored on the server: the customer's number and a new password are never kept in a stored reply.
  contactCustomer: (ticketId: number) => call<Schemas["ContactResponse"]>("POST", `/api/tickets/${ticketId}/contact`),
  setPassword: (staffId: number, password: string) =>
    call<Schemas["IdResponse"]>("POST", `/api/staff/${staffId}/password`, { password }),
  /** The project page's team card: admins and the project's supervisors (ADR-0025). */
  projectTeam: (eventId: number, staffId: number, member: boolean, key: string) =>
    call<Schemas["IdResponse"]>("POST", `/api/events/${eventId}/team`, { staff_id: staffId, member }, key),
  setTeam: (staffId: number, eventId: number, member: boolean, key: string) =>
    call<Schemas["IdResponse"]>("POST", `/api/staff/${staffId}/team`, { event_id: eventId, member }, key),
  assistShift: (shiftId: number, on: boolean, reason: string, key: string) =>
    call<Schemas["ShiftResponse"]>("POST", `/api/shifts/${shiftId}/assist`, { on, reason }, key),
  logout: () => call<Schemas["OkResponse"]>("POST", "/api/auth/logout"),
  me: () => call<Me>("GET", "/api/auth/me"),
  events: () => call<EventSummary[]>("GET", "/api/events/"),
  /** Archived projects included (admins, ADR-0024). */
  allEvents: () => call<EventSummary[]>("GET", "/api/events/?archived=1"),
  live: (eventId: number) => call<LiveSnapshot>("GET", `/api/events/${eventId}/live`),
  teamWork: (eventId: number) => call<Schemas["TeamWork"]>("GET", `/api/events/${eventId}/team-work`),
  /** ADR-0031: the supervisor takes a car in at the entrance; it waits for a valet. */
  registerCar: (eventId: number, body: Schemas["ValetIntakeRequestRequest"], key: string) =>
    call<Schemas["ValetIntakeResponse"]>("POST", `/api/events/${eventId}/intake`, body, key),
  ticket: (ticketId: number) => call<TicketDetail>("GET", `/api/tickets/${ticketId}`),
  ackAlert: (alertId: number, key: string) =>
    call<Schemas["AlertAckResponse"]>("POST", `/api/alerts/${alertId}/ack`, {}, key),
  startShift: (eventId: number, staffId: number, key: string) =>
    call<Schemas["ShiftResponse"]>("POST", `/api/events/${eventId}/shifts`, { staff_id: staffId }, key),
  endShift: (shiftId: number, key: string) =>
    call<Schemas["ShiftResponse"]>("POST", `/api/shifts/${shiftId}/end`, {}, key),
  ticketAction: (ticketId: number, action: string, body: Record<string, unknown>, key: string) =>
    call<Record<string, unknown>>("POST", `/api/tickets/${ticketId}/${action}`, body, key),
  searchTickets: (eventId: number, q: string) =>
    call<Schemas["TicketSearchRow"][]>("GET", `/api/events/${eventId}/tickets?q=${encodeURIComponent(q)}`),
  outages: () => call<Schemas["OutageStatus"]>("GET", "/api/outages"),
  declareOutage: (reason: string, key: string) =>
    call<Schemas["IdResponse"]>("POST", "/api/outages/whatsapp/declare", { reason }, key),
  relayPhoto: (ticketId: number, photo: File, confirmedVia: string, key: string) => {
    const form = new FormData();
    form.append("photo", photo);
    form.append("confirmed_via", confirmedVia);
    return callForm<Schemas["OkResponse"]>(`/api/tickets/${ticketId}/relay-intake-photo`, form, key);
  },
  reportOutage: (eventId: number, reason: string, key: string) =>
    call<Schemas["OkResponse"]>("POST", `/api/events/${eventId}/outages/report`, { reason }, key),
  endOutage: (reason: string, key: string) =>
    call<Schemas["IdResponse"]>("POST", "/api/outages/whatsapp/end", { reason }, key),
  recordSystemOutage: (eventId: number, body: Schemas["SystemOutageRequestRequest"], key: string) =>
    call<Schemas["IdResponse"]>("POST", `/api/events/${eventId}/outages/system`, body, key),
  people: (eventId: number) => call<Schemas["PersonRow"][]>("GET", `/api/events/${eventId}/people`),
  intakeOnBehalf: (eventId: number, body: Schemas["IntakeOnBehalfRequestRequest"], key: string) =>
    call<Schemas["IdResponse"]>("POST", `/api/events/${eventId}/intake-on-behalf`, body, key),
  reconcileIntake: (eventId: number, body: Schemas["ReconcileIntakeRequestRequest"], key: string) =>
    call<Schemas["IdResponse"]>("POST", `/api/events/${eventId}/reconcile-intake`, body, key),
  incidents: (eventId: number) => call<Schemas["IncidentSummary"][]>("GET", `/api/events/${eventId}/incidents`),
  incident: (id: number) => call<Schemas["IncidentDetail"]>("GET", `/api/incidents/${id}`),
  incidentNote: (id: number, text: string, key: string) =>
    call<Schemas["IdResponse"]>("POST", `/api/incidents/${id}/notes`, { text }, key),
  incidentResolve: (id: number, outcome: string, key: string) =>
    call<Schemas["IdResponse"]>("POST", `/api/incidents/${id}/resolve`, { outcome }, key),
  staff: () => call<Schemas["StaffRow"][]>("GET", "/api/staff"),
  createStaff: (body: Schemas["CreateStaffRequestRequest"], key: string) =>
    call<Schemas["IdResponse"]>("POST", "/api/staff", body, key),
  staffAction: (id: number, action: "role" | "deactivate" | "reactivate", body: Record<string, unknown>, key: string) =>
    call<Schemas["IdResponse"]>("POST", `/api/staff/${id}/${action}`, body, key),
  // WhatsApp front desk requests (ADR-0020).
  requestsSummary: () => call<Schemas["RequestsSummary"]>("GET", "/api/requests/summary"),
  bookings: () => call<Schemas["BookingRow"][]>("GET", "/api/requests/bookings"),
  bookingStatus: (id: number, status: "NEW" | "CONTACTED" | "DECLINED", key: string, notifyCustomer = true) =>
    call<Schemas["IdResponse"]>("POST", `/api/requests/bookings/${id}/status`,
      { status, notify_customer: notifyCustomer }, key),
  convertBooking: (id: number, body: Schemas["ConvertBookingRequestRequest"], key: string) =>
    call<Schemas["IdResponse"]>("POST", `/api/requests/bookings/${id}/convert`, body, key),
  carHelp: () => call<Schemas["CarHelpRow"][]>("GET", "/api/requests/car-help"),
  moveTicket: (id: number, reason: string, identityChecked: boolean, key: string) =>
    call<Schemas["IdResponse"]>("POST", `/api/requests/car-help/${id}/move`, { reason, identity_checked: identityChecked }, key),
  rejectCarHelp: (id: number, reason: string, key: string) =>
    call<Schemas["IdResponse"]>("POST", `/api/requests/car-help/${id}/reject`, { reason }, key),
  conversations: () => call<Schemas["ConversationRow"][]>("GET", "/api/requests/conversations"),
  conversation: (id: number) => call<Schemas["ConversationDetail"]>("GET", `/api/requests/conversations/${id}`),
  replyConversation: (id: number, text: string, key: string) =>
    call<Schemas["IdResponse"]>("POST", `/api/requests/conversations/${id}/reply`, { text }, key),
  closeConversation: (id: number, key: string) =>
    call<Schemas["IdResponse"]>("POST", `/api/requests/conversations/${id}/close`, {}, key),
  requestContact: (kind: "bookings" | "car-help" | "conversations", id: number) =>
    call<Schemas["ContactResponse"]>("POST", `/api/requests/${kind}/${id}/contact`),
  frontDesk: () => call<Schemas["FrontDeskEntry"]>("GET", "/api/front-desk"),
  publicContact: () => call<Schemas["FrontDeskEntry"]>("GET", "/api/public/contact"),
  publicBooking: (body: Schemas["PublicBookingRequestRequest"]) =>
    call<Schemas["PublicBookingReceived"]>("POST", "/api/public/booking", body),
  // Places and projects (ADR-0019): a place's defaults; a project's own changes over its place.
  venues: () => call<Schemas["VenueRow"][]>("GET", "/api/venues"),
  /** The coordinates in a Google Maps link, a share link from the app included (ADR-0027). Changes nothing. */
  resolveMapLink: (url: string) => call<Schemas["LatLng"]>("POST", "/api/maps/resolve", { url }),
  /** Archived places included (ADR-0024). */
  allVenues: () => call<Schemas["VenueRow"][]>("GET", "/api/venues?archived=1"),
  placeRemoval: (venueId: number) => call<Schemas["RemovalCheck"]>("GET", `/api/venues/${venueId}/removal`),
  removePlace: (venueId: number, key: string) =>
    call<Schemas["RemovalResult"]>("POST", `/api/venues/${venueId}/removal`, {}, key),
  restorePlace: (venueId: number, key: string) =>
    call<Schemas["IdResponse"]>("POST", `/api/venues/${venueId}/restore`, {}, key),
  projectRemoval: (eventId: number) => call<Schemas["RemovalCheck"]>("GET", `/api/events/${eventId}/removal`),
  removeProject: (eventId: number, key: string) =>
    call<Schemas["RemovalResult"]>("POST", `/api/events/${eventId}/removal`, {}, key),
  restoreProject: (eventId: number, key: string) =>
    call<Schemas["IdResponse"]>("POST", `/api/events/${eventId}/restore`, {}, key),
  projectDetails: (eventId: number, body: Schemas["UpdateProjectRequestRequest"], key: string) =>
    call<Schemas["IdResponse"]>("POST", `/api/events/${eventId}/details`, body, key),
  createPlace: (body: Schemas["CreatePlaceRequestRequest"], key: string) =>
    call<Schemas["IdResponse"]>("POST", "/api/venues", body, key),
  updatePlace: (venueId: number, body: Schemas["UpdatePlaceRequestRequest"], key: string) =>
    call<Schemas["IdResponse"]>("POST", `/api/venues/${venueId}`, body, key),
  venueZone: (venueId: number, body: Schemas["ZoneRequestRequest"], key: string) =>
    call<Schemas["IdResponse"]>("POST", `/api/venues/${venueId}/zones`, body, key),
  updateZone: (zoneId: number, body: Schemas["ZoneUpdateRequestRequest"], key: string) =>
    call<Schemas["IdResponse"]>("POST", `/api/zones/${zoneId}`, body, key),
  placeTimings: (venueId: number, timings: Record<string, number | null>, key: string) =>
    call<Schemas["OkResponse"]>("POST", `/api/venues/${venueId}/timings`, { timings }, key),
  placeTemplates: (venueId: number, overrides: Record<string, Schemas["TemplateCopyInRequest"] | null>, key: string) =>
    call<Schemas["OkResponse"]>("POST", `/api/venues/${venueId}/templates`, { overrides }, key),
  projectSettings: (eventId: number) => call<Schemas["ProjectSettings"]>("GET", `/api/events/${eventId}/settings`),
  projectPickup: (eventId: number, body: Schemas["PickupRequestRequest"], key: string) =>
    call<Schemas["OkResponse"]>("POST", `/api/events/${eventId}/pickup`, body, key),
  projectTimings: (eventId: number, timings: Record<string, number | null>, key: string) =>
    call<Schemas["OkResponse"]>("POST", `/api/events/${eventId}/timings`, { timings }, key),
  projectTemplates: (eventId: number, overrides: Record<string, Schemas["TemplateCopyInRequest"] | null>, key: string) =>
    call<Schemas["OkResponse"]>("POST", `/api/events/${eventId}/templates`, { overrides }, key),
  projectZone: (eventId: number, body: Schemas["ZoneRequestRequest"], key: string) =>
    call<Schemas["IdResponse"]>("POST", `/api/events/${eventId}/zones`, body, key),
  projectZoneHidden: (eventId: number, zoneId: number, hidden: boolean, key: string) =>
    call<Schemas["OkResponse"]>("POST", `/api/events/${eventId}/zones/${zoneId}/hidden`, { hidden }, key),
  venueCentre: (venueId: number, body: Schemas["VenueCentreRequestRequest"], key: string) =>
    call<Schemas["IdResponse"]>("POST", `/api/venues/${venueId}/map-centre`, body, key),
  mapsConfig: () => call<Schemas["MapsConfig"]>("GET", "/api/maps/config"),
  vehicleCatalogue: () => call<Schemas["VehicleCatalogue"]>("GET", "/api/vehicles/catalogue"),
  createEvent: (body: Schemas["CreateEventRequestRequest"], key: string) =>
    call<Schemas["IdResponse"]>("POST", "/api/events", body, key),
  closeEvent: (id: number, key: string) => call<Schemas["IdResponse"]>("POST", `/api/events/${id}/close`, {}, key),
  report: (eventId: number) => call<Schemas["EventReport"]>("GET", `/api/events/${eventId}/report`),
  openingCheck: (eventId: number) => call<Schemas["OpeningCheck"]>("GET", `/api/events/${eventId}/opening-check`),
  deadLetters: () => call<Schemas["DeadLetter"][]>("GET", "/api/ops/dead-letters"),
  replay: (id: number, key: string) => call<Schemas["OkResponse"]>("POST", `/api/ops/dead-letters/${id}/replay`, {}, key),
  carryover: () => call<Schemas["CarryoverRow"][]>("GET", "/api/carryover"),
  config: () => call<Schemas["ConfigResponse"]>("GET", "/api/config"),
  // Every settings save names the version it was based on; a stale one is refused (409 stale_settings).
  saveTimings: (timings: Record<string, number>, version: number, key: string) =>
    call<Schemas["OkResponse"]>("POST", "/api/config/timings", { timings, version }, key),
  saveRetention: (retention_days: Record<string, number>, version: number, key: string) =>
    call<Schemas["OkResponse"]>("POST", "/api/config/retention", { retention_days, version }, key),
  saveTemplates: (overrides: Record<string, Schemas["TemplateCopyRequest"] | null>, version: number, key: string) =>
    call<Schemas["OkResponse"]>("POST", "/api/config/templates", { overrides, version }, key),
  applyRetention: (key: string) => call<Schemas["RetentionResult"]>("POST", "/api/retention/apply", {}, key),
  whatsapp: () => call<Schemas["WhatsAppIntegration"]>("GET", "/api/integrations/whatsapp"),
  // CSV downloads are plain links (the JSON client cannot read text/csv).
  exportUrl: (eventId: number, kind: "tickets" | "guest-phones") => `/api/events/${eventId}/export/${kind}.csv`,
};
