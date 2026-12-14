import { type FormEvent, useEffect, useState } from "react";

import { api, type Me, type Schemas } from "../api/client";
import { Icon } from "../components/Icon";
import { MapPicker, mapsUrl, type Pin } from "../components/MapPicker";
import { ArchivedBanner, RemoveCard } from "../components/Removal";
import { AddZone, ScopedTemplates, ScopedTimings, ZoneRow } from "../components/Scoped";
import { Empty, Id, PageData, SkeletonRows, StaleBanner, StatusPill } from "../components/States";
import { navigate } from "../router";
import { type StringKey, useT } from "../strings";
import { useCommand } from "../useCommand";
import { usePoll } from "../usePoll";
import { venueTime } from "../venueTime";
import { SettingsTabs } from "./SettingsTabs";

type Place = Schemas["VenueRow"];
type Project = Schemas["EventSummary"];
type Config = Schemas["ConfigResponse"];

/** A new place in two steps (ADR-0019 amendment): its name and location (the map pin, required, as a WhatsApp
 *  customer shares one), then its key board and default pickup point. Opens the new place's Projects tab. */
function AddPlace({ disabled, onClose, onCreated }: { disabled: boolean; onClose: () => void;
  onCreated: (id: number) => void }) {
  const { t } = useT();
  const empty = { name: "", hooks: "", pickup_point_ar: "", pickup_point_en: "" };
  const [form, setForm] = useState(empty);
  const [pin, setPin] = useState<Pin | null>(null);
  const [step, setStep] = useState<1 | 2>(1);
  const { run, busy, problem, setProblem } = useCommand();
  const set = (k: keyof typeof empty, v: string) => setForm((f) => ({ ...f, [k]: v }));
  function next(e: FormEvent) {
    e.preventDefault();
    if (!form.name.trim()) return setProblem(t("error_invalid_input"));
    if (!pin) return setProblem(t("error_place_location_required"));
    setProblem("");
    setStep(2);
  }
  function submit(e: FormEvent) {
    e.preventDefault();
    if (!pin || !/^\d+$/.test(form.hooks.trim())) return setProblem(t("error_invalid_input"));
    void run((key) => api.createPlace({ name: form.name.trim(), location: pin, time_zone: "Asia/Riyadh",
      hooks: Number(form.hooks.trim()), pickup_point_ar: form.pickup_point_ar.trim(),
      pickup_point_en: form.pickup_point_en.trim() }, key),
    (r) => onCreated(r.id));
  }
  return (
    <section className="card" aria-labelledby="add-place-h" data-testid="add-place">
      <div className="card-head">
        <h2 id="add-place-h"><Icon name="pin" /> {t("addPlace")}</h2>
        <span className="muted">{step === 1 ? t("addPlaceStep1") : t("addPlaceStep2")}</span>
      </div>
      {step === 1 ? (
        <form className="form-stack" onSubmit={next} noValidate>
          <label className="field"><span>{t("placeName")}</span>
            <input value={form.name} maxLength={120} autoFocus onChange={(e) => set("name", e.target.value)} /></label>
          <MapPicker value={pin} onChange={setPin} label={t("placeLocation")} />
          {problem ? <p className="form-error" role="alert">{problem}</p> : null}
          <div className="row-actions start">
            <button type="submit" className="btn btn-primary">{t("next")}</button>
            <button type="button" className="btn btn-quiet" onClick={onClose}>{t("cancel")}</button>
          </div>
        </form>
      ) : (
        <form className="form-grid" onSubmit={submit} noValidate>
          <label className="field"><span>{t("keyHooks")}</span>
            <input dir="ltr" inputMode="numeric" value={form.hooks} autoFocus onChange={(e) => set("hooks", e.target.value)} /></label>
          <label className="field"><span>{t("pickupAr")}</span>
            <input dir="rtl" lang="ar" value={form.pickup_point_ar} maxLength={120} onChange={(e) => set("pickup_point_ar", e.target.value)} /></label>
          <label className="field"><span>{t("pickupEn")}</span>
            <input dir="ltr" lang="en" value={form.pickup_point_en} maxLength={120} onChange={(e) => set("pickup_point_en", e.target.value)} /></label>
          {problem ? <p className="form-error span-all" role="alert">{problem}</p> : null}
          <div className="row-actions start span-all">
            <button type="submit" className="btn btn-primary" data-mutation disabled={disabled || busy}>{t("createPlace")}</button>
            <button type="button" className="btn btn-quiet" onClick={() => setStep(1)}>{t("back")}</button>
          </div>
        </form>
      )}
    </section>
  );
}

