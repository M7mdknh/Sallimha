import { useState } from "react";

import { api, type ValetWork } from "../api/client";
import { Icon } from "../components/Icon";
import { PlaceMapLink } from "../components/PlaceMapLink";
import { useT } from "../strings";
import { venueTime } from "../venueTime";
import { useAction } from "./useAction";

/** Before any work, the valet enters one project of their team (ADR-0030): its cars, requests and their own work are
 *  then that project's. Without a project to enter, they are told whom to ask. */
export function ProjectPicker({ work, refresh }: { work: ValetWork; refresh: () => Promise<void> }) {
  const { t, lang } = useT();
  const { run, busy, problem } = useAction(refresh);
  if (work.projects.length === 0) {
    return (
      <main className="valet-page">
        <section className="state-block" data-testid="no-shift">
          <Icon name="clock" />
          <h2>{t("noShiftTitle")}</h2>
          <p className="muted">{t("noShiftBody")}</p>
          <button type="button" className="btn btn-secondary" onClick={() => void refresh()}>
            <Icon name="refresh" /> {t("retry")}
          </button>
        </section>
      </main>
    );
  }
  return (
    <main className="valet-page">
      <section className="card project-pick" aria-labelledby="pick-h" data-testid="project-picker">
        <h2 id="pick-h">{t("pickProjectTitle")}</h2>
        <p className="muted">{t("pickProjectBody")}</p>
        <ul className="project-list">
          {work.projects.map((p) => (
            <li key={p.id} className="project-option" data-testid={`project-${p.id}`}>
              <div>
                <p className="project-name">{p.name}</p>
                <p className="muted">{p.venue} · {t("projectStarts")} <bdi>{venueTime(p.starts_at, lang)}</bdi></p>
                <PlaceMapLink url={p.maps_url} />
              </div>
              <button type="button" className="btn btn-primary btn-big" disabled={busy !== null}
                onClick={() => run(`enter:${p.id}`, (key) => api.valet.checkIn(p.id, key))}>
                <Icon name="check" /> {t("enterProject")}
              </button>
            </li>
          ))}
        </ul>
        {problem ? <p className="form-error" role="alert">{problem}</p> : null}
      </section>
    </main>
  );
}

/** The project the valet is working in, always at the top, with leaving it (refused while they hold a car). */
export function ProjectBar({ work, refresh }: { work: ValetWork; refresh: () => Promise<void> }) {
  const { t } = useT();
  const { run, busy, problem } = useAction(refresh);
  const [asking, setAsking] = useState(false);
  const shift = work.shift!;
  const holding = work.task !== null || work.intake !== null;
  return (
    <section className="project-bar" aria-labelledby="project-h" data-testid="project-bar">
      <div className="project-bar-main">
        <span className="project-bar-label">{t("workingIn")}</span>
        <h2 id="project-h" className="project-name">{shift.event.name}</h2>
        <p className="project-bar-place">{shift.event.venue} <PlaceMapLink url={shift.event.maps_url} /></p>
      </div>
      {asking ? (
        <div className="project-leave" role="group" aria-labelledby="leave-q">
          <p id="leave-q">{holding ? t("leaveHoldingCar") : t("leaveConfirm")}</p>
          <div className="row-actions start">
            {holding ? null : (
              <button type="button" className="btn btn-danger" disabled={busy !== null}
                onClick={() => run("leave", (key) => api.valet.checkOut(key), () => setAsking(false))}>
                {t("leaveYes")}
              </button>
            )}
            <button type="button" className="btn btn-secondary" onClick={() => setAsking(false)}>{t("cancel")}</button>
          </div>
        </div>
      ) : (
        <button type="button" className="btn btn-quiet project-leave-btn" onClick={() => setAsking(true)}>
          <Icon name="logout" /> {t("leaveProject")}
        </button>
      )}
      {problem ? <p className="form-error" role="alert">{problem}</p> : null}
    </section>
  );
}
