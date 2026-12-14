import { type FormEvent, useState } from "react";

import { api, type Me, type Role, type Schemas } from "../api/client";
import { Icon } from "../components/Icon";
import { Empty, Id, StatusPill } from "../components/States";
import { useT, type StringKey } from "../strings";
import { useCommand } from "../useCommand";

const ROLES: Role[] = ["VALET", "SUPERVISOR", "ADMIN"];
type Person = Schemas["StaffRow"];

/** Add a person: name, mobile, role and the password the admin gives them in person (ADR-0018). */
function AddPerson({ eventId, disabled, onDone }: { eventId?: number; disabled: boolean; onDone: (id: number) => void }) {
  const { t } = useT();
  const empty = { full_name: "", phone: "", password: "", role: "VALET" as Role, team: true };
  const [form, setForm] = useState(empty);
  const { run, busy, problem, done } = useCommand();
  async function submit(e: FormEvent) {
    e.preventDefault();
    const body = { full_name: form.full_name.trim(), phone: form.phone.trim(), role: form.role,
      password: form.password, ...(eventId && form.team ? { event_id: eventId } : {}) };
    await run((key) => api.createStaff(body, key), (r) => { setForm(empty); onDone(r.id); });
  }
  return (
    <details className="card disclosure" data-testid="add-person" id="add-person"
      open={window.location.hash === "#add-person" ? true : undefined}>
      <summary><Icon name="user" /> {t("addPerson")}</summary>
      <form className="form-grid" onSubmit={submit} noValidate>
        <label className="field"><span>{t("fullName")}</span>
          <input value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} autoComplete="off" /></label>
        <label className="field"><span>{t("mobile")}</span>
          <input dir="ltr" type="tel" inputMode="tel" value={form.phone} autoComplete="off"
            onChange={(e) => setForm({ ...form, phone: e.target.value })} /></label>
        <label className="field"><span id="new-person-pw-label">{t("password")}</span>
          <input dir="ltr" type="text" value={form.password} autoComplete="new-password" spellCheck={false}
            autoCapitalize="none" aria-labelledby="new-person-pw-label" aria-describedby="new-person-pw-hint"
            onChange={(e) => setForm({ ...form, password: e.target.value })} />
          <small id="new-person-pw-hint" className="muted">{t("newPasswordHint")}</small></label>
        <fieldset className="choices choices-inline span-all">
          <legend>{t("role")}</legend>
          {ROLES.map((r) => (
            <label key={r} className={`choice ${form.role === r ? "is-on" : ""}`}>
              <input type="radio" name="new-role" checked={form.role === r} onChange={() => setForm({ ...form, role: r })} />
              <span>{t(`role_${r}` as StringKey)}</span>
            </label>
          ))}
        </fieldset>
        {eventId ? (
          <label className="check span-all">
            <input type="checkbox" checked={form.team} onChange={(e) => setForm({ ...form, team: e.target.checked })} />
            <span>{t("addToThisTeam")}</span>
          </label>
        ) : null}
        {problem ? <p className="form-error span-all" role="alert">{problem}</p> : null}
        {done && !problem ? <p className="notice notice-success span-all" role="status">{t("personAdded")}</p> : null}
        <div className="span-all">
          <button type="submit" className="btn btn-primary" data-mutation disabled={disabled || busy}>{t("add")}</button>
        </div>
      </form>
    </details>
  );
}

/** An admin sets a new password for anyone, themselves included (ADR-0018). The password stays in this form only;
 *  saving ends that person's other sessions. */
