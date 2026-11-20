import { type FormEvent, useState } from "react";

import { api, type Me } from "../api/client";
import { Icon } from "../components/Icon";
import { Empty, Id, PageData, StaleBanner, StatusPill } from "../components/States";
import { navigate } from "../router";
import { useT } from "../strings";
import { useCommand } from "../useCommand";
import { usePoll } from "../usePoll";
import { DEFAULT_ZONE, venueTime } from "../venueTime";
import { SettingsTabs } from "./SettingsTabs";

function NewEvent({ disabled, onDone }: { disabled: boolean; onDone: () => void }) {
  const { t } = useT();
  const venues = usePoll(api.venues, 60_000, []);
  const [form, setForm] = useState({ venue_id: "", name: "", starts_at: "" });
  const zone = venues.data?.find((v) => String(v.id) === form.venue_id)?.time_zone ?? DEFAULT_ZONE;
  const { run, busy, problem, setProblem } = useCommand();
  const set = (k: keyof typeof form, v: string) => setForm((f) => ({ ...f, [k]: v }));

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!form.venue_id || !form.name.trim() || !form.starts_at) return setProblem(t("error_invalid_input"));
    // The wall-clock time is sent as typed; the server reads it in the venue's zone (never the browser's).
    const body = { venue_id: Number(form.venue_id), name: form.name.trim(), starts_at_local: form.starts_at };
    await run((key) => api.createEvent(body, key), () => { setForm({ venue_id: "", name: "", starts_at: "" }); onDone(); });
  }
  return (
    <details className="card disclosure">
      <summary><Icon name="pin" /> {t("newEvent")}</summary>
      <PageData poll={venues} rows={1}>
        {(rows) => (
          <form className="form-grid" onSubmit={submit} noValidate>
            <label className="field"><span>{t("venue")}</span>
              <select value={form.venue_id} onChange={(e) => set("venue_id", e.target.value)}>
                <option value="">—</option>
                {rows.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}
              </select></label>
            <label className="field"><span>{t("name")}</span>
              <input value={form.name} maxLength={160} onChange={(e) => set("name", e.target.value)} /></label>
            <label className="field"><span>{t("startsAt")} ({zone})</span>
              <input type="datetime-local" dir="ltr" value={form.starts_at} onChange={(e) => set("starts_at", e.target.value)} /></label>
            {problem ? <p className="form-error span-all" role="alert">{problem}</p> : null}
            <div className="span-all">
              <button type="submit" className="btn btn-primary" data-mutation disabled={disabled || busy}>{t("create")}</button>
            </div>
          </form>
        )}
      </PageData>
    </details>
  );
}

/** Parking zones per venue (ADR-0015): the list valets choose from, and an Add form. */
function VenueZones({ disabled }: { disabled: boolean }) {
  const { t, lang } = useT();
  const venues = usePoll(api.venues, 60_000, []);
  const empty = { code: "", label_ar: "", label_en: "" };
  const [form, setForm] = useState<Record<number, typeof empty>>({});
  const { run, busy, problem, done } = useCommand();
  return (
    <details className="card disclosure" data-testid="venue-zones" open>
      <summary><Icon name="pin" /> {t("zonesTitle")}</summary>
      <p className="muted">{t("zonesHint")}</p>
      <PageData poll={venues} rows={1}>
        {(list) => (
          <ul className="rows">
            {list.map((v) => {
              const value = form[v.id] ?? empty;
              const set = (patch: Partial<typeof empty>) => setForm((f) => ({ ...f, [v.id]: { ...value, ...patch } }));
              return (
                <li key={v.id} className="row zone-venue">
                  <span className="row-title">{v.name}</span>
                  <ul className="zone-chips" aria-label={`${t("zonesTitle")}: ${v.name}`}>
                    {v.zones.map((z) => (
                      <li key={z.code}><Id>{z.code}</Id> <span className="muted">{lang === "ar" ? z.label_ar : z.label_en}</span></li>
                    ))}
                  </ul>
                  <form className="inline-form zone-form" onSubmit={(e) => {
                    e.preventDefault();
                    void run((key) => api.venueZone(v.id, value, key), () => {
                      setForm((f) => ({ ...f, [v.id]: empty }));
                      void venues.refresh();
                    });
                  }}>
                    <label className="field zone-code"><span>{t("zoneCode")}</span>
                      <input dir="ltr" value={value.code} maxLength={6} autoCapitalize="characters" autoComplete="off"
                        spellCheck={false} onChange={(e) => set({ code: e.target.value })} /></label>
                    <label className="field"><span>{t("zoneLabelAr")}</span>
                      <input dir="rtl" lang="ar" value={value.label_ar} maxLength={80} autoComplete="off"
                        onChange={(e) => set({ label_ar: e.target.value })} /></label>
                    <label className="field"><span>{t("zoneLabelEn")}</span>
                      <input dir="ltr" lang="en" value={value.label_en} maxLength={80} autoComplete="off"
                        onChange={(e) => set({ label_en: e.target.value })} /></label>
                    <button type="submit" className="btn btn-secondary" data-mutation
                      disabled={disabled || busy || !value.code.trim() || !value.label_ar.trim() || !value.label_en.trim()}>
                      {t("addZone")}
                    </button>
                  </form>
                </li>
              );
            })}
          </ul>
        )}
      </PageData>
      {problem ? <p className="form-error" role="alert">{problem}</p> : null}
      {done && !problem ? <p className="muted" role="status">{t("zoneAdded")}</p> : null}
    </details>
  );
}

