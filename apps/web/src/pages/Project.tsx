import { type FormEvent, useEffect, useState } from "react";

import { api, type Me, type Schemas } from "../api/client";
import { Icon } from "../components/Icon";
import { ArchivedBanner, RemoveCard } from "../components/Removal";
import { AddZone, ScopedTemplates, ScopedTimings, ZoneRow } from "../components/Scoped";
import { Empty, Id, PageData, StaleBanner, StatusPill } from "../components/States";
import { navigate } from "../router";
import { useT, type StringKey } from "../strings";
import { useCommand } from "../useCommand";
import { usePoll } from "../usePoll";

type Settings = Schemas["ProjectSettings"];
type Person = Schemas["StaffRow"];

/** Who works this project: valets and supervisors on or off its team (a new project starts with the last one's). */
function ProjectTeam({ eventId, people, disabled, onChanged }: { eventId: number; people: Person[]; disabled: boolean;
  onChanged: () => void }) {
  const { t } = useT();
  const { run, busy, problem } = useCommand();
  const rows = people.filter((p) => p.enabled && p.role !== "ADMIN");
  return (
    <section className="card" aria-labelledby="team-h" data-testid="project-team">
      <h2 id="team-h"><Icon name="users" /> {t("projectTeam")}</h2>
      <p className="muted">{t("projectTeamHint")}</p>
      {rows.length > 0 && !rows.some((p) => p.event_ids.includes(eventId)) ? (
        <p className="notice" role="status" data-testid="team-empty">{t("projectTeamEmpty")}</p>
      ) : null}
      {rows.length === 0 ? <Empty text={t("staffEmpty")} /> : null}
      <ul className="rows">
        {rows.map((p) => {
          const on = p.event_ids.includes(eventId);
          return (
            <li key={p.id} className="row" data-testid={`team-${p.id}`}>
              <span className="row-title">{p.full_name}</span>
              <StatusPill tone="info" icon="user" label={t(`role_${p.role}` as StringKey)} />
              {on ? <StatusPill tone="success" icon="users" label={t("onTeam")} /> : null}
              <span className="row-actions">
                <button type="button" className={`btn ${on ? "btn-quiet" : "btn-secondary"}`} data-mutation
                  disabled={disabled || busy} onClick={() => run((key) => api.setTeam(p.id, eventId, !on, key), onChanged)}>
                  {on ? t("takeOffTeam") : t("putOnTeam")}
                </button>
              </span>
            </li>
          );
        })}
      </ul>
      {problem ? <p className="form-error" role="alert">{problem}</p> : null}
    </section>
  );
}

/** The place's zones (shown or hidden here) and this project's own extra zones (renamed, turned off). */
function ProjectZones({ settings, disabled, onChanged }: { settings: Settings; disabled: boolean; onChanged: () => void }) {
  const { t, lang } = useT();
  const { run, busy, problem } = useCommand();
  const placeZones = settings.zones.filter((z) => z.source === "place");
  const own = settings.zones.filter((z) => z.source === "project");
  return (
    <section className="card" aria-labelledby="zones-h" data-testid="project-zones">
      <h2 id="zones-h"><Icon name="pin" /> {t("zonesTitle")}</h2>
      <p className="muted">{t("zoneOffHint")}</p>
      <ul className="rows">
        {placeZones.map((z) => (
          <li key={z.id} className={`row ${z.hidden || !z.active ? "is-disabled" : ""}`} data-testid={`zone-${z.code}`}>
            <span className="row-title"><Id>{z.code}</Id> {lang === "ar" ? z.label_ar : z.label_en}</span>
            {!z.active ? <StatusPill tone="neutral" icon="x" label={t("zoneOff")} /> : null}
            {z.hidden ? <StatusPill tone="warning" icon="x" label={t("hiddenHere")} /> : null}
            {z.parked > 0 ? <span className="row-meta"><Id>{z.parked}</Id> {t("parkedInZone")}</span> : null}
            <span className="row-actions">
              <button type="button" className="btn btn-quiet" data-mutation disabled={disabled || busy}
                onClick={() => run((key) => api.projectZoneHidden(settings.id, z.id, !z.hidden, key), onChanged)}>
                {z.hidden ? t("showHere") : t("hideHere")}
              </button>
            </span>
          </li>
        ))}
        {own.map((z) => (
          <ZoneRow key={`${z.id}|${z.label_ar}|${z.label_en}|${z.active}`} zone={z} disabled={disabled} onChanged={onChanged}>
            <StatusPill tone="info" icon="pin" label={t("projectZone")} />
          </ZoneRow>
        ))}
      </ul>
      {problem ? <p className="form-error" role="alert">{problem}</p> : null}
      <AddZone label="addProjectZone" disabled={disabled}
        add={(body, key) => api.projectZone(settings.id, body, key).then((r) => { onChanged(); return r; })} />
    </section>
  );
}

