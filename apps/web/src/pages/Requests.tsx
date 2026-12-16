import { type FormEvent, useEffect, useState } from "react";

import { api, isAdmin, type Me, type Schemas } from "../api/client";
import { Icon } from "../components/Icon";
import { MapPicker, type Pin } from "../components/MapPicker";
import { Empty, Id, PageData, StaleBanner, StatusPill } from "../components/States";
import { REQUESTS_CHANGED, requestsChanged } from "../requestsChanged";
import { navigate } from "../router";
import { useT, type StringKey } from "../strings";
import { useCommand } from "../useCommand";
import { usePoll } from "../usePoll";
import { venueTime } from "../venueTime";

type Tab = "conversations" | "carHelp" | "bookings";
const TABS: Tab[] = ["conversations", "carHelp", "bookings"];
const changed = requestsChanged;
type Kind = "bookings" | "car-help" | "conversations";

/** Venue time, Gregorian, like every other console page (venueTime). */
function when(iso: string | null | undefined, lang: string) {
  return iso ? venueTime(iso, lang) : "";
}

/** A form booking's date in words, Gregorian (the form's calendar); a typed one as typed. */
function bookingDate(b: Schemas["BookingRow"], lang: string) {
  if (!b.event_date) return b.date_text;
  return new Date(`${b.event_date}T12:00:00Z`).toLocaleDateString(lang === "ar" ? "ar-SA-u-nu-latn-ca-gregory" : "en-GB",
    { timeZone: "UTC", weekday: "long", day: "numeric", month: "long", year: "numeric" });
}

