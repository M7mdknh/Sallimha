import { useEffect, useState } from "react";

import { api, isAdmin, type Me, type Schemas } from "../api/client";
import { Icon } from "../components/Icon";
import { PlaceMapLink } from "../components/PlaceMapLink";
import { Id, LoadFailed, SkeletonRows, StaleBanner } from "../components/States";
import { navigate, usePath } from "../router";
import { useT, type StringKey } from "../strings";
import { usePoll } from "../usePoll";
import { rememberZone } from "../venueTime";

type Project = Schemas["EventSummary"];

/** Operations' sections: cars first, then incidents, carryover (admins) and outages. One row of tabs, the same on
 *  every Operations screen, so supervisors never hunt through the top navigation for an exception. */
export function OpsTabs({ me, eventId }: { me: Me; eventId?: number }) {
  const { t } = useT();
  const path = usePath();
  const tabs: [string, StringKey, string][] = [];
  if (eventId) tabs.push([`/events/${eventId}`, "opsCars", "car"], [`/events/${eventId}/incidents`, "navIncidents", "alert"]);
  if (isAdmin(me)) tabs.push(["/carryover", "navCarryover", "key"]);
  tabs.push(["/outages", "navOutages", "message"]);
  const current = tabs.map(([href]) => href).filter((href) =>
    path === href || path.startsWith(`${href}/`) || (href.endsWith(`/${eventId}`) && path.includes(`/${eventId}/tickets`)))
    .sort((a, b) => b.length - a.length)[0];
  return (
    <nav className="subtabs" aria-label={t("navOps")}>
      {tabs.map(([href, label, icon]) => (
        <a key={href} href={href} aria-current={href === current ? "page" : undefined}
          onClick={(e) => { e.preventDefault(); navigate(href); }}>
          <Icon name={icon} size={18} /> {t(label)}
        </a>
      ))}
    </nav>
  );
}

/** /operations: one card per project this person may see (every open project for an admin, assigned ones for a
 *  supervisor), with its live counts. Each project is worked on its own page; nothing from two projects is mixed. */
export function OpsHome({ me }: { me: Me }) {
  const { t } = useT();
  const { data, error, refresh, stale } = usePoll(api.events, 15_000, []);
  const open = data?.filter((e) => e.status === "OPEN") ?? [];
  const enter = (e: Project) => (ev: React.MouseEvent) => {
    ev.preventDefault();
    rememberZone(e.time_zone);
    navigate(`/events/${e.id}`);
  };
  return (
    <main className="page">
      <h1>{t("navOps")}</h1>
      <StaleBanner show={stale} />
      {data === null && error ? <LoadFailed onRetry={refresh} /> : null}
      {data === null && !error ? <SkeletonRows /> : null}
      {data && open.length === 0 ? (
        <section className="state-block">
          <Icon name="clock" />
          <h2>{t("opsNoOperation")}</h2>
          <p className="muted">{isAdmin(me) ? t("opsNoOperationBody") : t("opsNoOperationSupervisor")}</p>
          {isAdmin(me) ? (
            <button type="button" className="btn btn-primary" onClick={() => navigate("/settings/operation")}>
              {t("navEvents")}
            </button>
          ) : null}
        </section>
      ) : null}
      {open.length ? (
        <>
          <p className="muted">{isAdmin(me) ? t("opsChooseAdmin") : t("opsChooseMine")}</p>
          <ul className="project-cards">
            {open.map((e) => (
              <li key={e.id}>
                <a className="project-card" href={`/events/${e.id}`} onClick={enter(e)} data-testid={`project-${e.id}`}>
                  <span className="project-card-title">{e.name}</span>
                  <span className="muted"><Icon name="pin" size={16} /> {e.venue}</span>
                  {e.counts ? (
                    <dl className="project-card-counts">
                      <div><dt>{t("countParked")}</dt><dd><Id>{e.counts.parked}</Id></dd></div>
                      <div className={e.counts.waiting ? "is-warn" : undefined}>
                        <dt>{t("countWaiting")}</dt><dd><Id>{e.counts.waiting}</Id></dd></div>
                      <div className={e.counts.incidents ? "is-alert" : undefined}>
                        <dt>{t("countIncidents")}</dt><dd><Id>{e.counts.incidents}</Id></dd></div>
                    </dl>
                  ) : null}
                  <span className="project-card-go">{t("openProjectOps")} <Icon name="chevron" size={18} /></span>
                </a>
                <PlaceMapLink url={e.maps_url} />
              </li>
            ))}
          </ul>
        </>
      ) : null}
    </main>
  );
}

/** The operation a page works on: the one last opened in this tab, else the single open one. */
export function useActiveEvent(hint?: number): { eventId?: number; loading: boolean } {
  const [resolved, setResolved] = useState<number | undefined>(hint);
  const [loading, setLoading] = useState(hint === undefined);
  useEffect(() => {
    if (hint !== undefined) { setResolved(hint); setLoading(false); return; }
    let live = true;
    api.events().then((rows) => {
      const open = rows.filter((e) => e.status === "OPEN");
      if (live) {
        if (open.length === 1) rememberZone(open[0].time_zone);
        setResolved(open.length === 1 ? open[0].id : undefined);
      }
    }).catch(() => undefined).finally(() => { if (live) setLoading(false); });
    return () => { live = false; };
  }, [hint]);
  return { eventId: resolved, loading };
}
