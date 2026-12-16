import { type FormEvent, useRef, useState } from "react";

import { ApiError, api, newKey, type Schemas } from "../api/client";
import { navigate } from "../router";
import { PhoneField } from "./PhoneField";
import { mapsLink } from "../valet/Location";
import type { CountryCode } from "libphonenumber-js/min";
import { useT, type StringKey } from "../strings";
import { usePoll } from "../usePoll";
import { currentZone, venueClock, venueHM } from "../venueTime";
import { Icon } from "./Icon";
import { Id, LoadFailed, SkeletonRows, StatusPill } from "./States";

type Field = { name: string; label: StringKey; kind: "text" | "textarea" | "number" | "staff" | "check" | "select" | "hold" | "phone"
    | "datetime" | "valet" | "verifier";
  options?: [string, StringKey][]; required?: boolean; initial?: boolean; max?: number };

const INCIDENT_CATEGORIES = ["missing_vehicle", "key_issue", "damage", "identity_dispute", "notification_failure",
  "operational_delay", "complaint"] as const;
const REASON: Field = { name: "reason", label: "reason", kind: "textarea", required: true };
const VIA: Field = { name: "confirmed_via", label: "confirmedVia", kind: "select", required: true,
  options: [["in_person", "via_in_person"], ["radio", "via_radio"]] };

const MESSAGE_TONE: Record<string, "success" | "warning" | "danger" | "neutral" | "info"> = {
  queued: "neutral", sent: "info", delivered: "success", read: "success", failed: "danger", unknown: "warning",
  not_sent: "neutral" };

