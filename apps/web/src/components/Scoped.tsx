import { type FormEvent, type ReactNode, useEffect, useState } from "react";

import { api, type Schemas } from "../api/client";
import { Icon } from "./Icon";
import { Id, StatusPill } from "./States";
import { useT, type StringKey } from "../strings";
import { useCommand } from "../useCommand";

type Copy = { ar: string; en: string };

/** Timings for a place or a project (ADR-0019): an empty field follows the parent, whose value is shown beside it;
 *  a changed one says so and can be reset. Only changed keys are sent; null resets one. */
export function ScopedTimings({ own, parent, resetLabel, disabled, save }: { own: Record<string, number>;
  parent: Record<string, number>; resetLabel: StringKey; disabled: boolean;
  save: (changes: Record<string, number | null>, key: string) => Promise<unknown> }) {
  const { t } = useT();
  const fromServer = () => Object.fromEntries(Object.keys(parent).map((k) => [k, k in own ? String(own[k]) : ""]));
  const [draft, setDraft] = useState<Record<string, string>>(fromServer);
  const { run, busy, problem, done, setProblem } = useCommand();
  // After a save (or another admin's change) the fields show the server's values; the form stays mounted, so its
  // "Saved" status remains visible.
  const serverKey = JSON.stringify(fromServer());
  useEffect(() => setDraft(JSON.parse(serverKey) as Record<string, string>), [serverKey]);
  function submit(e: FormEvent) {
    e.preventDefault();
    const changes: Record<string, number | null> = {};
    for (const [k, raw] of Object.entries(draft)) {
      const v = raw.trim();
      if (v === "") { if (k in own) changes[k] = null; continue; }
      if (!/^\d+$/.test(v)) return setProblem(t("error_invalid_setting"));
      if (own[k] !== Number(v)) changes[k] = Number(v);
    }
    if (Object.keys(changes).length) void run((key) => save(changes, key));
  }
  return (
    <form className="form-grid" onSubmit={submit} noValidate>
      {Object.keys(parent).map((k) => (
        <div key={k} className="field-group">
          <label className="field">
            <span>{t(`timing_${k}` as StringKey)}</span>
            <input dir="ltr" inputMode="numeric" value={draft[k] ?? ""} placeholder={String(parent[k])}
              aria-describedby={`tm-${k}-x`} onChange={(e) => setDraft((d) => ({ ...d, [k]: e.target.value }))} />
          </label>
          <span id={`tm-${k}-x`} className="muted">
            {k in own ? (
              <>{t("changedHere")} ·{" "}
                <button type="button" className="btn-link" data-mutation disabled={disabled || busy}
                  onClick={() => run((key) => save({ [k]: null }, key))}>{t(resetLabel)}</button></>
            ) : <>{t("inheritedValue")}: <Id>{parent[k]}</Id></>}
          </span>
        </div>
      ))}
      {problem ? <p className="form-error span-all" role="alert">{problem}</p> : null}
      {done && !problem ? <p className="muted span-all" role="status">{t("saved")}</p> : null}
      <div className="span-all">
        <button type="submit" className="btn btn-primary" data-mutation disabled={disabled || busy}>{t("save")}</button>
      </div>
    </form>
  );
}

/** Message wording for a place or a project: what it follows unless changed here (placeholders checked server-side). */
export function ScopedTemplates({ own, inherited, catalogue, resetLabel, disabled, save }: {
  own: Record<string, Copy>; inherited: Record<string, Copy>; catalogue: Record<string, Copy>;
  resetLabel: StringKey; disabled: boolean;
  save: (overrides: Record<string, Copy | null>, key: string) => Promise<unknown> }) {
  const { t } = useT();
  const keys = Object.keys(catalogue).sort();
  const copyOf = (k: string) => own[k] ?? inherited[k] ?? catalogue[k];
  const [selected, setSelected] = useState(keys[0] ?? "");
  const [draft, setDraft] = useState<Copy>(() => ({ ...copyOf(keys[0] ?? "") }));
  const { run, busy, problem, done } = useCommand();
  // The selected message's current text from the server (own, inherited or catalogue): when it changes after a save
  // or a change at another level, the draft follows it, and the selection is kept.
  const current = JSON.stringify(copyOf(selected));
  useEffect(() => setDraft(JSON.parse(current) as Copy), [current]);
  const changed = selected in own;
  return (
    <form className="form-grid wording" noValidate onSubmit={(e) => {
      e.preventDefault();
      void run((key) => save({ [selected]: draft }, key));
    }}>
      <p className="muted span-all">{t("templatesHint")}</p>
      <label className="field span-all"><span>{t("chooseTemplate")}</span>
        <select value={selected} dir="ltr" onChange={(e) => { setSelected(e.target.value); setDraft({ ...copyOf(e.target.value) }); }}>
          {keys.map((k) => <option key={k} value={k}>{k}{k in own ? " •" : ""}</option>)}
        </select></label>
      {changed ? <span className="span-all"><StatusPill tone="info" icon="check" label={t("changedHere")} /></span> : null}
      <label className="field"><span>{t("arabic")}</span>
        <textarea dir="rtl" lang="ar" rows={4} maxLength={1000} value={draft.ar}
          onChange={(e) => setDraft((d) => ({ ...d, ar: e.target.value }))} /></label>
      <label className="field"><span>{t("english")}</span>
        <textarea dir="ltr" lang="en" rows={4} maxLength={1000} value={draft.en}
          onChange={(e) => setDraft((d) => ({ ...d, en: e.target.value }))} /></label>
      {problem ? <p className="form-error span-all" role="alert">{problem}</p> : null}
      {done && !problem ? <p className="muted span-all" role="status">{t("saved")}</p> : null}
      <div className="span-all row-actions start">
        <button type="submit" className="btn btn-primary" data-mutation disabled={disabled || busy}>{t("save")}</button>
        {changed ? (
          <button type="button" className="btn btn-quiet" data-mutation disabled={disabled || busy}
            onClick={() => run((key) => save({ [selected]: null }, key))}>
            {t(resetLabel)}
          </button>
        ) : null}
      </div>
    </form>
  );
}

