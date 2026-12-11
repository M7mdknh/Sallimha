import { type FormEvent, useState } from "react";

import { api, isAdmin, type Me, type Schemas } from "../api/client";
import { Icon } from "../components/Icon";
import { Empty, Id, PageData, StaleBanner, StatusPill } from "../components/States";
import { navigate } from "../router";
import { useT, type StringKey } from "../strings";
import { useCommand } from "../useCommand";
import { usePoll } from "../usePoll";

type Tab = "conversations" | "carHelp" | "bookings";
type Kind = "bookings" | "car-help" | "conversations";

function when(iso: string | null | undefined, lang: string) {
  return iso ? new Date(iso).toLocaleString(lang === "ar" ? "ar-SA-u-nu-latn" : "en-GB",
    { dateStyle: "short", timeStyle: "short" }) : "";
}

/** The full number, opened on request (audited server-side), with a Call link. */
function ShowNumber({ kind, id }: { kind: Kind; id: number }) {
  const { t, error } = useT();
  const [phone, setPhone] = useState("");
  const [problem, setProblem] = useState("");
  if (phone) return <a className="btn btn-secondary" href={`tel:${phone}`} dir="ltr"><Icon name="send" /> {phone}</a>;
  return (
    <>
      <button type="button" className="btn btn-quiet" onClick={async () => {
        try { setPhone((await api.requestContact(kind, id)).phone); }
        catch (err) { setProblem(error((err as { code?: string }).code ?? "generic")); }
      }}>{t("showNumber")}</button>
      {problem ? <p className="form-error span-all" role="alert">{problem}</p> : null}
    </>
  );
}

// --- customer service ------------------------------------------------------------------------------------------------