// Each action maps to a console command; the server re-checks permission, scope and state.
const ACTIONS: Record<string, { endpoint: string; hint?: StringKey; fields: Field[]; destructive?: boolean }> = {
  cancel: { endpoint: "cancel", hint: "action_cancel_hint", destructive: true, fields: [
    { name: "guest_has_vehicle_and_keys", label: "guestHasCar", kind: "check", required: true },
    { name: "reason", label: "reason", kind: "textarea", required: true }] },
  withdraw: { endpoint: "withdraw", hint: "action_withdraw_hint", destructive: true, fields: [
    { name: "reason", label: "reason", kind: "textarea", required: true }] },
  withdraw_with_custody: { endpoint: "withdraw-with-custody", hint: "action_withdraw_with_custody_hint", destructive: true,
    fields: [{ name: "zone_code", label: "zone", kind: "text", required: true },
      { name: "detail", label: "spot", kind: "text" }, { name: "hook_number", label: "hook", kind: "number", required: true },
      { name: "reason", label: "reason", kind: "textarea", required: true }] },
  custody_transfer: { endpoint: "custody-transfer", hint: "action_custody_transfer_hint", fields: [
    { name: "to_staff_id", label: "toStaff", kind: "staff", required: true },
    { name: "vehicle_location", label: "vehicleWhere", kind: "text", required: true },
    { name: "key_location", label: "keyWhere", kind: "text", required: true },
    { name: "reason", label: "reason", kind: "textarea", required: true }] },
  intake_transfer: { endpoint: "intake-transfer", fields: [
    { name: "to_staff_id", label: "toStaff", kind: "staff", required: true },
    { name: "reason", label: "reason", kind: "textarea", required: true }] },
  correct_phone: { endpoint: "correct-phone", hint: "action_correct_phone_hint", fields: [
    { name: "phone", label: "newPhone", kind: "phone", required: true },
    { name: "reason", label: "reason", kind: "textarea", required: true }] },
  resend_ticket: { endpoint: "resend-ticket", hint: "action_resend_ticket_hint", fields: [] },
  confirm_receipt: { endpoint: "confirm-receipt", fields: [
    { name: "received", label: "received", kind: "check" }] },
  except_intake: { endpoint: "except-intake", fields: [
    { name: "kind", label: "kind", kind: "select", options: [["photos", "kind_photos"], ["vehicle", "kind_vehicle"]], required: true },
    { name: "reason", label: "reason", kind: "textarea", required: true }] },
  open_incident: { endpoint: "open-incident", hint: "action_open_incident_hint", fields: [
    { name: "category", label: "category", kind: "select", required: true,
      options: INCIDENT_CATEGORIES.map((c) => [c, `cat_${c}` as StringKey]) },
    { name: "description", label: "description", kind: "textarea", required: true, max: 2000 }] },
  place_hold: { endpoint: "place-hold", hint: "action_place_hold_hint", destructive: true, fields: [
    { name: "blocks_dispatch", label: "blocksDispatch", kind: "check", initial: true },
    { name: "blocks_handover", label: "blocksHandover", kind: "check", initial: true }, REASON] },
  clear_hold: { endpoint: "clear-hold", hint: "action_clear_hold_hint", fields: [
    { name: "hold_id", label: "hold", kind: "hold", required: true }, REASON] },
  assisted_request: { endpoint: "assisted-request", hint: "action_assisted_request_hint", fields: [REASON] },
  assisted_handover: { endpoint: "assisted-handover", hint: "action_assisted_handover_hint", fields: [
    { name: "method", label: "verification", kind: "select", required: true, options: [
      ["in_person_check", "method_in_person_check"], ["known_guest", "method_known_guest"], ["other", "method_other"]] },
    REASON] },
  offer_to: { endpoint: "offer-to", hint: "action_offer_to_hint", fields: [
    { name: "valet_id", label: "toStaff", kind: "staff", required: true }] },
  offer_parking: { endpoint: "offer-parking", hint: "action_offer_parking_hint", fields: [
    { name: "valet_id", label: "toStaff", kind: "staff", required: true }] },
  relocate_start: { endpoint: "relocate-start", hint: "action_relocate_start_hint", fields: [
    { name: "to_staff_id", label: "toStaff", kind: "staff", required: true }, REASON] },
  relocate_complete: { endpoint: "relocate-complete", hint: "action_relocate_complete_hint", fields: [
    { name: "zone_code", label: "zone", kind: "text", required: true }, { name: "detail", label: "spot", kind: "text" },
    { name: "hook_number", label: "hook", kind: "number", required: true },
    { name: "confirmed_via", label: "confirmedVia", kind: "select", required: true,
      options: [["in_person", "via_in_person"], ["radio", "via_radio"]] }] },
  relay_accept: { endpoint: "relay-accept", hint: "action_relay_accept_hint", fields: [VIA] },
  relay_parked: { endpoint: "relay-parked", hint: "action_relay_parked_hint", fields: [
    { name: "valet_id", label: "responsibleValet", kind: "valet", required: true },
    { name: "zone_code", label: "zone", kind: "text", required: true }, { name: "detail", label: "spot", kind: "text" },
    { name: "hook_number", label: "hook", kind: "number", required: true }, VIA] },
  relay_ready: { endpoint: "relay-ready", hint: "action_relay_ready_hint", fields: [VIA] },
  relay_custody_ack: { endpoint: "relay-custody-ack", hint: "action_relay_custody_ack_hint", fields: [VIA] },
  reconcile_handover: { endpoint: "reconcile-handover", hint: "action_reconcile_handover_hint", destructive: true,
    fields: [{ name: "occurred_at_local", label: "occurredAt", kind: "datetime", required: true },
      { name: "delivered_by_id", label: "deliveredBy", kind: "valet", required: true },
      { name: "verified_by_id", label: "verifiedBy", kind: "verifier", required: true },
      { name: "method", label: "verification", kind: "select", required: true, options: [
        ["in_person_check", "method_in_person_check"], ["known_guest", "method_known_guest"], ["other", "method_other"]] },
      { name: "evidence", label: "evidence", kind: "textarea", required: true, max: 2000 }, REASON] },
  relocate_cancel: { endpoint: "relocate-cancel", hint: "action_relocate_cancel_hint", destructive: true, fields: [
    { name: "car_returned", label: "carReturned", kind: "check" }, REASON] },
  propose_unclaimed: { endpoint: "propose-unclaimed", hint: "action_propose_unclaimed_hint", fields: [
    { name: "custodian", label: "custodian", kind: "text", required: true },
    { name: "plan", label: "plan", kind: "textarea", required: true, max: 2000 }] },
  approve_unclaimed: { endpoint: "approve-unclaimed", hint: "action_approve_unclaimed_hint", fields: [] },
  release_carryover: { endpoint: "release-carryover", hint: "action_release_carryover_hint", fields: [
    { name: "method", label: "method", kind: "select", required: true, options: [
      ["collected_verified", "release_collected_verified"], ["moved_to_storage", "release_moved_to_storage"],
      ["other", "release_other"]] },
    { name: "note", label: "note", kind: "textarea", required: true, max: 2000 }] },
};