/** The day the event ends, when after midnight (2026-12-16): "صباح الأربعاء 16 ديسمبر", or "اليوم التالي" without a date. */
function bookingEndDay(b: Schemas["BookingRow"], lang: string, nextDay: string, morning: string) {
  if (!b.event_date) return nextDay;
  const d = new Date(`${b.event_date}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + 1);
  const day = d.toLocaleDateString(lang === "ar" ? "ar-SA-u-nu-latn-ca-gregory" : "en-GB",
    { timeZone: "UTC", weekday: "long", day: "numeric", month: "long" });
  return b.end_time && b.end_time < "12:00" ? `${morning} ${day}` : day;
}

/** The shared WhatsApp pin: its name or address, and a link that opens it in Google Maps (no key needed). */
function MapLink({ loc }: { loc: Schemas["SharedLocation"] | null }) {
  const { t } = useT();
  if (!loc) return null;
  const label = [loc.name, loc.address].filter(Boolean).join(" · ");
  return (
    <span className="map-link">
      {label ? <bdi>{label}</bdi> : null}
      <a href={loc.maps_url} target="_blank" rel="noopener noreferrer"><Icon name="pin" /> {t("openInMaps")}</a>
    </span>
  );
}

/** "Back" points the way the page reads: right in Arabic, left in English. */
const back = (lang: string) => (lang === "ar" ? "→" : "←");

/** The full number, opened on request (audited server-side), with a Call link. */
function ShowNumber({ kind, id }: { kind: Kind; id: number }) {
  const { t, error } = useT();
  const [phone, setPhone] = useState("");
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);
  if (phone) return <a className="btn btn-secondary" href={`tel:${phone}`} dir="ltr"><Icon name="send" /> {phone}</a>;
  return (
    <>
      <button type="button" className="btn btn-quiet" disabled={busy} onClick={async () => {
        setBusy(true);
        setProblem("");
        try { setPhone((await api.requestContact(kind, id)).phone); }  // each opening is audited: one per tap
        catch (err) { setProblem(error((err as { code?: string }).code ?? "generic")); }
        finally { setBusy(false); }
      }}>{t("showNumber")}</button>
      {problem ? <p className="form-error span-all" role="alert">{problem}</p> : null}
    </>
  );
}

// --- customer service ------------------------------------------------------------------------------------------------

const RATING_TONE = { EXCELLENT: "success", OKAY: "warning", POOR: "danger" } as const;

/** The customer's optional rating after the conversation ended, when they gave one. */
function RatingPill({ rating }: { rating: Schemas["ConversationRow"]["rating"] }) {
  const { t } = useT();
  if (!rating) return null;
  return <StatusPill tone={RATING_TONE[rating]} icon="check" label={`${t("ratingLabel")}: ${t(`rating${rating}`)}`} />;
}

function ConversationView({ id, onBack }: { id: number; onBack: () => void }) {
  const { t, lang } = useT();
  const poll = usePoll(() => api.conversation(id), 10_000, [id]);
  const [text, setText] = useState("");
  const reply = useCommand();
  const close = useCommand();
  function send(e: FormEvent) {
    e.preventDefault();
    if (!text.trim() || reply.busy) return;
    // One idempotency key per intended reply: a double tap or a retry never sends the customer the text twice.
    void reply.run((key) => api.replyConversation(id, text.trim(), key), () => { setText(""); changed(); void poll.refresh(); });
  }
  const source = (m: Schemas["ConversationMessage"]) => m.source === "CUSTOMER" ? t("fromCustomer")
    : m.source === "BUSINESS_APP" ? t("fromBusinessApp") : (m.staff_name ?? t("fromApp"));
  return (
    <section className="card" aria-labelledby="conv-h" data-testid="conversation">
      <p><button type="button" className="btn btn-quiet" onClick={onBack}>{back(lang)} {t("conversationsTab")}</button></p>
      <PageData poll={poll}>
        {(c) => (
          <>
            <h2 id="conv-h"><Icon name="message" /> <Id>{c.phone_masked}</Id></h2>
            <p className="row-actions start">
              <StatusPill tone={c.status === "OPEN" ? "success" : "neutral"} icon={c.status === "OPEN" ? "message" : "check"}
                label={c.status === "OPEN" ? t("conversationOpen") : t("conversationClosed")} />
              <ShowNumber kind="conversations" id={c.id} />
              <RatingPill rating={c.rating} />
            </p>
            {c.rating_note ? <p><span className="who">{t("ratingNote")}:</span> <bdi>{c.rating_note}</bdi></p> : null}
            {c.messages.length === 0 ? <Empty text={t("noConversations")} /> : null}
            <ol className="thread">
              {c.messages.map((m) => (
                <li key={m.id} className={m.source === "CUSTOMER" ? "from-customer" : "from-team"}>
                  <span className="who">{source(m)} · {when(m.created_at, lang)}</span>
                  <bdi>{m.text}</bdi>
                </li>
              ))}
            </ol>
            {c.status === "OPEN" ? (
              c.window_open ? (
                <form className="form-grid" onSubmit={send} noValidate>
                  <label className="field span-all"><span>{t("replyLabel")}</span>
                    <textarea rows={3} maxLength={2000} value={text} onChange={(e) => setText(e.target.value)} /></label>
                  {reply.problem ? <p className="form-error span-all" role="alert">{reply.problem}</p> : null}
                  <div className="span-all row-actions start">
                    <button type="submit" className="btn btn-primary" disabled={reply.busy || !text.trim()}>
                      <Icon name="send" /> {t("sendReply")}
                    </button>
                  </div>
                </form>
              ) : <p className="notice" role="status">{t("windowClosed")}</p>
            ) : null}
            {c.status === "OPEN" ? (
              <p>
                <button type="button" className="btn btn-danger-outline" data-mutation disabled={close.busy}
                  onClick={() => close.run((key) => api.closeConversation(c.id, key), () => { changed(); void poll.refresh(); })}>
                  {t("closeConversation")}
                </button>
              </p>
            ) : null}
            {close.problem ? <p className="form-error" role="alert">{close.problem}</p> : null}
          </>
        )}
      </PageData>
    </section>
  );
}

/** The list, or one conversation (the list stops polling while a conversation is open). */
function Conversations() {
  const [open, setOpen] = useState<number | null>(null);
  return open !== null ? <ConversationView id={open} onBack={() => setOpen(null)} /> : <ConversationList onOpen={setOpen} />;
}

function ConversationList({ onOpen }: { onOpen: (id: number) => void }) {
  const { t, lang } = useT();
  const poll = usePoll(api.conversations, 15_000, []);
  return (
    <section className="card" aria-labelledby="convs-h">
      <h2 id="convs-h"><Icon name="message" /> {t("conversationsTab")}</h2>
      <StaleBanner show={poll.stale} />
      <PageData poll={poll}>
        {(rows) => (
          <>
            {rows.length === 0 ? <Empty text={t("noConversations")} /> : null}
            <ul className="rows">
              {rows.map((c) => (
                <li key={c.id} className={`row ${c.awaiting_reply ? "is-waiting" : c.status === "OPEN" ? "" : "is-disabled"}`}
                  data-testid={`conversation-${c.id}`}>
                  <span className="row-title"><Id>{c.phone_masked}</Id></span>
                  {c.awaiting_reply ? <StatusPill tone="warning" icon="alert" label={t("waitingReply")} /> : (
                    <StatusPill tone={c.status === "OPEN" ? "success" : "neutral"} icon={c.status === "OPEN" ? "message" : "check"}
                      label={c.status === "OPEN" ? t("conversationOpen") : t("conversationClosed")} />
                  )}
                  <RatingPill rating={c.rating} />
                  <span className="row-meta"><bdi>{c.last_text}</bdi></span>
                  <span className="row-meta">{when(c.last_at, lang)}</span>
                  <span className="row-actions">
                    <button type="button" className={`btn ${c.awaiting_reply ? "btn-primary" : "btn-secondary"}`}
                      onClick={() => onOpen(c.id)}>{t("open")}</button>
                  </span>
                </li>
              ))}
            </ul>
          </>
        )}
      </PageData>
    </section>
  );
}

// --- phone-died car help ---------------------------------------------------------------------------------------------

function CarHelpRow({ r, onChanged }: { r: Schemas["CarHelpRow"]; onChanged: () => Promise<unknown> | void }) {
  const { t, lang } = useT();
  const [reason, setReason] = useState("");
  const [checked, setChecked] = useState(false);
  // One command for the row: Move and Reject never run together, and stay disabled until the list has refreshed.
  const action = useCommand();
  const [settling, setSettling] = useState(false);
  const after = async () => { setSettling(true); changed(); try { await onChanged(); } finally { setSettling(false); } };
  const busy = action.busy || settling;
  const statusLabel: Record<string, StringKey> = { NEW: "carHelpNew", MOVED: "carHelpMoved", REJECTED: "carHelpRejected" };
  const go = (href: string) => (e: React.MouseEvent) => { e.preventDefault(); navigate(href); };
  return (
    <li className="row" data-testid={`car-help-${r.id}`}>
      <span className="row-title"><Id>{r.reference}</Id> · <bdi>{r.place}</bdi> · <Id>{r.plate_text}</Id></span>
      <StatusPill tone={r.status === "NEW" ? "warning" : r.status === "MOVED" ? "success" : "neutral"}
        icon={r.status === "NEW" ? "alert" : "check"} label={t(statusLabel[r.status])} />
      <dl className="request-facts span-all">
        {r.location ? <><dt>{t("locationLabel")}</dt><dd><MapLink loc={r.location} /></dd></> : null}
        <dt>{t("originalNumber")}</dt><dd><Id>{r.original_phone_masked}</Id></dd>
        <dt>{t("writingFrom")}</dt><dd><Id>{r.phone_masked}</Id></dd>
        <dt>{t("matchedTicket")}</dt>
        <dd>{r.ticket ? (
          <a href={`/events/${r.ticket.event_id}/tickets/${r.ticket.id}`} onClick={go(`/events/${r.ticket.event_id}/tickets/${r.ticket.id}`)}>
            <Id>{r.ticket.number}</Id> · <bdi>{r.ticket.plate}</bdi> · <bdi>{r.ticket.event_name}</bdi>
          </a>
        ) : t("noMatchedTicket")}</dd>
        <dt>{t("timeLabel")}</dt><dd>{when(r.created_at, lang)}</dd>
        {r.note ? <><dt>{t("reason")}</dt><dd><bdi>{r.note}</bdi></dd></> : null}
      </dl>
      {r.status === "NEW" ? (
        <form className="action-form span-all" noValidate onSubmit={(e) => e.preventDefault()}>
          {r.ticket ? <p className="muted">{t("moveHint")}</p> : null}
          <label className="field"><span>{t("howChecked")}</span>
            <textarea rows={2} maxLength={200} value={reason} onChange={(e) => setReason(e.target.value)} /></label>
          {r.ticket ? (
            <label className="check">
              <input type="checkbox" checked={checked} onChange={(e) => setChecked(e.target.checked)} />
              <span>{t("identityChecked")}</span>
            </label>
          ) : null}
          <div className="row-actions start">
            {r.ticket ? (
              <button type="button" className="btn btn-primary" data-mutation disabled={busy || !reason.trim() || !checked}
                onClick={() => action.run((key) => api.moveTicket(r.id, reason.trim(), checked, key), after)}>
                {t("moveTicket")}
              </button>
            ) : null}
            <button type="button" className="btn btn-danger" data-mutation disabled={busy || !reason.trim()}
              onClick={() => action.run((key) => api.rejectCarHelp(r.id, reason.trim(), key), after)}>
              {t("rejectRequest")}
            </button>
            <ShowNumber kind="car-help" id={r.id} />
          </div>
          {action.problem ? <p className="form-error" role="alert">{action.problem}</p> : null}
        </form>
      ) : null}
    </li>
  );
}

function CarHelp() {
  const { t } = useT();
  const poll = usePoll(api.carHelp, 15_000, []);
  return (
    <section className="card" aria-labelledby="help-h">
      <h2 id="help-h"><Icon name="car" /> {t("carHelpTab")}</h2>
      <StaleBanner show={poll.stale} />
      <PageData poll={poll}>
        {(rows) => (
          <>
            {rows.length === 0 ? <Empty text={t("noCarHelp")} /> : null}
            <ul className="rows">{rows.map((r) => <CarHelpRow key={`${r.id}-${r.status}`} r={r} onChanged={poll.refresh} />)}</ul>
          </>
        )}
      </PageData>
    </section>
  );
}

// --- booking requests ------------------------------------------------------------------------------------------------

function Convert({ b, places, onDone }: { b: Schemas["BookingRow"]; places: Schemas["VenueRow"][]; onDone: () => void }) {
  const { t } = useT();
  const [form, setForm] = useState({ name: `${b.contact_name} – ${t(`eventType_${b.event_type}` as StringKey)}`,
    starts_at: b.event_date && b.start_time ? `${b.event_date}T${b.start_time}` : "", venue_id: places[0] ? String(places[0].id) : "new", new_place_name: b.place_text, hooks: "100" });
  // A new place is created where the customer's shared pin is, or wherever the admin puts it on the map.
  const [pin, setPin] = useState<Pin | null>(b.location ? { lat: b.location.latitude, lng: b.location.longitude } : null);
  const { run, busy, problem, setProblem } = useCommand();
  const set = (k: keyof typeof form, v: string) => setForm((f) => ({ ...f, [k]: v }));
  function submit(e: FormEvent) {
    e.preventDefault();
    if (!form.name.trim() || !form.starts_at) return setProblem(t("error_invalid_input"));
    if (form.venue_id === "new" && (!form.new_place_name.trim() || !/^\d+$/.test(form.hooks.trim()))) {
      return setProblem(t("error_invalid_input"));
    }
    if (form.venue_id === "new" && !pin) return setProblem(t("error_place_location_required"));
    const where = form.venue_id === "new"
      ? { new_place_name: form.new_place_name.trim(), new_place_hooks: Number(form.hooks), new_place_location: pin }
      : { venue_id: Number(form.venue_id) };
    void run((key) => api.convertBooking(b.id, { name: form.name.trim(), starts_at_local: form.starts_at, ...where }, key), onDone);
  }
  return (
    <form className="form-grid span-all" onSubmit={submit} noValidate data-testid={`convert-${b.id}`}>
      <label className="field"><span>{t("name")}</span>
        <input value={form.name} maxLength={160} onChange={(e) => set("name", e.target.value)} /></label>
      <label className="field"><span>{t("startsAt")}</span>
        <input type="datetime-local" dir="ltr" value={form.starts_at} onChange={(e) => set("starts_at", e.target.value)} /></label>
      <label className="field"><span>{t("placeLabel")}</span>
        <select value={form.venue_id} onChange={(e) => set("venue_id", e.target.value)}>
          {places.map((p) => <option key={p.id} value={p.id}>{t("existingPlace")}: {p.name}</option>)}
          <option value="new">{t("newPlace")}</option>
        </select></label>
      {form.venue_id === "new" ? (
        <>
          <label className="field"><span>{t("placeName")}</span>
            <input value={form.new_place_name} maxLength={120} onChange={(e) => set("new_place_name", e.target.value)} /></label>
          <label className="field"><span>{t("keyHooks")}</span>
            <input dir="ltr" inputMode="numeric" value={form.hooks} onChange={(e) => set("hooks", e.target.value)} /></label>
          <div className="span-all"><MapPicker value={pin} onChange={setPin} label={t("placeLocation")} /></div>
        </>
      ) : null}
      {problem ? <p className="form-error span-all" role="alert">{problem}</p> : null}
      <p className="muted span-all" data-testid="confirm-notice">{t("bookingConfirmNotice")}</p>
      <div className="span-all">
        <button type="submit" className="btn btn-primary" data-mutation disabled={busy}>{t("createProject")}</button>
      </div>
    </form>
  );
}

function BookingRow({ b, places, onChanged }: { b: Schemas["BookingRow"]; places: Schemas["VenueRow"][];
  onChanged: () => Promise<unknown> | void }) {
  const { t, lang } = useT();
  const [converting, setConverting] = useState(false);
  const [declining, setDeclining] = useState(false); // declining messages the customer: asked once more
  const status = useCommand();
  const [settling, setSettling] = useState(false);
  const after = async () => { setSettling(true); changed(); try { await onChanged(); } finally { setSettling(false); } };
  const labels: Record<string, StringKey> = { NEW: "bookingNew", CONTACTED: "bookingContacted",
    CONVERTED: "bookingConverted", DECLINED: "bookingDeclined" };
  const go = (href: string) => (e: React.MouseEvent) => { e.preventDefault(); navigate(href); };
  return (
    <li className="row" data-testid={`booking-${b.id}`}>
      <span className="row-title"><Id>{b.reference}</Id> · <bdi>{b.contact_name}</bdi> · {t(`eventType_${b.event_type}` as StringKey)}</span>
      <StatusPill tone={b.status === "NEW" ? "warning" : b.status === "CONVERTED" ? "success" : "neutral"}
        icon={b.status === "NEW" ? "alert" : "check"} label={t(labels[b.status])} />
      {b.source === "WEB" ? <StatusPill tone="neutral" icon="edit" label={t("fromWebsite")} /> : null}
      <dl className="request-facts span-all">
        <dt>{t("placeLabel")}</dt><dd><bdi>{b.place_text}</bdi></dd>
        {b.location || b.location_text ? (
          <><dt>{t("locationLabel")}</dt><dd>{b.location ? <MapLink loc={b.location} /> : <bdi>{b.location_text}</bdi>}</dd></>
        ) : null}
        <dt>{t("dateLabel")}</dt><dd><bdi>{bookingDate(b, lang)}</bdi></dd>
        <dt>{t("timeLabel")}</dt>
        <dd>{b.start_time && b.end_time ? (
          <><Id>{b.start_time}</Id> – <Id>{b.end_time}</Id>
            {b.ends_next_day ? <> (<bdi>{bookingEndDay(b, lang, t("nextDay"), t("morningOf"))}</bdi>)</> : null}</>
        ) : <><bdi>{b.start_text}</bdi> – <bdi>{b.end_text}</bdi></>}</dd>
        <dt>{t("carsLabel")}</dt><dd>{t(`cars_${b.cars_range}` as StringKey)}</dd>
        {b.notes ? <><dt>{t("notesLabel")}</dt><dd><bdi>{b.notes}</bdi></dd></> : null}
        <dt>{t("contactName")}</dt><dd><Id>{b.phone_masked}</Id> · {when(b.created_at, lang)}</dd>
      </dl>
      <div className="row-actions span-all start">
        {b.status === "CONVERTED" && b.event_id ? (
          <a className="btn btn-secondary" href={`/events/${b.event_id}/settings`} onClick={go(`/events/${b.event_id}/settings`)}>
            {t("openProject")}
          </a>
        ) : (
          <>
            {b.status !== "CONTACTED" ? (
              <button type="button" className="btn btn-secondary" data-mutation disabled={status.busy || settling}
                onClick={() => status.run((key) => api.bookingStatus(b.id, "CONTACTED", key), after)}>{t("markContacted")}</button>
            ) : null}
            <button type="button" className="btn btn-primary" aria-expanded={converting} onClick={() => setConverting(!converting)}>
              {t("createProject")}
            </button>
            {b.status !== "DECLINED" && !declining ? (
              <button type="button" className="btn btn-danger" onClick={() => setDeclining(true)}>{t("declineBooking")}</button>
            ) : null}
          </>
        )}
        <ShowNumber kind="bookings" id={b.id} />
      </div>
      {declining && b.status !== "DECLINED" && b.status !== "CONVERTED" ? (
        <div className="notice notice-warning span-all" role="group" aria-labelledby={`decline-${b.id}`} data-testid="decline-confirm">
          <p id={`decline-${b.id}`}>{t("bookingDeclineNotice")}</p>
          <div className="row-actions start">
            <button type="button" className="btn btn-danger" data-mutation disabled={status.busy || settling}
              onClick={() => status.run((key) => api.bookingStatus(b.id, "DECLINED", key), async () => {
                setDeclining(false); await after(); })}>{t("bookingDeclineConfirm")}</button>
            {/* A website number was typed by whoever filled in the form: a junk request may carry a stranger's. */}
            {b.source === "WEB" ? (
              <button type="button" className="btn btn-secondary" data-mutation disabled={status.busy || settling}
                onClick={() => status.run((key) => api.bookingStatus(b.id, "DECLINED", key, false), async () => {
                  setDeclining(false); await after(); })}>{t("bookingDeclineSpam")}</button>
            ) : null}
            <button type="button" className="btn btn-secondary" onClick={() => setDeclining(false)}>{t("cancel")}</button>
          </div>
        </div>
      ) : null}
      {status.problem ? <p className="form-error span-all" role="alert">{status.problem}</p> : null}
      {converting && b.status !== "CONVERTED" ? (
        <Convert b={b} places={places} onDone={() => { setConverting(false); changed(); onChanged(); }} />
      ) : null}
    </li>
  );
}

function Bookings() {
  const { t } = useT();
  const poll = usePoll(api.bookings, 30_000, []);
  const places = usePoll(api.venues, 60_000, []);
  return (
    <section className="card" aria-labelledby="book-h">
      <h2 id="book-h"><Icon name="pin" /> {t("bookingsTab")}</h2>
      <StaleBanner show={poll.stale} />
      <PageData poll={poll}>
        {(rows) => (
          <>
            {rows.length === 0 ? <Empty text={t("noBookings")} /> : null}
            <ul className="rows">
              {rows.map((b) => <BookingRow key={`${b.id}-${b.status}`} b={b} places={places.data ?? []} onChanged={poll.refresh} />)}
            </ul>
          </>
        )}
      </PageData>
    </section>
  );
}

/** The tab named in the address (#bookings), if any: links from elsewhere open the right list. */
function tabFromHash(): Tab | null {
  const named = window.location.hash.slice(1);
  return (TABS as string[]).includes(named) ? (named as Tab) : null;
}

/** Requests from the WhatsApp front desk and the customer page (ADR-0020, ADR-0029). Each tab shows how many wait
 *  for the team, and the page opens on the first one that has any, so nobody has to open every tab to find them. */
export function Requests({ me }: { me: Me }) {
  const { t } = useT();
  const summary = usePoll(api.requestsSummary, 15_000, []);
  useEffect(() => {
    const again = () => void summary.refresh();
    window.addEventListener(REQUESTS_CHANGED, again);
    return () => window.removeEventListener(REQUESTS_CHANGED, again);
  }, [summary.refresh]);
  const tabs: [Tab, StringKey][] = [["conversations", "conversationsTab"], ["carHelp", "carHelpTab"]];
  if (isAdmin(me)) tabs.push(["bookings", "bookingsTab"]);
  const counts: Record<Tab, number> = {
    conversations: summary.data?.conversations_waiting ?? 0,
    carHelp: summary.data?.car_help_new ?? 0,
    bookings: summary.data?.bookings_new ?? 0,
  };
  const [chosen, setChosen] = useState<Tab | null>(() => tabFromHash());
  // Until someone picks a tab: the first with something waiting, once the counts are known.
  const tab: Tab | null = chosen && tabs.some(([k]) => k === chosen) ? chosen
    : summary.data ? (tabs.find(([k]) => counts[k] > 0)?.[0] ?? "conversations")
    : summary.error ? "conversations" : null;
  const pick = (key: Tab) => {
    setChosen(key);
    window.history.replaceState(window.history.state, "", `#${key}`);
  };
  return (
    <main className="page">
      <h1>{t("requestsTitle")}</h1>
      <nav className="subtabs" aria-label={t("requestsTitle")}>
        {tabs.map(([key, label]) => (
          <a key={key} href={`#${key}`} aria-current={tab === key ? "page" : undefined} data-testid={`requests-tab-${key}`}
            onClick={(e) => { e.preventDefault(); pick(key); }}>
            {t(label)}
            {counts[key] > 0 ? (
              <span className="count-badge">{counts[key]}<span className="visually-hidden"> {t(key === "conversations"
                ? "waitingReply" : "pendingRequests")}</span></span>
            ) : null}
          </a>
        ))}
      </nav>
      {tab === "conversations" ? <Conversations /> : tab === "carHelp" ? <CarHelp /> : tab === "bookings" ? <Bookings />
        : null}
    </main>
  );
}