function PlaceDetails({ place, disabled, onDone }: { place: Place; disabled: boolean; onDone: () => void }) {
  const { t } = useT();
  const fromServer = () => ({ name: place.name, hooks: String(place.key_hooks),
    pickup_point_ar: place.pickup_point_ar, pickup_point_en: place.pickup_point_en });
  const [form, setForm] = useState(fromServer);
  const { run, busy, problem, done, setProblem } = useCommand();
  const serverKey = JSON.stringify(fromServer());
  useEffect(() => setForm(JSON.parse(serverKey)), [serverKey]);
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
      <button type="submit" className="btn btn-primary" data-mutation disabled={disabled || busy}>
        <Icon name="pin" /> {t("newEvent")}
      </button>
      {problem ? <p className="form-error span-all" role="alert">{problem}</p> : null}
    </form>
  );
}

/** The place's location, moved on the map (the same pin the parking map opens on). */
function PlaceLocation({ place, disabled, onDone }: { place: Place; disabled: boolean; onDone: () => void }) {
  const { t } = useT();
  const [pin, setPin] = useState<Pin | null>(place.centre);
  const { run, busy, problem, done } = useCommand();
  const moved = !!pin && (pin.lat !== place.centre?.lat || pin.lng !== place.centre?.lng);
  return (
    <section className="card" aria-labelledby="place-location-h">
      <h2 id="place-location-h"><Icon name="pin" /> {t("placeLocation")}</h2>
      <MapPicker value={pin} onChange={setPin} label={t("placeLocation")} />
      {problem ? <p className="form-error" role="alert">{problem}</p> : null}
      {done && !problem && !moved ? <p className="muted" role="status">{t("saved")}</p> : null}
      <button type="button" className="btn btn-primary" data-mutation disabled={disabled || busy || !moved}
        onClick={() => pin && run((key) => api.updatePlace(place.id, { location: pin }, key), onDone)}>
        {t("saveLocation")}
      </button>
    </section>
  );
}

type PlaceTab = "projects" | "details" | "zones" | "defaults";
const PLACE_TABS: [PlaceTab, StringKey][] = [["projects", "tabProjects"], ["details", "placeDetails"],
  ["zones", "zonesTitle"], ["defaults", "tabDefaults"]];

function Projects({ place, projects, disabled, refresh }: { place: Place; projects: Project[]; disabled: boolean;
  refresh: () => void }) {
  const { t, state, lang } = useT();
  const go = (href: string) => (e: React.MouseEvent) => { e.preventDefault(); navigate(href); };
  const current = projects.filter((e) => !e.archived);
  const archived = projects.filter((e) => e.archived);
  return (
    <>
      <section className="card" aria-labelledby="projects-h">
        <h2 id="projects-h">{t("projectsHere")}</h2>
        {current.length === 0 ? <Empty text={t("noProjects")} /> : null}
        <ul className="rows">
          {current.map((e) => (
            <li key={e.id} className="row" data-testid={`event-${e.id}`}>
              <span className="row-title">{e.name}</span>
              <span className="row-meta">{venueTime(e.starts_at, lang, e.time_zone)}</span>
              <StatusPill tone={e.status === "OPEN" ? "success" : "neutral"} icon={e.status === "OPEN" ? "check" : "clock"}
                label={state(e.status)} />
              <span className="row-actions">
                {e.status === "OPEN" ? (
                  <a className="btn btn-secondary" href={`/events/${e.id}`} onClick={go(`/events/${e.id}`)}>{t("live")}</a>
                ) : null}
                <a className="btn btn-secondary" href={`/events/${e.id}/settings`} onClick={go(`/events/${e.id}/settings`)}>
                  <Icon name="edit" /> {t("settingsLink")}
                </a>
                <a className="btn btn-secondary" href={`/events/${e.id}/report`} onClick={go(`/events/${e.id}/report`)}>
                  {t("report")}
                </a>
                {e.status === "OPEN" ? <CloseEvent eventId={e.id} disabled={disabled} onDone={refresh} /> : null}
              </span>
            </li>
          ))}
        </ul>
      </section>
      {place.archived ? null : (
        <section className="card" aria-labelledby="new-project-h">
          <h2 id="new-project-h"><Icon name="pin" /> {t("newEvent")}</h2>
          <p className="muted">{t("newProjectHint")}</p>
          {place.centre ? null : <p className="notice" role="status">{t("error_place_location_required")}</p>}
          <NewProject place={place} disabled={disabled || !place.centre} onDone={refresh} />
        </section>
      )}
      {archived.length > 0 ? (
        <details className="card" data-testid="archived-projects">
          <summary>{t("archivedProjects")} (<Id>{archived.length}</Id>)</summary>
          <ul className="rows">
            {archived.map((e) => (
              <li key={e.id} className="row is-disabled" data-testid={`event-${e.id}`}>
                <span className="row-title">{e.name}</span>
                <span className="row-meta">{venueTime(e.starts_at, lang, e.time_zone)}</span>
                <StatusPill tone="neutral" icon="clock" label={t("archivedPill")} />
                <span className="row-actions">
                  <a className="btn btn-secondary" href={`/events/${e.id}/settings`} onClick={go(`/events/${e.id}/settings`)}>
                    {t("settingsLink")}
                  </a>
                  <a className="btn btn-secondary" href={`/events/${e.id}/report`} onClick={go(`/events/${e.id}/report`)}>
                    {t("report")}
                  </a>
                </span>
              </li>
            ))}
          </ul>
        </details>
      ) : null}
    </>
  );
}