/** Relayed intake photo (declared WhatsApp outage): taken with this device's camera, kept as intake evidence. */
function RelayPhoto({ ticketId, count, disabled, onDone }: { ticketId: number; count: number; disabled: boolean;
  onDone: () => void }) {
  const { t, error } = useT();
  const [file, setFile] = useState<File | null>(null);
  const [via, setVia] = useState("");
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);
  const key = useRef(newKey());
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!file || !via) return setProblem(error("invalid_input"));
    setBusy(true);
    setProblem("");
    try {
      await api.relayPhoto(ticketId, file, via, key.current);
      key.current = newKey();
      setFile(null);
      onDone();
    } catch (err) {
      setProblem(error(err instanceof ApiError ? err.code : "generic"));
    } finally {
      setBusy(false);
    }
  }
  return (
    <form className="action-form" onSubmit={submit} noValidate>
      <p className="muted">{t("action_relay_intake_photo_hint")} ({t("photos")}: {count})</p>
      <label className="field"><span>{t("photo")}</span>
        <input type="file" accept="image/jpeg,image/png,image/webp" capture="environment"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)} /></label>
      <label className="field"><span>{t("confirmedVia")}</span>
        <select value={via} onChange={(e) => setVia(e.target.value)}>
          <option value="">—</option>
          <option value="in_person">{t("via_in_person")}</option>
          <option value="radio">{t("via_radio")}</option>
        </select></label>
      {problem ? <p className="form-error" role="alert">{problem}</p> : null}
      <button type="submit" className="btn btn-primary" data-mutation disabled={disabled || busy}>
        {t("action_relay_intake_photo")}
      </button>
    </form>
  );
}