function ProjectPickup({ settings, disabled, onChanged }: { settings: Settings; disabled: boolean; onChanged: () => void }) {
  const { t } = useT();
  const serverKey = JSON.stringify({ pickup_point_ar: settings.pickup_point_ar, pickup_point_en: settings.pickup_point_en });
  const [form, setForm] = useState(() => JSON.parse(serverKey) as { pickup_point_ar: string; pickup_point_en: string });
  const { run, busy, problem, done } = useCommand();
  useEffect(() => setForm(JSON.parse(serverKey)), [serverKey]);
  const changed = Boolean(settings.pickup_point_ar || settings.pickup_point_en);
  function submit(e: FormEvent) {
    e.preventDefault();
    void run((key) => api.projectPickup(settings.id, { pickup_point_ar: form.pickup_point_ar.trim(),
      pickup_point_en: form.pickup_point_en.trim() }, key), onChanged);
  }
  return (
    <section className="card" aria-labelledby="pickup-h">
      <h2 id="pickup-h"><Icon name="pin" /> {t("pickupTitle")}</h2>
      <p className="muted">{t("pickupFollowsHint")}</p>
      <form className="form-grid" onSubmit={submit} noValidate>
        <label className="field"><span>{t("pickupAr")}</span>
          <input dir="rtl" lang="ar" value={form.pickup_point_ar} maxLength={120} placeholder={settings.place_pickup_point_ar}
            onChange={(e) => setForm((f) => ({ ...f, pickup_point_ar: e.target.value }))} /></label>
        <label className="field"><span>{t("pickupEn")}</span>
          <input dir="ltr" lang="en" value={form.pickup_point_en} maxLength={120} placeholder={settings.place_pickup_point_en}
            onChange={(e) => setForm((f) => ({ ...f, pickup_point_en: e.target.value }))} /></label>
        {problem ? <p className="form-error span-all" role="alert">{problem}</p> : null}
        {done && !problem ? <p className="muted span-all" role="status">{t("saved")}</p> : null}
        <div className="span-all row-actions start">
          <button type="submit" className="btn btn-primary" data-mutation disabled={disabled || busy}>{t("save")}</button>
          {changed ? (
            <button type="button" className="btn btn-quiet" data-mutation disabled={disabled || busy}
              onClick={() => run((key) => api.projectPickup(settings.id, { pickup_point_ar: "", pickup_point_en: "" }, key), onChanged)}>
              {t("resetToPlace")}
            </button>
          ) : null}
        </div>
      </form>
    </section>
  );
}

/** The project's name and start, in the place's wall-clock time (ADR-0024). */
function ProjectDetails({ settings, disabled, onChanged }: { settings: Settings; disabled: boolean; onChanged: () => void }) {
  const { t } = useT();
  const serverKey = JSON.stringify({ name: settings.name, starts_at: settings.starts_at_local });
  const [form, setForm] = useState(() => JSON.parse(serverKey) as { name: string; starts_at: string });
  const { run, busy, problem, done, setProblem } = useCommand();
  useEffect(() => setForm(JSON.parse(serverKey)), [serverKey]);
  function submit(e: FormEvent) {
    e.preventDefault();
    if (!form.name.trim() || !form.starts_at) return setProblem(t("error_invalid_input"));
    void run((key) => api.projectDetails(settings.id, { name: form.name.trim(), starts_at_local: form.starts_at }, key),
      onChanged);
  }
  return (
    <section className="card" aria-labelledby="project-details-h" data-testid="project-details">
      <h2 id="project-details-h"><Icon name="edit" /> {t("projectDetails")}</h2>
      <form className="form-grid" onSubmit={submit} noValidate>
        <label className="field"><span>{t("name")}</span>
          <input value={form.name} maxLength={160} onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))} /></label>
        <label className="field"><span>{t("startsAt")}</span>
          <input type="datetime-local" dir="ltr" value={form.starts_at}
            onChange={(e) => setForm((f) => ({ ...f, starts_at: e.target.value }))} /></label>
        {problem ? <p className="form-error span-all" role="alert">{problem}</p> : null}
        {done && !problem ? <p className="muted span-all" role="status">{t("saved")}</p> : null}
        <div className="span-all">
          <button type="submit" className="btn btn-primary" data-mutation disabled={disabled || busy}>{t("save")}</button>
        </div>
      </form>
    </section>
  );
}