type ZoneLike = Pick<Schemas["PlaceZone"], "id" | "code" | "label_ar" | "label_en" | "active">;

/** One zone: its fixed code, its names (renamed in place) and on/off. Never deleted (ADR-0019). */
export function ZoneRow({ zone, disabled, onChanged, children }: { zone: ZoneLike; disabled: boolean;
  onChanged: () => void; children?: ReactNode }) {
  const { t } = useT();
  const [names, setNames] = useState({ label_ar: zone.label_ar, label_en: zone.label_en });
  const { run, busy, problem } = useCommand();
  useEffect(() => setNames({ label_ar: zone.label_ar, label_en: zone.label_en }), [zone.label_ar, zone.label_en]);
  const renamed = names.label_ar !== zone.label_ar || names.label_en !== zone.label_en;
  return (
    <li className={`row zone-row ${zone.active ? "" : "is-disabled"}`} data-testid={`zone-${zone.code}`}>
      <span className="row-title"><Id>{zone.code}</Id></span>
      {!zone.active ? <StatusPill tone="neutral" icon="x" label={t("zoneOff")} /> : null}
      {children}
      <form className="inline-form zone-form" noValidate onSubmit={(e) => {
        e.preventDefault();
        void run((key) => api.updateZone(zone.id, names, key), onChanged);
      }}>
        <label className="field"><span>{t("zoneLabelAr")}</span>
          <input dir="rtl" lang="ar" value={names.label_ar} maxLength={80} autoComplete="off"
            aria-label={`${t("zoneLabelAr")} ${zone.code}`}
            onChange={(e) => setNames((n) => ({ ...n, label_ar: e.target.value }))} /></label>
        <label className="field"><span>{t("zoneLabelEn")}</span>
          <input dir="ltr" lang="en" value={names.label_en} maxLength={80} autoComplete="off"
            aria-label={`${t("zoneLabelEn")} ${zone.code}`}
            onChange={(e) => setNames((n) => ({ ...n, label_en: e.target.value }))} /></label>
        {renamed ? (
          <button type="submit" className="btn btn-secondary" data-mutation
            disabled={disabled || busy || !names.label_ar.trim() || !names.label_en.trim()}>{t("saveName")}</button>
        ) : null}
        <button type="button" className="btn btn-quiet" data-mutation disabled={disabled || busy}
          aria-label={`${zone.active ? t("turnOff") : t("turnOn")} ${zone.code}`}
          onClick={() => run((key) => api.updateZone(zone.id, { active: !zone.active }, key), onChanged)}>
          {zone.active ? t("turnOff") : t("turnOn")}
        </button>
      </form>
      {problem ? <p className="form-error span-all" role="alert">{problem}</p> : null}
    </li>
  );
}

/** Add a zone: a short Latin code and its two names. */
export function AddZone({ label, disabled, add }: { label: StringKey; disabled: boolean;
  add: (body: Schemas["ZoneRequestRequest"], key: string) => Promise<unknown> }) {
  const { t } = useT();
  const empty = { code: "", label_ar: "", label_en: "" };
  const [value, setValue] = useState(empty);
  const { run, busy, problem, done } = useCommand();
  const set = (patch: Partial<typeof empty>) => setValue((v) => ({ ...v, ...patch }));
  return (
    <form className="inline-form zone-form" noValidate onSubmit={(e) => {
      e.preventDefault();
      void run((key) => add(value, key), () => setValue(empty));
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
        <Icon name="pin" /> {t(label)}
      </button>
      {problem ? <p className="form-error span-all" role="alert">{problem}</p> : null}
      {done && !problem ? <p className="muted span-all" role="status">{t("zoneAdded")}</p> : null}
    </form>
  );
}