/** Where the parking map opens for each venue (ADR-0013): shown as "venue centre — not the car", never saved as a car's
 *  position. Decimal degrees, e.g. 24.7646 and 46.6402. */
/** A typed coordinate: a finite number, never a blank field read as 0. */
const isCoordinate = (v: string) => v.trim() !== "" && Number.isFinite(Number(v.trim()));

function VenueCentres({ disabled }: { disabled: boolean }) {
  const { t } = useT();
  const venues = usePoll(api.venues, 60_000, []);
  const [form, setForm] = useState<Record<number, { lat: string; lng: string }>>({});
  const { run, busy, problem, done } = useCommand();
  return (
    <details className="card disclosure" data-testid="venue-centres">
      <summary><Icon name="pin" /> {t("venueCentreTitle")}</summary>
      <p className="muted">{t("venueCentreHint")}</p>
      <PageData poll={venues} rows={1}>
        {(list) => (
          <ul className="rows">
            {list.map((v) => {
              const value = form[v.id] ?? { lat: v.centre ? String(v.centre.lat) : "", lng: v.centre ? String(v.centre.lng) : "" };
              const set = (patch: Partial<typeof value>) => setForm((f) => ({ ...f, [v.id]: { ...value, ...patch } }));
              return (
                <li key={v.id} className="row">
                  <form className="inline-form" onSubmit={(e) => {
                    e.preventDefault();
                    void run((key) => api.venueCentre(v.id, { lat: Number(value.lat.trim()), lng: Number(value.lng.trim()) }, key),
                      () => void venues.refresh());
                  }}>
                    <span className="row-title">{v.name}</span>
                    <label className="field"><span>{t("latitude")}</span>
                      <input dir="ltr" inputMode="decimal" value={value.lat} onChange={(e) => set({ lat: e.target.value })} /></label>
                    <label className="field"><span>{t("longitude")}</span>
                      <input dir="ltr" inputMode="decimal" value={value.lng} onChange={(e) => set({ lng: e.target.value })} /></label>
                    {/* Both coordinates must be typed: Number("") is 0, which put a venue at (0, 0) (B07-07). */}
                    <button type="submit" className="btn btn-secondary" data-mutation
                      disabled={disabled || busy || !isCoordinate(value.lat) || !isCoordinate(value.lng)}>{t("save")}</button>
                  </form>
                </li>
              );
            })}
          </ul>
        )}
      </PageData>
      {problem ? <p className="form-error" role="alert">{problem}</p> : null}
      {done && !problem ? <p className="muted" role="status">{t("saved")}</p> : null}
    </details>
  );
}

function CloseEvent({ eventId, disabled, onDone }: { eventId: number; disabled: boolean; onDone: () => void }) {
  const { t } = useT();
  const [confirming, setConfirming] = useState(false);
  const { run, busy, problem } = useCommand();
  return (
    <>
      {confirming ? (
        <span className="confirm-inline" role="group" aria-label={t("closeEvent")}>
          <span className="muted">{t("closeEventHint")}</span>
          <button type="button" className="btn btn-danger" data-mutation disabled={disabled || busy}
            onClick={() => run((key) => api.closeEvent(eventId, key), () => { setConfirming(false); onDone(); })}>
            {t("confirm")}
          </button>
          <button type="button" className="btn btn-quiet" onClick={() => setConfirming(false)}>{t("cancel")}</button>
        </span>
      ) : (
        <button type="button" className="btn btn-quiet" onClick={() => setConfirming(true)}>{t("closeEvent")}</button>
      )}
      {problem ? <p className="form-error span-all" role="alert">{problem}</p> : null}
    </>
  );
}

export function Manage({ me }: { me: Me }) {
  const { t, state, lang } = useT();
  const poll = usePoll(api.events, 30_000, []);
  const go = (href: string) => (e: React.MouseEvent) => { e.preventDefault(); navigate(href); };
  return (
    <main className="page">
      <h1>{t("eventsManage")}</h1>
      <SettingsTabs me={me} />
      <StaleBanner show={poll.stale} />
      <PageData poll={poll}>
        {(rows) => (
          <>
            <NewEvent disabled={poll.stale} onDone={poll.refresh} />
            <VenueZones disabled={poll.stale} />
            <VenueCentres disabled={poll.stale} />
            <section className="card" aria-labelledby="events-h">
              <h2 id="events-h" className="visually-hidden">{t("events")}</h2>
              {rows.length === 0 ? <Empty text={t("noEvents")} /> : null}
              <ul className="rows">
                {rows.map((e) => (
                  <li key={e.id} className="row" data-testid={`event-${e.id}`}>
                    <span className="row-title">{e.name}</span>
                    <span className="row-meta">{e.venue}</span>
                    <span className="row-meta">{venueTime(e.starts_at, lang, e.time_zone)}</span>
                    <StatusPill tone={e.status === "OPEN" ? "success" : "neutral"} icon={e.status === "OPEN" ? "check" : "clock"}
                      label={state(e.status)} />
                    <span className="row-actions">
                      {e.status === "OPEN" ? (
                        <a className="btn btn-secondary" href={`/events/${e.id}`} onClick={go(`/events/${e.id}`)}>{t("live")}</a>
                      ) : null}
                      <a className="btn btn-secondary" href={`/events/${e.id}/report`} onClick={go(`/events/${e.id}/report`)}>
                        {t("report")}
                      </a>
                      {e.status === "OPEN" ? <CloseEvent eventId={e.id} disabled={poll.stale} onDone={poll.refresh} /> : null}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          </>
        )}
      </PageData>
    </main>
  );
}
