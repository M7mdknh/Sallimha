import { useState } from "react";

import type { Schemas } from "../api/client";
import { useT } from "../strings";
import { venueHM } from "../venueTime";
import { Icon } from "./Icon";
import { Empty, Id, StatusPill } from "./States";

/** Who did what in one project (ADR-0030), the same rows on the supervisor's live page and the admin dashboard:
 *  everyone who worked a shift here (those who left keep their counts), then every car's people and times. */

const TONE: Record<string, [string, string]> = {
  available: ["success", "check"], busy: ["info", "car"], unavailable: ["neutral", "clock"], left: ["neutral", "logout"],
};
const SHOWN = 20;

export function WorkTeam({ members, zone }: { members: Schemas["WorkMember"][]; zone?: string }) {
  const { t, state, lang } = useT();
  if (members.length === 0) return <Empty text={t("workNobody")} />;
  return (
    <div className="table-wrap">
      <table className="table team-table" data-testid="work-team">
        <thead><tr>
          <th scope="col">{t("dashColName")}</th><th scope="col">{t("dashColStatus")}</th>
          <th scope="col">{t("dashColTask")}</th><th scope="col" className="num">{t("workColRegistered")}</th>
          <th scope="col" className="num">{t("dashParkedBy")}</th><th scope="col" className="num">{t("dashDeliveredBy")}</th>
        </tr></thead>
        <tbody>
          {members.map((m) => {
            const [tone, icon] = TONE[m.status];
            return (
              <tr key={m.staff_id} className={m.status === "left" ? "is-left" : undefined}>
                <th scope="row">{m.name}</th>
                <td>
                  <StatusPill tone={tone} icon={icon} label={state(m.status)} />
                  {m.left_at ? <span className="muted"> <Id>{venueHM(m.left_at, lang, zone)}</Id></span> : null}
                </td>
                <td><Id>{m.task ?? "—"}</Id></td>
                <td className="num"><Id>{m.registered}</Id></td>
                <td className="num"><Id>{m.parked}</Id></td>
                <td className="num"><Id>{m.delivered}</Id></td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function Who({ label, name, at, zone }: { label: string; name: string | null; at: string | null; zone?: string }) {
  const { lang } = useT();
  if (!name) return null;
  return (
    <span className="who-chip">
      <span className="muted">{label}</span> <strong>{name}</strong>
      {at ? <> · <Id>{venueHM(at, lang, zone)}</Id></> : null}
    </span>
  );
}

export function WorkCars({ cars, zone }: { cars: Schemas["WorkCar"][]; zone?: string }) {
  const { t, state } = useT();
  const [all, setAll] = useState(false);
  if (cars.length === 0) return <Empty text={t("workNoCars")} />;
  const shown = all ? cars : cars.slice(0, SHOWN);
  return (
    <>
      <ul className="rows car-log" data-testid="work-cars">
        {shown.map((c) => (
          <li key={c.ticket_id} className="row" data-testid={`work-car-${c.ticket_id}`}>
            <span className="row-title"><Id>{c.ticket}</Id>{c.plate ? <> · <bdi>{c.plate}</bdi></> : null}
              {c.vehicle ? <span className="muted"> · <bdi>{c.vehicle}</bdi></span> : null}</span>
            <StatusPill tone={c.state === "DELIVERED" ? "success" : c.state === "PARKED" ? "neutral" : "info"}
              icon={c.state === "DELIVERED" ? "check" : "car"} label={state(c.state)} />
            <span className="who-line span-all">
              <Who label={t("workColRegisteredBy")} name={c.registered_by} at={c.registered_at} zone={zone} />
              <Who label={t("workColParkedBy")} name={c.parked_by} at={c.parked_at} zone={zone} />
              <Who label={t("workBringing")} name={c.bringing} at={null} zone={zone} />
              <Who label={t("workColDeliveredBy")} name={c.delivered_by} at={c.delivered_at} zone={zone} />
            </span>
          </li>
        ))}
      </ul>
      {cars.length > SHOWN ? (
        <button type="button" className="btn btn-secondary" aria-expanded={all} onClick={() => setAll(!all)}>
          <Icon name="chevron" /> {all ? t("showLess") : `${t("showAll")} (${cars.length})`}
        </button>
      ) : null}
    </>
  );
}
