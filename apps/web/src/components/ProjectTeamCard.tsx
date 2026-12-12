import { useState } from "react";

import { api, type LiveSnapshot } from "../api/client";
import { type StringKey, useT } from "../strings";
import { useCommand } from "../useCommand";
import { Icon } from "./Icon";
import { Empty, StatusPill } from "./States";

/** The project page's team (ADR-0025): admins and the project's supervisors put valets and supervisors on it or take
 *  them off. Someone on shift is taken off only after the shift ends (the server refuses otherwise). */
export function ProjectTeamCard({ eventId, snapshot, disabled, onChanged }: { eventId: number; snapshot: LiveSnapshot;
  disabled: boolean; onChanged: () => void }) {
  const { t } = useT();
  const [adding, setAdding] = useState("");
  const { run, busy, problem } = useCommand();
  const onShift = snapshot.team.filter((m) => m.role !== "ADMIN")
    .map((m) => ({ staff_id: m.staff_id, name: m.name, role: m.role, shift: true }));
  const off = snapshot.not_started.map((p) => ({ ...p, shift: false }));
  const members = [...onShift, ...off];
  const change = (staffId: number, member: boolean) =>
    run((key) => api.projectTeam(eventId, staffId, member, key), () => { setAdding(""); onChanged(); });
  return (
    <section className="card" aria-labelledby="project-team-h" data-testid="project-team-card">
      <h2 id="project-team-h"><Icon name="users" /> {t("projectTeam")}</h2>
      <p className="muted">{t("projectTeamLiveHint")}</p>
      {members.length === 0 ? <Empty text={t("teamEmpty")} /> : null}
      <ul className="rows">
        {members.map((m) => (
          <li key={m.staff_id} className="row" data-testid={`project-member-${m.staff_id}`}>
            <span className="row-title">{m.name}</span>
            <StatusPill tone="info" icon="user" label={t(`role_${m.role}` as StringKey)} />
            {m.shift ? <StatusPill tone="success" icon="clock" label={t("onShift")} /> : null}
            <span className="row-actions">
              {m.shift ? <span className="muted">{t("endShiftFirst")}</span> : (
                <button type="button" className="btn btn-quiet" data-mutation disabled={disabled || busy}
                  onClick={() => void change(m.staff_id, false)}>{t("takeOffTeam")}</button>
              )}
            </span>
          </li>
        ))}
      </ul>
      {snapshot.joinable.length ? (
        <form className="inline-form" onSubmit={(e) => { e.preventDefault(); if (adding) void change(Number(adding), true); }}>
          <label className="field grow">
            <span>{t("putOnTeam")}</span>
            <select value={adding} onChange={(e) => setAdding(e.target.value)}>
              <option value="">{t("chooseMember")}</option>
              {snapshot.joinable.map((p) => (
                <option key={p.staff_id} value={p.staff_id}>{p.name} · {t(`role_${p.role}` as StringKey)}</option>
              ))}
            </select>
          </label>
          <button type="submit" className="btn btn-secondary" data-mutation disabled={disabled || busy || !adding}>
            {t("putOnTeam")}
          </button>
        </form>
      ) : null}
      {problem ? <p className="form-error" role="alert">{problem}</p> : null}
    </section>
  );
}
