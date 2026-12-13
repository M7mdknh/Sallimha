import { api, type ValetWork } from "../api/client";
import { formatElapsed } from "../elapsed";
import { Icon } from "../components/Icon";
import { PlaceMapLink } from "../components/PlaceMapLink";
import { Id } from "../components/States";
import { navigate } from "../router";
import { useT, type StringKey } from "../strings";
import { venueHM } from "../venueTime";
import { TaskCard } from "./TaskCard";
import { useAction } from "./useAction";

function Availability({ work, refresh }: { work: ValetWork; refresh: () => Promise<void> }) {
  const { t } = useT();
  const shift = work.shift!;
  const { run, busy, problem } = useAction(refresh);
  const available = shift.availability === "available";
  return (
    <section className="card availability" aria-labelledby="avail-h">
      <h2 id="avail-h" className="visually-hidden">{t("availability")}</h2>
      <div className="segmented" role="group" aria-label={t("availability")}>
        <button type="button" aria-pressed={available} disabled={busy !== null}
          onClick={() => !available && run("available", (key) => api.valet.availability(true, key))}>
          <Icon name="check" size={18} /> {t("availableNow")}
        </button>
        <button type="button" aria-pressed={!available} disabled={busy !== null}
          onClick={() => available && run("break", (key) => api.valet.availability(false, key))}>
          <Icon name="clock" size={18} /> {t("onBreak")}
        </button>
      </div>
      {shift.availability === "break_pending" ? <p className="muted">{t("breakPending")}</p> : null}
      {shift.availability === "unavailable" ? <p className="muted">{t("unavailableHint")}</p> : null}
      {problem ? <p className="form-error" role="alert">{problem}</p> : null}
    </section>
  );
}

/** The open list (ADR-0014): every waiting request of this operation, the longest wait first. Any free valet takes
 *  one; the first tap wins and the others see it disappear. The car this valet parked is marked, nothing more. */
function WaitingCars({ work, refresh }: { work: ValetWork; refresh: () => Promise<void> }) {
  const { t } = useT();
  const { run, busy, problem } = useAction(refresh);
  const rows = work.requests;
  const blocked = rows.length > 0 && !work.can_take;
  return (
    <section className="card waiting" aria-labelledby="waiting-h" data-testid="waiting-list">
      <h2 id="waiting-h">{t("openListTitle")} <span className="count"><Id>{rows.length}</Id></span></h2>
      {rows.length === 0 ? <p className="muted">{t("noWaitingCars")}</p> : null}
      {blocked ? <p className="muted">{work.task ? t("finishCarFirst") : t("takeWhenAvailable")}</p> : null}
      {problem ? <p className="form-error" role="alert">{problem}</p> : null}
      {rows.length ? (
        <ul className="waiting-rows">
          {rows.map((r) => (
            <li key={r.request_id} className={`waiting-row is-${r.level}`} data-testid="waiting-row"
              data-ticket={r.ticket}>
              <div className="waiting-main">
                <p className="waiting-car">{r.vehicle}</p>
                <p className="waiting-meta">
                  <Id>{r.ticket}</Id>
                  {r.location ? <> · <Id>{r.location}</Id></> : null}
                  {r.hook != null ? <> · {t("hookShort")} <Id>{r.hook}</Id></> : null}
                </p>
                <p className="waiting-tags">
                  <span className="waited">{t("waitedLabel")} <Id>{formatElapsed(r.waited_s)}</Id></span>
                  {r.level !== "ok" ? (
                    <span className="tag tag-late">{t(r.level === "very_late" ? "waitCritical" : "waitLate")}</span>
                  ) : null}
                  {r.mine ? <span className="tag tag-mine">{t("youParkedIt")}</span> : null}
                </p>
              </div>
              {work.can_take ? (
                <button type="button" className="btn btn-primary" disabled={busy !== null}
                  onClick={() => run(`take:${r.request_id}`, (key) => api.valet.take(r.request_id, key))}>
                  <Icon name="car" /> {t("takeIt")}
                </button>
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}

export function MyWork({ work, refresh, serverNow }: { work: ValetWork; refresh: () => Promise<void>;
  serverNow: () => number }) {
  const { t, lang } = useT();
  if (!work.shift && !work.task && !work.intake) {
    return (
      <main className="valet-page">
        <section className="state-block" data-testid="no-shift">
          <Icon name="clock" />
          <h2>{t("noShiftTitle")}</h2>
          <p className="muted">{t("noShiftBody")}</p>
          {work.assigned ? (
            <>
              <p>{t("noShiftAssigned")} <strong>{work.assigned.event}</strong> — {work.assigned.venue}</p>
              <PlaceMapLink url={work.assigned.maps_url} button />
            </>
          ) : null}
          <button type="button" className="btn btn-secondary" onClick={() => void refresh()}>
            <Icon name="refresh" /> {t("retry")}
          </button>
        </section>
      </main>
    );
  }
  const waiting = work.requests.length > 0;
  return (
    <main className="valet-page">
      {work.shift ? (
        <p className="valet-event"><strong>{work.shift.event.name}</strong> · {work.shift.event.venue}{" "}
          <PlaceMapLink url={work.shift.event.maps_url} /></p>
      ) : null}
      {work.shift?.assisted ? <p className="notice notice-warning" role="status">{t("assistedNote")}</p> : null}
      {work.customer_messages === "delayed" ? (
        <p className="notice notice-warning" role="status"><Icon name="message" /> {t("customerDelayed")}</p>
      ) : null}
      {work.task ? <TaskCard task={work.task} work={work} refresh={refresh} serverNow={serverNow} /> : null}
      {work.intake ? <TaskCard task={work.intake} work={work} refresh={refresh} serverNow={serverNow} /> : null}
      {/* A customer already waiting comes before registering a new car (ADR-0014). */}
      {/* One key in both places: when a lost tap empties the list it moves below, keeping its "another valet took
          it" message instead of being remounted without it. */}
      {work.shift && waiting ? <WaitingCars key="waiting" work={work} refresh={refresh} /> : null}
      {work.task || work.intake ? null : (
        <section className="card task-card is-idle" data-testid="task-card" data-step="none">
          <h2>{t("noTask")}</h2>
          <p className="muted">{t("noTaskHint")}</p>
          {/* A customer already waiting is the one obvious next action; registering stays available but secondary. */}
          <button type="button" className={`btn btn-big ${waiting && work.can_take ? "btn-secondary" : "btn-primary"}`}
            onClick={() => navigate("/register")}
            disabled={work.shift?.availability !== "available"}>
            <Icon name="car" /> {t("registerCar")}
          </button>
        </section>
      )}
      {work.shift && !waiting ? <WaitingCars key="waiting" work={work} refresh={refresh} /> : null}
      {work.shift ? <Availability work={work} refresh={refresh} /> : null}
      {work.recent.length ? (
        <section className="card" aria-labelledby="recent-h">
          <h2 id="recent-h">{t("recentWork")}</h2>
          <ul className="recent">
            {work.recent.map((r) => (
              <li key={`${r.type}-${r.ticket}-${r.at}`}>
                <Id>{r.ticket}</Id>
                <span>{t(`done_${r.type}` as StringKey)}</span>
                <span className="muted"><Id>{venueHM(r.at, lang)}</Id></span>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </main>
  );
}