function ActionForm({ action, ticketId, team, holds, people, disabled, onDone }: { action: string; ticketId: number;
  team: Schemas["TeamMember"][]; holds: Schemas["HoldBrief"][]; people: Schemas["PersonRow"][]; disabled: boolean;
  onDone: () => void }) {
  const { t, error } = useT();
  const spec = ACTIONS[action];
  const [values, setValues] = useState<Record<string, string | boolean>>(() =>
    Object.fromEntries(spec.fields.filter((f) => f.initial !== undefined).map((f) => [f.name, f.initial!])));
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);
  const key = useRef(newKey()); // stable across retries of this form (idempotent resubmit)

  async function submit(e: FormEvent) {
    e.preventDefault();
    const missing = spec.fields.find((f) => f.required && f.kind !== "check" && !String(values[f.name] ?? "").trim());
    if (missing) {
      setProblem(missing.name === "reason" ? t("reasonRequired") : error("invalid_input"));
      return;
    }
    setBusy(true);
    setProblem("");
    const body: Record<string, unknown> = {};
    for (const f of spec.fields) {
      const v = values[f.name];
      body[f.name] = f.kind === "check" ? Boolean(v)
        : ["number", "staff", "hold", "valet", "verifier"].includes(f.kind) ? Number(v) : String(v ?? "").trim();
      if (f.kind === "phone") body.guest_region = String(values[`${f.name}__region`] || "SA");
    }
    try {
      await api.ticketAction(ticketId, spec.endpoint, body, key.current);
      key.current = newKey();
      onDone();
    } catch (err) {
      if (err instanceof ApiError && err.code === "idempotency_mismatch") key.current = newKey();
      setProblem(error(err instanceof ApiError ? err.code : "generic"));
    } finally {
      setBusy(false);
    }
  }

  const set = (name: string, value: string | boolean) => setValues((v) => ({ ...v, [name]: value }));
  // A car to bring back or move needs a valet free for one; a registration needs a valet on duty who is not already
  // registering. A valet may hold one of each (ADR-0014); the server rechecks both.
  const registering = (m: Schemas["TeamMember"]) => [m.task, m.also].some((j) => j?.type === "INTAKE");
  const available = team.filter((m) => (action === "intake_transfer"
    ? m.status !== "unavailable" && !m.break_pending && !registering(m) : m.free_for_job));
  return (
    <form className="action-form" onSubmit={submit} noValidate>
      {spec.hint ? <p className="muted">{t(spec.hint)}</p> : null}
      {spec.fields.map((f) => f.kind === "phone" ? (
        <PhoneField key={f.name} id={`${action}-${f.name}`}
          value={{ raw: String(values[f.name] ?? ""), region: (values[`${f.name}__region`] || "SA") as CountryCode }}
          onChange={(p) => setValues((v) => ({ ...v, [f.name]: p.raw, [`${f.name}__region`]: p.region }))} />
      ) : (
        <label key={f.name} className={f.kind === "check" ? "check" : "field"}>
          {f.kind === "check" ? (
            <>
              <input type="checkbox" checked={Boolean(values[f.name])} onChange={(e) => set(f.name, e.target.checked)} />
              <span>{t(f.label)}</span>
            </>
          ) : (
            <>
              <span>{t(f.label)}{f.kind === "datetime" ? ` (${currentZone()})` : ""}</span>
              {f.kind === "textarea" ? (
                <textarea rows={2} maxLength={f.max ?? 200} value={String(values[f.name] ?? "")} onChange={(e) => set(f.name, e.target.value)} />
              ) : f.kind === "staff" ? (
                <select value={String(values[f.name] ?? "")} onChange={(e) => set(f.name, e.target.value)}>
                  <option value="">—</option>
                  {available.map((m) => <option key={m.staff_id} value={m.staff_id}>{m.name}</option>)}
                </select>
              ) : f.kind === "valet" || f.kind === "verifier" ? (
                <select value={String(values[f.name] ?? "")} onChange={(e) => set(f.name, e.target.value)}>
                  <option value="">—</option>
                  {people.filter((p) => (f.kind === "valet" ? p.role === "VALET" : p.role !== "VALET"))
                    .map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                </select>
              ) : f.kind === "datetime" ? (
                <input type="datetime-local" dir="ltr" value={String(values[f.name] ?? "")}
                  onChange={(e) => set(f.name, e.target.value)} />
              ) : f.kind === "hold" ? (
                <select value={String(values[f.name] ?? "")} onChange={(e) => set(f.name, e.target.value)}>
                  <option value="">—</option>
                  {holds.map((h) => <option key={h.id} value={h.id}>{h.reason}</option>)}
                </select>
              ) : f.kind === "select" ? (
                <select value={String(values[f.name] ?? "")} onChange={(e) => set(f.name, e.target.value)}>
                  <option value="">—</option>
                  {f.options!.map(([v, label]) => <option key={v} value={v}>{t(label)}</option>)}
                </select>
              ) : (
                <input dir={f.kind === "number" || f.name === "phone" ? "ltr" : undefined}
                  inputMode={f.kind === "number" ? "numeric" : f.name === "phone" ? "tel" : undefined}
                  value={String(values[f.name] ?? "")} onChange={(e) => set(f.name, e.target.value)} />
              )}
            </>
          )}
        </label>
      ))}
      {problem ? <p className="form-error" role="alert">{problem}</p> : null}
      <button type="submit" data-mutation className={`btn ${spec.destructive ? "btn-danger" : "btn-primary"}`} disabled={disabled || busy}>
        {t(`action_${action}` as StringKey)}
      </button>
    </form>
  );
}

/** Opens the customer's number on request (audited on the server) for a call or a WhatsApp chat from this device.
 *  The conversation happens outside Sallimha; the number stays in this component's memory only. */
function ContactCustomer({ ticketId }: { ticketId: number }) {
  const { t, error } = useT();
  const [phone, setPhone] = useState("");
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);
  if (phone) {
    return (
      <div className="contact-open" role="status">
        <p><span className="muted">{t("contactOpened")}</span> <a href={`tel:${phone}`} dir="ltr" className="phone-link"><Id>{phone}</Id></a></p>
        <div className="row-actions start">
          <a className="btn btn-secondary" href={`tel:${phone}`}><Icon name="user" /> {t("contactCall")}</a>
          <a className="btn btn-secondary" href={`https://wa.me/${phone.replace(/\D/g, "")}`} target="_blank" rel="noopener noreferrer">
            <Icon name="message" /> {t("contactWhatsApp")}</a>
          <button type="button" className="btn btn-quiet" onClick={() => setPhone("")}>{t("close")}</button>
        </div>
        <p className="muted small">{t("contactNote")}</p>
      </div>
    );
  }
  return (
    <>
      <button type="button" className="btn btn-secondary btn-block" disabled={busy} onClick={async () => {
        setBusy(true);
        setProblem("");
        try {
          setPhone((await api.contactCustomer(ticketId)).phone);
        } catch (err) {
          setProblem(error(err instanceof ApiError ? err.code : "generic"));
        } finally {
          setBusy(false);
        }
      }}>
        <Icon name="message" /> {t("contactCustomer")}
      </button>
      {problem ? <p className="form-error" role="alert">{problem}</p> : null}
    </>
  );
}