/** One project's settings (ADR-0019): it follows its place except what is changed here. */
export function Project({ eventId, me: _me }: { eventId: number; me: Me }) {
  const { t, lang } = useT();
  const poll = usePoll(() => api.projectSettings(eventId), 30_000, [eventId]);
  const people = usePoll(api.staff, 30_000, []);
  const config = usePoll(api.config, 60_000, []);
  const refresh = () => { void poll.refresh(); void people.refresh(); };
  const stale = poll.stale || people.stale || config.stale;
  return (
    <main className="page">
      <StaleBanner show={stale} />
      <PageData poll={poll}>
        {(s) => (
          <>
            {/* Place › Project: the parent is always one tap away (ADR-0019). */}
            <nav className="breadcrumb" aria-label={t("breadcrumb")}>
              <a href="/settings/operation" onClick={(e) => { e.preventDefault(); navigate("/settings/operation"); }}>
                {t("allPlaces")}</a>
              <span aria-hidden="true">{lang === "ar" ? "‹" : "›"}</span>
              <a href={`/settings/places/${s.venue_id}/projects`}
                onClick={(e) => { e.preventDefault(); navigate(`/settings/places/${s.venue_id}/projects`); }}>{s.venue_name}</a>
              <span aria-hidden="true">{lang === "ar" ? "‹" : "›"}</span>
              <span aria-current="page">{s.name}</span>
            </nav>
            <h1>{s.name} · {t("projectSettings")}</h1>
            <p className="muted">{t("projectHint")}</p>
            {s.archived ? (
              <ArchivedBanner disabled={stale} restore={(key) => api.restoreProject(s.id, key)} onDone={refresh} />
            ) : null}
            <ProjectDetails settings={s} disabled={stale || s.archived} onChanged={refresh} />
            {people.data ? <ProjectTeam eventId={s.id} people={people.data} disabled={stale || s.archived} onChanged={refresh} /> : null}
            <ProjectZones settings={s} disabled={stale || s.archived} onChanged={refresh} />
            <ProjectPickup settings={s} disabled={stale || s.archived} onChanged={refresh} />
            <section className="card" aria-labelledby="timings-h">
              <h2 id="timings-h"><Icon name="clock" /> {t("timings")}</h2>
              <ScopedTimings own={s.timings} parent={s.place_timings}
                resetLabel="resetToPlace" disabled={stale || s.archived}
                save={(changes, key) => api.projectTimings(s.id, changes, key).then((r) => { refresh(); return r; })} />
            </section>
            {config.data ? (
              <section className="card" aria-labelledby="messages-h">
                <h2 id="messages-h"><Icon name="message" /> {t("templates")}</h2>
                <ScopedTemplates own={s.template_overrides}
                  inherited={s.place_templates} catalogue={config.data.catalogue} resetLabel="resetToPlace"
                  disabled={stale || s.archived}
                  save={(overrides, key) => api.projectTemplates(s.id, overrides, key).then((r) => { refresh(); return r; })} />
              </section>
            ) : null}
            {s.archived ? null : (
              <RemoveCard kind="project" disabled={stale} check={() => api.projectRemoval(s.id)}
                remove={(key) => api.removeProject(s.id, key)}
                onDone={(result) => {
                  if (result === "deleted") navigate(`/settings/places/${s.venue_id}/projects`);
                  else refresh();
                }} />
            )}
          </>
        )}
      </PageData>
    </main>
  );
}