/** One place (the parent) and its projects (the children), in tabs: Projects, Details, Zones, Defaults. */
function PlacePage({ place, tab, config, projects, disabled, refresh }: { place: Place; tab: PlaceTab;
  config: Config; projects: Project[]; disabled: boolean; refresh: () => void }) {
  const readOnly = disabled; // the page's own staleness: Restore stays available on an archived place
  const { t, lang } = useT();
  const go = (href: string) => (e: React.MouseEvent) => { e.preventDefault(); navigate(href); };
  const open = projects.filter((e) => e.status === "OPEN" && !e.archived).length;
  const current = projects.filter((e) => !e.archived).length;
  disabled = disabled || place.archived; // read-only until restored (ADR-0024)
  return (
    <div className="place-page" data-testid={`place-${place.id}`}>
      <a className="back-link" href="/settings/operation" onClick={go("/settings/operation")}>
        {lang === "ar" ? "→" : "←"} {t("allPlaces")}</a>
      <h2 className="page-subtitle"><Icon name="pin" /> {place.name}</h2>
      <p className="muted place-facts">
        {place.centre ? <a href={mapsUrl(place.centre)} target="_blank" rel="noopener noreferrer">{t("openInMaps")}</a>
          : <span className="is-warn">{t("placeNoLocation")}</span>}
        <span>{t("keyHooks")}: <Id>{place.key_hooks}</Id></span>
        <span>{open} {t("projectsOpen")} · {current} {t("projectsTotal")}</span>
      </p>
      {place.archived ? (
        <ArchivedBanner disabled={readOnly} restore={(key) => api.restorePlace(place.id, key)} onDone={refresh} />
      ) : null}
      <nav className="subtabs subtabs-secondary" aria-label={place.name}>
        {PLACE_TABS.map(([key, label]) => (
          <a key={key} href={`/settings/places/${place.id}/${key}`} aria-current={tab === key ? "page" : undefined}
            onClick={go(`/settings/places/${place.id}/${key}`)}>{t(label)}</a>
        ))}
      </nav>
      {tab === "projects" ? <Projects place={place} projects={projects} disabled={disabled} refresh={refresh} /> : null}
      {tab === "details" ? (
        <>
          <section className="card" aria-labelledby="place-details-h">
            <h2 id="place-details-h">{t("placeDetails")}</h2>
            <PlaceDetails place={place} disabled={disabled} onDone={refresh} />
          </section>
          <PlaceLocation key={`${place.centre?.lat},${place.centre?.lng}`} place={place} disabled={disabled} onDone={refresh} />
          {place.archived ? null : (
            <RemoveCard kind="place" disabled={disabled} check={() => api.placeRemoval(place.id)}
              remove={(key) => api.removePlace(place.id, key)}
              onDone={(result) => { refresh(); if (result === "deleted") navigate("/settings/operation"); }} />
          )}
        </>
      ) : null}
      {tab === "zones" ? (
        <section className="card" aria-labelledby="zones-h">
          <h2 id="zones-h">{t("zonesTitle")}</h2>
          <p className="muted">{t("zoneOffHint")}</p>
          <ul className="rows">
            {place.zones.map((z) => (
              <ZoneRow key={`${z.id}|${z.label_ar}|${z.label_en}|${z.active}`} zone={z} disabled={disabled} onChanged={refresh} />
            ))}
          </ul>
          <AddZone label="addZone" disabled={disabled} add={(body, key) => api.venueZone(place.id, body, key).then((r) => { refresh(); return r; })} />
        </section>
      ) : null}
      {tab === "defaults" ? (
        <>
          <p className="muted">{t("placesHint")}</p>
          <section className="card" aria-labelledby="timings-h">
            <h2 id="timings-h">{t("placeTimings")}</h2>
            <ScopedTimings own={place.timings} parent={config.timings} resetLabel="resetToCompany" disabled={disabled}
              save={(changes, key) => api.placeTimings(place.id, changes, key).then((r) => { refresh(); return r; })} />
          </section>
          <section className="card" aria-labelledby="messages-h">
            <h2 id="messages-h">{t("placeMessages")}</h2>
            <ScopedTemplates own={place.template_overrides}
              inherited={config.template_overrides} catalogue={config.catalogue} resetLabel="resetToCompany" disabled={disabled}
              save={(overrides, key) => api.placeTemplates(place.id, overrides, key).then((r) => { refresh(); return r; })} />
          </section>
        </>
      ) : null}
    </div>
  );
}