function ConversationView({ id, onBack }: { id: number; onBack: () => void }) {
  const { t, lang, error } = useT();
  const poll = usePoll(() => api.conversation(id), 10_000, [id]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const close = useCommand();
  async function send(e: FormEvent) {
    e.preventDefault();
    if (!text.trim()) return;
    setBusy(true);
    setProblem("");
    try {
      await api.replyConversation(id, text.trim());
      setText("");
      void poll.refresh();
    } catch (err) {
      setProblem(error((err as { code?: string }).code ?? "generic"));
    } finally {
      setBusy(false);
    }
  }
  const source = (m: Schemas["ConversationMessage"]) => m.source === "CUSTOMER" ? t("fromCustomer")
    : m.source === "BUSINESS_APP" ? t("fromBusinessApp") : (m.staff_name ?? t("fromApp"));
  return (
    <section className="card" aria-labelledby="conv-h" data-testid="conversation">
      <p><button type="button" className="btn btn-quiet" onClick={onBack}>← {t("conversationsTab")}</button></p>
      <PageData poll={poll}>
        {(c) => (
          <>
            <h2 id="conv-h"><Icon name="message" /> <Id>{c.phone_masked}</Id></h2>
            <p className="row-actions start">
              <StatusPill tone={c.status === "OPEN" ? "success" : "neutral"} icon={c.status === "OPEN" ? "message" : "check"}
                label={c.status === "OPEN" ? t("conversationOpen") : t("conversationClosed")} />
              <ShowNumber kind="conversations" id={c.id} />
            </p>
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
                  {problem ? <p className="form-error span-all" role="alert">{problem}</p> : null}
                  <div className="span-all row-actions start">
                    <button type="submit" className="btn btn-primary" disabled={busy || !text.trim()}>
                      <Icon name="send" /> {t("sendReply")}
                    </button>
                  </div>
                </form>
              ) : <p className="notice" role="status">{t("windowClosed")}</p>
            ) : null}
            {c.status === "OPEN" ? (
              <p>
                <button type="button" className="btn btn-quiet" data-mutation disabled={close.busy}
                  onClick={() => close.run((key) => api.closeConversation(c.id, key), () => void poll.refresh())}>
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

function Conversations() {
  const { t, lang } = useT();
  const poll = usePoll(api.conversations, 15_000, []);
  const [open, setOpen] = useState<number | null>(null);
  if (open !== null) return <ConversationView id={open} onBack={() => { setOpen(null); void poll.refresh(); }} />;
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
                <li key={c.id} className={`row ${c.status === "OPEN" ? "" : "is-disabled"}`} data-testid={`conversation-${c.id}`}>
                  <span className="row-title"><Id>{c.phone_masked}</Id></span>
                  <StatusPill tone={c.status === "OPEN" ? "success" : "neutral"} icon={c.status === "OPEN" ? "message" : "check"}
                    label={c.status === "OPEN" ? t("conversationOpen") : t("conversationClosed")} />
                  <span className="row-meta"><bdi>{c.last_text}</bdi></span>
                  <span className="row-meta">{when(c.last_at, lang)}</span>
                  <span className="row-actions">
                    <button type="button" className="btn btn-secondary" onClick={() => setOpen(c.id)}>{t("open")}</button>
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

function CarHelpRow({ r, onChanged }: { r: Schemas["CarHelpRow"]; onChanged: () => void }) {
  const { t, lang } = useT();
  const [reason, setReason] = useState("");
  const move = useCommand();
  const reject = useCommand();
  const statusLabel: Record<string, StringKey> = { NEW: "carHelpNew", MOVED: "carHelpMoved", REJECTED: "carHelpRejected" };
  const go = (href: string) => (e: React.MouseEvent) => { e.preventDefault(); navigate(href); };
  return (
    <li className="row" data-testid={`car-help-${r.id}`}>
      <span className="row-title"><bdi>{r.place}</bdi> · <Id>{r.plate_text}</Id></span>
      <StatusPill tone={r.status === "NEW" ? "warning" : r.status === "MOVED" ? "success" : "neutral"}
        icon={r.status === "NEW" ? "alert" : "check"} label={t(statusLabel[r.status])} />
      <dl className="request-facts span-all">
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
          <div className="row-actions start">
            {r.ticket ? (
              <button type="button" className="btn btn-primary" data-mutation disabled={move.busy || !reason.trim()}
                onClick={() => move.run((key) => api.moveTicket(r.id, reason.trim(), key), onChanged)}>
                {t("moveTicket")}
              </button>
            ) : null}
            <button type="button" className="btn btn-quiet" data-mutation disabled={reject.busy || !reason.trim()}
              onClick={() => reject.run((key) => api.rejectCarHelp(r.id, reason.trim(), key), onChanged)}>
              {t("rejectRequest")}
            </button>
            <ShowNumber kind="car-help" id={r.id} />
          </div>
          {move.problem || reject.problem ? <p className="form-error" role="alert">{move.problem || reject.problem}</p> : null}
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
    starts_at: "", venue_id: places[0] ? String(places[0].id) : "new", new_place_name: b.place_text, hooks: "100" });
  const { run, busy, problem, setProblem } = useCommand();
  const set = (k: keyof typeof form, v: string) => setForm((f) => ({ ...f, [k]: v }));
  function submit(e: FormEvent) {
    e.preventDefault();
    if (!form.name.trim() || !form.starts_at) return setProblem(t("error_invalid_input"));
    const where = form.venue_id === "new"
      ? { new_place_name: form.new_place_name.trim(), new_place_hooks: Number(form.hooks) }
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
        </>
      ) : null}
      {problem ? <p className="form-error span-all" role="alert">{problem}</p> : null}
      <div className="span-all">
        <button type="submit" className="btn btn-primary" data-mutation disabled={busy}>{t("createProject")}</button>
      </div>
    </form>
  );
}

function BookingRow({ b, places, onChanged }: { b: Schemas["BookingRow"]; places: Schemas["VenueRow"][];
  onChanged: () => void }) {
  const { t, lang } = useT();
  const [converting, setConverting] = useState(false);
  const status = useCommand();
  const labels: Record<string, StringKey> = { NEW: "bookingNew", CONTACTED: "bookingContacted",
    CONVERTED: "bookingConverted", DECLINED: "bookingDeclined" };
  const go = (href: string) => (e: React.MouseEvent) => { e.preventDefault(); navigate(href); };
  return (
    <li className="row" data-testid={`booking-${b.id}`}>
      <span className="row-title"><bdi>{b.contact_name}</bdi> · {t(`eventType_${b.event_type}` as StringKey)}</span>
      <StatusPill tone={b.status === "NEW" ? "warning" : b.status === "CONVERTED" ? "success" : "neutral"}
        icon={b.status === "NEW" ? "alert" : "check"} label={t(labels[b.status])} />
      <dl className="request-facts span-all">
        <dt>{t("placeLabel")}</dt><dd><bdi>{b.place_text}</bdi></dd>
        <dt>{t("dateLabel")}</dt><dd><bdi>{b.date_text}</bdi></dd>
        <dt>{t("timeLabel")}</dt><dd><bdi>{b.start_text}</bdi> – <bdi>{b.end_text}</bdi></dd>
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
              <button type="button" className="btn btn-secondary" data-mutation disabled={status.busy}
                onClick={() => status.run((key) => api.bookingStatus(b.id, "CONTACTED", key), onChanged)}>{t("markContacted")}</button>
            ) : null}
            <button type="button" className="btn btn-primary" aria-expanded={converting} onClick={() => setConverting(!converting)}>
              {t("createProject")}
            </button>
            {b.status !== "DECLINED" ? (
              <button type="button" className="btn btn-quiet" data-mutation disabled={status.busy}
                onClick={() => status.run((key) => api.bookingStatus(b.id, "DECLINED", key), onChanged)}>{t("declineBooking")}</button>
            ) : null}
          </>
        )}
        <ShowNumber kind="bookings" id={b.id} />
      </div>
      {status.problem ? <p className="form-error span-all" role="alert">{status.problem}</p> : null}
      {converting && b.status !== "CONVERTED" ? <Convert b={b} places={places} onDone={() => { setConverting(false); onChanged(); }} /> : null}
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

/** Requests from the WhatsApp front desk (ADR-0020). */
export function Requests({ me }: { me: Me }) {
  const { t } = useT();
  const [tab, setTab] = useState<Tab>("conversations");
  const tabs: [Tab, StringKey][] = [["conversations", "conversationsTab"], ["carHelp", "carHelpTab"]];
  if (isAdmin(me)) tabs.push(["bookings", "bookingsTab"]);
  return (
    <main className="page">
      <h1>{t("requestsTitle")}</h1>
      <nav className="subtabs" aria-label={t("requestsTitle")}>
        {tabs.map(([key, label]) => (
          <a key={key} href={`#${key}`} aria-current={tab === key ? "page" : undefined}
            onClick={(e) => { e.preventDefault(); setTab(key); }}>{t(label)}</a>
        ))}
      </nav>
      {tab === "conversations" ? <Conversations /> : tab === "carHelp" ? <CarHelp /> : <Bookings />}
    </main>
  );
}
