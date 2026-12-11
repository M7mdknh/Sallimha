import { type FormEvent, useState } from "react";

import { api, type Me, type Schemas } from "../api/client";
import { Icon } from "../components/Icon";
import { AddZone, ScopedTemplates, ScopedTimings, ZoneRow } from "../components/Scoped";
import { Empty, PageData, StaleBanner, StatusPill } from "../components/States";
import { navigate } from "../router";
import { useT } from "../strings";
import { useCommand } from "../useCommand";
import { usePoll } from "../usePoll";
import { venueTime } from "../venueTime";
import { SettingsTabs } from "./SettingsTabs";

type Place = Schemas["VenueRow"];
type Project = Schemas["EventSummary"];
type Config = Schemas["ConfigResponse"];

/** A new place: its name, key board and default pickup point (ADR-0019). */
function AddPlace({ disabled, onDone }: { disabled: boolean; onDone: () => void }) {
  const { t } = useT();
  const empty = { name: "", hooks: "", pickup_point_ar: "", pickup_point_en: "" };
  const [form, setForm] = useState(empty);
  const { run, busy, problem, setProblem } = useCommand();
  const set = (k: keyof typeof empty, v: string) => setForm((f) => ({ ...f, [k]: v }));
  function submit(e: FormEvent) {
    e.preventDefault();
    if (!form.name.trim() || !/^\d+$/.test(form.hooks.trim())) return setProblem(t("error_invalid_input"));
    void run((key) => api.createPlace({ name: form.name.trim(), time_zone: "Asia/Riyadh", hooks: Number(form.hooks.trim()),
      pickup_point_ar: form.pickup_point_ar.trim(), pickup_point_en: form.pickup_point_en.trim() }, key),
    () => { setForm(empty); onDone(); });
  }
  return (
    <details className="card disclosure" data-testid="add-place">
      <summary><Icon name="pin" /> {t("addPlace")}</summary>
      <form className="form-grid" onSubmit={submit} noValidate>
        <label className="field"><span>{t("placeName")}</span>
          <input value={form.name} maxLength={120} onChange={(e) => set("name", e.target.value)} /></label>
        <label className="field"><span>{t("keyHooks")}</span>
          <input dir="ltr" inputMode="numeric" value={form.hooks} onChange={(e) => set("hooks", e.target.value)} /></label>
        <label className="field"><span>{t("pickupAr")}</span>
          <input dir="rtl" lang="ar" value={form.pickup_point_ar} maxLength={120} onChange={(e) => set("pickup_point_ar", e.target.value)} /></label>
        <label className="field"><span>{t("pickupEn")}</span>
          <input dir="ltr" lang="en" value={form.pickup_point_en} maxLength={120} onChange={(e) => set("pickup_point_en", e.target.value)} /></label>
        {problem ? <p className="form-error span-all" role="alert">{problem}</p> : null}
        <div className="span-all">
          <button type="submit" className="btn btn-primary" data-mutation disabled={disabled || busy}>{t("create")}</button>
        </div>
      </form>
    </details>
  );
}

function PlaceDetails({ place, disabled, onDone }: { place: Place; disabled: boolean; onDone: () => void }) {
  const { t } = useT();
  const [form, setForm] = useState({ name: place.name, hooks: String(place.key_hooks),
    pickup_point_ar: place.pickup_point_ar, pickup_point_en: place.pickup_point_en });
  const { run, busy, problem, done, setProblem } = useCommand();
  const set = (k: keyof typeof form, v: string) => setForm((f) => ({ ...f, [k]: v }));
  function submit(e: FormEvent) {
    e.preventDefault();
    if (!form.name.trim() || !form.pickup_point_ar.trim() || !form.pickup_point_en.trim() || !/^\d+$/.test(form.hooks.trim())) {
      return setProblem(t("error_invalid_input"));
    }
    void run((key) => api.updatePlace(place.id, { name: form.name.trim(), hooks: Number(form.hooks.trim()),
      pickup_point_ar: form.pickup_point_ar.trim(), pickup_point_en: form.pickup_point_en.trim() }, key), onDone);
  }
  return (
    <form className="form-grid" onSubmit={submit} noValidate>
      <label className="field"><span>{t("placeName")}</span>
        <input value={form.name} maxLength={120} onChange={(e) => set("name", e.target.value)} /></label>
      <label className="field"><span>{t("keyHooks")}</span>
        <input dir="ltr" inputMode="numeric" value={form.hooks} onChange={(e) => set("hooks", e.target.value)} /></label>
      <label className="field"><span>{t("pickupAr")}</span>
        <input dir="rtl" lang="ar" value={form.pickup_point_ar} maxLength={120} onChange={(e) => set("pickup_point_ar", e.target.value)} /></label>
      <label className="field"><span>{t("pickupEn")}</span>
        <input dir="ltr" lang="en" value={form.pickup_point_en} maxLength={120} onChange={(e) => set("pickup_point_en", e.target.value)} /></label>
      {problem ? <p className="form-error span-all" role="alert">{problem}</p> : null}
      {done && !problem ? <p className="muted span-all" role="status">{t("saved")}</p> : null}
      <div className="span-all">
        <button type="submit" className="btn btn-primary" data-mutation disabled={disabled || busy}>{t("save")}</button>
      </div>
    </form>
  );
}