/** The list of places: each with its open and total projects, and whether its location is set. */
function PlaceList({ places, projects, showArchived }: { places: Place[]; projects: Project[]; showArchived: boolean }) {
  const { t } = useT();
  const shown = places.filter((p) => showArchived || !p.archived);
  if (shown.length === 0) return <Empty text={t("noPlaces")} />;
  return (
    <ul className="list">
      {shown.map((p) => {
        const mine = projects.filter((e) => e.venue_id === p.id && !e.archived);
        const open = mine.filter((e) => e.status === "OPEN").length;
        return (
          <li key={p.id}>
            <a className="row-link" href={`/settings/places/${p.id}/projects`} data-testid={`place-link-${p.id}`}
              onClick={(e) => { e.preventDefault(); navigate(`/settings/places/${p.id}/projects`); }}>
              <span className="row-title"><Icon name="pin" /> {p.name}</span>
              <span className="muted">{open} {t("projectsOpen")} · {mine.length} {t("projectsTotal")}</span>
              {p.archived ? <StatusPill tone="neutral" icon="clock" label={t("archivedPill")} /> : null}
              {p.centre || p.archived ? null : <StatusPill tone="warning" icon="alert" label={t("placeNoLocation")} />}
              <span className="row-go"><Icon name="chevron" /></span>
            </a>
          </li>
        );
      })}
    </ul>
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
        <button type="button" className="btn btn-quiet btn-danger-quiet" onClick={() => setConfirming(true)}>{t("closeEvent")}</button>
      )}
      {problem ? <p className="form-error span-all" role="alert">{problem}</p> : null}
    </>
  );
}

/** Settings → Places and projects: the places (parents), and inside each its projects (children) (ADR-0019). */
export function Manage({ me, placeId, tab = "projects" }: { me: Me; placeId?: number; tab?: string }) {
  const { t } = useT();
  const places = usePoll(api.allVenues, 60_000, []);
  const projects = usePoll(api.allEvents, 30_000, []);
  const [showArchived, setShowArchived] = useState(false);
  const config = usePoll(api.config, 60_000, []);
  const [adding, setAdding] = useState(false);
  const refresh = () => { void places.refresh(); void projects.refresh(); void config.refresh(); };
  const stale = places.stale || projects.stale || config.stale;
  const placeTab = (PLACE_TABS.find(([key]) => key === tab)?.[0] ?? "projects") as PlaceTab;
  return (
    <main className="page">
      <h1>{t("eventsManage")}</h1>
      <SettingsTabs me={me} />
      <StaleBanner show={stale} />
      <PageData poll={places}>
        {(rows) => {
          if (!config.data || !projects.data) return <SkeletonRows />;
          if (placeId !== undefined) {
            const place = rows.find((p) => p.id === placeId);
            return place ? (
              <PlacePage place={place} tab={placeTab} config={config.data} disabled={stale} refresh={refresh}
                projects={projects.data.filter((e) => e.venue_id === place.id)} />
            ) : <Empty text={t("noPlaces")} />;
          }
          return (
            <>
              <p className="muted">{t("placesListHint")}</p>
              {adding ? (
                <AddPlace disabled={stale} onClose={() => setAdding(false)} onCreated={(id) => {
                  setAdding(false);
                  void places.refresh().then(() => navigate(`/settings/places/${id}/projects`));
                }} />
              ) : (
                <button type="button" className="btn btn-primary" onClick={() => setAdding(true)}>
                  <Icon name="pin" /> {t("addPlace")}
                </button>
              )}
              {rows.some((p) => p.archived) ? (
                <label className="choice">
                  <input type="checkbox" checked={showArchived} onChange={(e) => setShowArchived(e.target.checked)} />
                  <span>{t("showArchived")}</span>
                </label>
              ) : null}
              <PlaceList places={rows} projects={projects.data} showArchived={showArchived} />
            </>
          );
        }}
      </PageData>
    </main>
  );
}