function SetPassword({ person, self, disabled }: { person: Person; self: boolean; disabled: boolean }) {
  const { t, error } = useT();
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState("");
  const [problem, setProblem] = useState("");
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);
  const id = `pw-${person.id}`;
  return (
    <>
      <button type="button" className="btn btn-secondary" aria-expanded={open}
        onClick={() => { setOpen(!open); setSaved(false); setProblem(""); }}>
        <Icon name="key" /> {t("setPassword")}
      </button>
      {open ? (
        <form className="action-form span-all" noValidate onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          setProblem("");
          try {
            await api.setPassword(person.id, password);
            setPassword(""); setOpen(false); setSaved(true);
          } catch (err) {
            setProblem(error((err as { code?: string }).code ?? "generic"));
          } finally {
            setBusy(false);
          }
        }}>
          <label className="field"><span id={`${id}-label`}>{t("newPassword")}</span>
            <input id={id} dir="ltr" type="text" value={password} autoComplete="new-password" spellCheck={false}
              autoCapitalize="none" aria-labelledby={`${id}-label`} aria-describedby={`${id}-hint`} onChange={(e) => setPassword(e.target.value)} />
            <small id={`${id}-hint`} className="muted">{t("newPasswordHint")}</small></label>
          {problem ? <p className="form-error" role="alert">{problem}</p> : null}
          <button type="submit" className="btn btn-primary" data-mutation disabled={disabled || busy}>
            {t("savePassword")}
          </button>
        </form>
      ) : null}
      {saved ? (
        <p className="notice notice-success span-all" role="status">{self ? t("passwordSavedSelf") : t("passwordSaved")}</p>
      ) : null}
    </>
  );
}

/** Choosing a role only stages it; the grant (which also signs the person out) needs a confirm. */
function RoleChange({ person, disabled, onDone }: { person: Person; disabled: boolean; onDone: () => void }) {
  const { t } = useT();
  const [role, setRole] = useState<Role>(person.role);
  const [password, setPassword] = useState("");
  const { run, busy, problem } = useCommand();
  const staged = role !== person.role;
  // A valet who becomes a supervisor or admin needs a new 12+ character password with the change (ADR-0018).
  const promoting = staged && person.role === "VALET" && role !== "VALET";
  return (
    <>
      <label className="field inline-field">
        <span className="visually-hidden">{t("changeRole")}</span>
        <select value={role} disabled={disabled || busy} aria-label={`${t("changeRole")}: ${person.full_name}`}
          onChange={(e) => setRole(e.target.value as Role)}>
          {ROLES.map((r) => <option key={r} value={r}>{t(`role_${r}` as StringKey)}</option>)}
        </select>
      </label>
      {staged ? (
        <span className="confirm-inline">
          {promoting ? (
            <label className="field">
              <span id={`promote-${person.id}-label`}>{t("newPassword")}</span>
              <input dir="ltr" type="text" value={password} autoComplete="new-password" spellCheck={false}
                autoCapitalize="none" aria-labelledby={`promote-${person.id}-label`} aria-describedby={`promote-${person.id}`}
                onChange={(e) => setPassword(e.target.value)} />
              <small id={`promote-${person.id}`} className="muted">{t("promotePasswordHint")}</small>
            </label>
          ) : null}
          <button type="button" className="btn btn-primary" data-mutation disabled={disabled || busy || (promoting && !password)}
            onClick={() => run((key) => api.staffAction(person.id, "role", promoting ? { role, password } : { role }, key), onDone)}>
            {t("changeRole")}
          </button>
          <button type="button" className="btn btn-quiet" onClick={() => setRole(person.role)}>{t("cancel")}</button>
        </span>
      ) : null}
      {problem ? <p className="form-error span-all" role="alert">{problem}</p> : null}
    </>
  );
}