/** A new project inside a place; it starts with the team of the place's last project. */
function NewProject({ place, disabled, onDone }: { place: Place; disabled: boolean; onDone: () => void }) {
  const { t } = useT();
  const [form, setForm] = useState({ name: "", starts_at: "" });
  const { run, busy, problem, setProblem } = useCommand();
  function submit(e: FormEvent) {
    e.preventDefault();
    if (!form.name.trim() || !form.starts_at) return setProblem(t("error_invalid_input"));
    // The wall-clock time is sent as typed; the server reads it in the place's time zone (never the browser's).
    void run((key) => api.createEvent({ venue_id: place.id, name: form.name.trim(), starts_at_local: form.starts_at }, key),
      () => { setForm({ name: "", starts_at: "" }); onDone(); });
  }
  return (
    <form className="inline-form" onSubmit={submit} noValidate>
      <label className="field"><span>{t("name")}</span>
        <input value={form.name} maxLength={160} onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))} /></label>
      <label className="field"><span>{t("startsAt")} ({place.time_zone})</span>
        <input type="datetime-local" dir="ltr" value={form.starts_at}
          onChange={(e) => setForm((f) => ({ ...f, starts_at: e.target.value }))} /></label>
      <button type="submit" className="btn btn-secondary" data-mutation disabled={disabled || busy}>
        <Icon name="pin" /> {t("newEvent")}
      </button>
      {problem ? <p className="form-error span-all" role="alert">{problem}</p> : null}
    </form>
  );
}

function PlaceCard({ place, config, projects, disabled, refresh }: { place: Place; config: Config;
  projects: Project[]; disabled: boolean; refresh: () => void }) {
  const { t, state, lang } = useT();
  const go = (href: string) => (e: React.MouseEvent) => { e.preventDefault(); navigate(href); };
  return (
    <section className="card place-card" aria-labelledby={`place-${place.id}`} data-testid={`place-${place.id}`}>
      <h2 id={`place-${place.id}`}><Icon name="pin" /> {place.name}</h2>
      <details className="disclosure">
        <summary>{t("placeDetails")}</summary>
        <PlaceDetails key={`${place.name}|${place.key_hooks}|${place.pickup_point_ar}|${place.pickup_point_en}`}
          place={place} disabled={disabled} onDone={refresh} />
      </details>
      <details className="disclosure" open>
        <summary>{t("zonesTitle")}</summary>
        <p className="muted">{t("zoneOffHint")}</p>
        <ul className="rows">
          {place.zones.map((z) => (
            <ZoneRow key={`${z.id}|${z.label_ar}|${z.label_en}|${z.active}`} zone={z} disabled={disabled} onChanged={refresh} />
          ))}
        </ul>
        <AddZone label="addZone" disabled={disabled} add={(body, key) => api.venueZone(place.id, body, key).then((r) => { refresh(); return r; })} />
      </details>
      <details className="disclosure">
        <summary>{t("placeTimings")}</summary>
        <ScopedTimings key={JSON.stringify([place.timings, config.timings])} own={place.timings} parent={config.timings}
          resetLabel="resetToCompany" disabled={disabled}
          save={(changes, key) => api.placeTimings(place.id, changes, key).then((r) => { refresh(); return r; })} />
      </details>
      <details className="disclosure">
        <summary>{t("placeMessages")}</summary>
        <ScopedTemplates key={JSON.stringify(place.template_overrides)} own={place.template_overrides}
          inherited={config.template_overrides} catalogue={config.catalogue} resetLabel="resetToCompany" disabled={disabled}
          save={(overrides, key) => api.placeTemplates(place.id, overrides, key).then((r) => { refresh(); return r; })} />
      </details>
      <h3>{t("projectsHere")}</h3>
      {projects.length === 0 ? <Empty text={t("noProjects")} /> : null}
      <ul className="rows">
        {projects.map((e) => (
          <li key={e.id} className="row" data-testid={`event-${e.id}`}>
            <span className="row-title">{e.name}</span>
            <span className="row-meta">{venueTime(e.starts_at, lang, e.time_zone)}</span>
            <StatusPill tone={e.status === "OPEN" ? "success" : "neutral"} icon={e.status === "OPEN" ? "check" : "clock"}
              label={state(e.status)} />
            <span className="row-actions">
              <a className="btn btn-secondary" href={`/events/${e.id}/settings`} onClick={go(`/events/${e.id}/settings`)}>
                <Icon name="edit" /> {t("settingsLink")}
              </a>
              {e.status === "OPEN" ? (
                <a className="btn btn-secondary" href={`/events/${e.id}`} onClick={go(`/events/${e.id}`)}>{t("live")}</a>
              ) : null}
              <a className="btn btn-secondary" href={`/events/${e.id}/report`} onClick={go(`/events/${e.id}/report`)}>
                {t("report")}
              </a>
              {e.status === "OPEN" ? <CloseEvent eventId={e.id} disabled={disabled} onDone={refresh} /> : null}
            </span>
          </li>
        ))}
      </ul>
      <NewProject place={place} disabled={disabled} onDone={refresh} />
    </section>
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
  const { t } = useT();
  const places = usePoll(api.venues, 60_000, []);
  const projects = usePoll(api.events, 30_000, []);
  const config = usePoll(api.config, 60_000, []);
  const refresh = () => { void places.refresh(); void projects.refresh(); void config.refresh(); };
  const stale = places.stale || projects.stale || config.stale;
  return (
    <main className="page">
      <h1>{t("eventsManage")}</h1>
      <SettingsTabs me={me} />
      <StaleBanner show={stale} />
      <p className="muted">{t("placesHint")}</p>
      <PageData poll={places}>
        {(rows) => (
          <>
            <AddPlace disabled={stale} onDone={refresh} />
            {config.data && projects.data ? rows.map((p) => (
              <PlaceCard key={p.id} place={p} config={config.data!} disabled={stale} refresh={refresh}
                projects={projects.data!.filter((e) => e.venue_id === p.id)} />
            )) : null}
            <VenueCentres disabled={stale} />
          </>
        )}
      </PageData>
    </main>
  );
}