export function TicketPanel({ ticketId, eventId, team, disabled, onClose, onChanged }: { ticketId: number; eventId: number;
  team: Schemas["TeamMember"][]; disabled: boolean; onClose: () => void; onChanged: () => void }) {
  const { t, state, lang } = useT();
  const { data, error, refresh } = usePoll(() => api.ticket(ticketId), 5_000, [ticketId]);
  const people = usePoll(() => api.people(eventId), 60_000, [eventId]);
  const [open, setOpen] = useState<string | null>(null);
  const known = (a: string) => a === "relay_intake_photo" || Boolean(ACTIONS[a]);
  const primary = data?.primary_action && known(data.primary_action) ? data.primary_action : null;
  // Destructive choices (withdraw, cancel, safety hold…) come last and look destructive, never beside a routine one.
  const destructive = (a: string) => Boolean(ACTIONS[a]?.destructive);
  const others = (data?.allowed_actions ?? []).filter((a) => known(a) && a !== primary)
    .sort((a, b) => Number(destructive(a)) - Number(destructive(b)));

  /** An action is a button that opens its short form in place; the primary one is the large purple button.
   *  A render function, not a nested component: an open form must survive the panel's 5-second refresh. */
  function slot(action: string, isPrimary = false) {
    if (!data) return null;
    const onDone = () => { setOpen(null); void refresh(); onChanged(); };
    return (
      <div className="action" key={action}>
        <button type="button" className={`btn btn-block ${isPrimary ? "btn-primary btn-big"
          : destructive(action) ? "btn-danger-outline" : "btn-secondary"}`}
          aria-expanded={open === action} onClick={() => setOpen(open === action ? null : action)}>
          {t(`action_${action}` as StringKey)}
        </button>
        {open === action ? (action === "relay_intake_photo" ? (
          <RelayPhoto ticketId={ticketId} count={data.media.length} disabled={disabled} onDone={() => { void refresh(); onChanged(); }} />
        ) : (
          <ActionForm action={action} ticketId={ticketId} team={team} holds={data.holds} people={people.data ?? []}
            disabled={disabled} onDone={onDone} />
        )) : null}
      </div>
    );
  }

  return (
    <section className="card ticket-panel" aria-labelledby="ticket-h">
      <div className="panel-head">
        <h2 id="ticket-h">{t("ticket")} {data ? <Id>{data.ticket}</Id> : null}</h2>
        <button type="button" className="btn btn-quiet" onClick={onClose} aria-label={t("close")}>
          <Icon name="x" />
        </button>
      </div>
      {data === null ? (error ? <LoadFailed onRetry={refresh} /> : <SkeletonRows rows={4} />) : (
        <>
          <div className="pills">
            <StatusPill tone="info" icon="car" label={state(data.state)} />
            {data.guest_message ? (
              <StatusPill tone={MESSAGE_TONE[data.guest_message.status]} icon="message"
                label={`${t("msgLabel")}: ${t(`msg_${data.guest_message.status}` as StringKey)}`} />
            ) : null}
            {data.contact_state !== "UNCONFIRMED" ? (
              <StatusPill tone={data.contact_state === "CONFIRMED_IN_PERSON" ? "success" : "warning"}
                icon={data.contact_state === "CONFIRMED_IN_PERSON" ? "check" : "alert"} label={state(data.contact_state)} />
            ) : null}
            {data.request ? <StatusPill tone="neutral" icon="clock" label={state(data.request.state)} /> : null}
            {data.offered_to ? <StatusPill tone="warning" icon="user" label={<>{t("offeredTo")}: <bdi>{data.offered_to}</bdi></>} /> : null}
            {data.move ? (
              <StatusPill tone={data.move.status === "ACCEPTED" ? "info" : "warning"} icon="pin"
                label={<>{data.move.status === "ACCEPTED" ? t("moveAccepted") : t("moveOffered")}: <bdi>{data.move.valet}</bdi></>} />
            ) : null}
          </div>
          <dl className="facts">
            <div><dt>{t("vehicle")}</dt><dd>{data.vehicle}</dd></div>
            <div><dt>{t("phone")}</dt><dd><Id>{data.phone_masked ?? "—"}</Id></dd></div>
            <div><dt>{t("location")}</dt><dd>
              <Id>{data.place ? [data.place.zone, data.place.floor, data.place.spot].filter(Boolean).join(" · ") : data.location || "—"}</Id>
              {data.place?.note ? <span className="block muted">{data.place.note}</span> : null}
              {data.place?.pin ? (
                <a className="block" href={mapsLink(data.place.pin)} target="_blank" rel="noopener noreferrer">
                  {t("openInMaps")}</a>
              ) : null}
            </dd></div>
            <div><dt>{t("key")}</dt><dd><Id>{data.hook ?? "—"}</Id></dd></div>
            <div><dt>{t("registeredBy")}</dt><dd>{data.registered_by}</dd></div>
            <div><dt>{t("parkedBy")}</dt><dd>{data.parked_by ?? "—"}</dd></div>
            <div><dt>{t("owner")}</dt><dd>{data.assignee ?? t("unassigned")}</dd></div>
            <div><dt>{t("photos")}</dt><dd>{data.media.length}</dd></div>
          </dl>
          {data.holds.length ? (
            <ul className="rows" aria-label={t("holds")}>{data.holds.map((h) => (
              <li key={h.id} className="row attention-critical">
                <StatusPill tone="danger" icon="shield" label={t("hold")} />
                <span>{h.reason}</span>
                <span className="row-meta">
                  {[h.blocks_dispatch ? t("blocksDispatch") : "", h.blocks_handover ? t("blocksHandover") : ""].filter(Boolean).join(" · ")}
                </span>
              </li>
            ))}</ul>
          ) : null}
          {data.incidents.length ? (
            <ul className="rows" aria-label={t("incidents")}>{data.incidents.map((i) => (
              <li key={i.id}>
                <a className="row row-link-plain" href={`/events/${eventId}/incidents/${i.id}`}
                  onClick={(e) => { e.preventDefault(); navigate(`/events/${eventId}/incidents/${i.id}`); }}>
                  <StatusPill tone={i.status === "RESOLVED" ? "neutral" : "warning"} icon="alert" label={t(`cat_${i.category}` as StringKey)} />
                  <span className="row-meta">{state(i.status)}</span>
                </a>
              </li>
            ))}</ul>
          ) : null}
          {data.guest_messages.length ? (
            <section className="guest-messages" aria-labelledby="gm-h">
              <h3 id="gm-h"><Icon name="message" /> {t("customerMessages")}</h3>
              <ul>{data.guest_messages.map((m, i) => (
                <li key={i}><span className="muted"><Id>{venueHM(m.received_at, lang)}</Id></span> <bdi>{m.text}</bdi></li>
              ))}</ul>
            </section>
          ) : null}
          {data.can_contact ? <ContactCustomer ticketId={ticketId} /> : null}
          <div className="actions">
            {primary ? slot(primary, true) : (
              <p className="muted" data-testid="nothing-to-do">{data.allowed_actions.length ? t("nothingToDo") : t("noActions")}</p>
            )}
            {others.length ? (
              <details className="disclosure more-actions" open={open !== null && open !== primary}>
                <summary>{t("moreActions")} <span className="count-badge"><Id>{others.length}</Id></span></summary>
                <div className="actions">{others.map((a) => slot(a))}</div>
              </details>
            ) : null}
          </div>
          <details className="timeline">
            <summary>{t("timeline")} ({data.timeline.length})</summary>
            <ol>{data.timeline.map((e, i) => <li key={i}><Id>{venueClock(e.at, "en")}</Id> {e.action}</li>)}</ol>
          </details>
        </>
      )}
    </section>
  );
}