function Deactivate({ person, disabled, onDone }: { person: Person; disabled: boolean; onDone: () => void }) {
  const { t } = useT();
  const [reason, setReason] = useState("");
  const [open, setOpen] = useState(false);
  const { run, busy, problem, setProblem } = useCommand();
  return (
    <>
      <button type="button" className="btn btn-quiet btn-danger-quiet" aria-expanded={open} onClick={() => setOpen(!open)}>
        {t("deactivate")}
      </button>
      {open ? (
        <form className="action-form span-all" noValidate onSubmit={(e) => {
          e.preventDefault();
          if (!reason.trim()) return setProblem(t("reasonRequired"));
          void run((key) => api.staffAction(person.id, "deactivate", { reason: reason.trim() }, key), () => {
            setOpen(false); setReason(""); onDone();
          });
        }}>
          <label className="field"><span>{t("reason")}</span>
            <textarea rows={2} maxLength={200} value={reason} onChange={(e) => setReason(e.target.value)} /></label>
          {problem ? <p className="form-error" role="alert">{problem}</p> : null}
          <button type="submit" className="btn btn-danger" data-mutation disabled={disabled || busy}>{t("deactivate")}</button>
        </form>
      ) : null}
    </>
  );
}

function SimpleCommand({ label, disabled, send, onDone, primary }: { label: string; disabled: boolean;
  send: (key: string) => Promise<unknown>; onDone: () => void; primary?: boolean }) {
  const { run, busy, problem } = useCommand();
  return (
    <>
      <button type="button" className={`btn ${primary ? "btn-secondary" : "btn-quiet"}`} data-mutation
        disabled={disabled || busy} onClick={() => run(send, onDone)}>{label}</button>
      {problem ? <p className="form-error span-all" role="alert">{problem}</p> : null}
    </>
  );
}

/** Admins: everyone in the organisation, their sign-in status, this operation's team, and what they may do. */
export function People({ me, rows, eventId, disabled, onChanged }: { me: Me; rows: Person[]; eventId?: number;
  disabled: boolean; onChanged: () => void }) {
  const { t } = useT();
  return (
    <>
      <AddPerson eventId={eventId} disabled={disabled} onDone={() => onChanged()} />
      <section className="card" aria-labelledby="people-h">
        <h2 id="people-h"><Icon name="users" /> {t("people")}</h2>
        {rows.length === 0 ? <Empty text={t("staffEmpty")} /> : null}
        <ul className="rows">
          {rows.map((p) => {
            const onTeam = eventId ? p.event_ids.includes(eventId) : false;
            const self = p.id === me.id;
            return (
              <li key={p.id} className={`row staff-row ${p.enabled ? "" : "is-disabled"}`} data-testid={`staff-${p.id}`}>
                <span className="row-title">{p.full_name}</span>
                <StatusPill tone={p.enabled ? "info" : "neutral"} icon={p.enabled ? "user" : "x"}
                  label={p.enabled ? t(`role_${p.role}` as StringKey) : t("disabled")} />
                <span className="row-meta"><Id>{p.phone_masked}</Id></span>
                {p.enabled ? (
                  <StatusPill tone={p.can_sign_in ? "success" : "neutral"} icon={p.can_sign_in ? "check" : "key"}
                    label={p.can_sign_in ? t("canSignIn") : t("notSetUp")} />
                ) : null}
                {eventId && onTeam ? <StatusPill tone="info" icon="users" label={t("onTeam")} /> : null}
                {self && p.enabled ? (
                  <div className="row-actions"><SetPassword person={p} self disabled={disabled} /></div>
                ) : null}
                {!self ? (
                  <div className="row-actions">
                    {p.enabled ? (
                      <>
                        <SetPassword person={p} self={false} disabled={disabled} />
                        {eventId ? (
                          <SimpleCommand label={onTeam ? t("takeOffTeam") : t("putOnTeam")} disabled={disabled}
                            send={(key) => api.setTeam(p.id, eventId, !onTeam, key)} onDone={onChanged} />
                        ) : null}
                        <RoleChange key={p.role} person={p} disabled={disabled} onDone={onChanged} />
                        <Deactivate person={p} disabled={disabled} onDone={onChanged} />
                      </>
                    ) : (
                      <SimpleCommand label={t("reactivate")} disabled={disabled} primary onDone={onChanged}
                        send={(key) => api.staffAction(p.id, "reactivate", {}, key)} />
                    )}
                  </div>
                ) : null}
              </li>
            );
          })}
        </ul>
      </section>
    </>
  );
}
