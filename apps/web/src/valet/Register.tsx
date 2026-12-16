import { type FormEvent, useEffect, useRef, useState } from "react";

import { ApiError, api, newKey, type Schemas, type ValetTask, type ValetWork } from "../api/client";
import { Icon } from "../components/Icon";
import { EMPTY_PHONE, PhoneField, readablePhone, type PhoneValue } from "../components/PhoneField";
import { PlateField, plateBody, type PlateValue } from "../components/PlateField";
import { carBody, carFromEntry, VehicleFields, type CarValue } from "../components/VehicleFields";
import { Id } from "../components/States";
import { navigate } from "../router";
import { useT, type StringKey } from "../strings";
import { clearDraft, readDraft, saveDraft, type Draft } from "./draft";
import { LocationPicker } from "./Location";
import { preparePhoto } from "./photo";
import { useAction } from "./useAction";

const STAGES: StringKey[] = ["stageCustomer", "stagePhotos", "stagePark"];
const SERVER_STAGE: Record<string, number> = { photos: 2, start_parking: 2, park: 3, custody_ack: 2 };

function Stages({ stage }: { stage: number }) {
  const { t } = useT();
  return (
    <ol className="stages" aria-label={`${stage} ${t("stepOf")} ${STAGES.length}`}>
      {STAGES.map((key, i) => (
        <li key={key} className={i + 1 < stage ? "is-done" : i + 1 === stage ? "is-current" : ""}
          aria-current={i + 1 === stage ? "step" : undefined}>
          <span className="stage-n"><Id>{i + 1}</Id></span> <span className="stage-label">{t(key)}</span>
        </li>
      ))}
    </ol>
  );
}

const PHONE_CODES = /^(phone_|guest_is_staff$)/; // shown at the customer number field
const CARD_CODES = /^card_/;
/** The paired card's number as typed: Arabic-Indic digits read as 0–9, anything else dropped (ADR-0022). */
const cardDigits = (raw: string) => raw.replace(/[\u0660-\u0669]/g, (d) => String(d.charCodeAt(0) - 0x0660))
  .replace(/[\u06F0-\u06F9]/g, (d) => String(d.charCodeAt(0) - 0x06F0)).replace(/\D/g, "").slice(0, 3);
const PLATE_CODES = /^plate_/;
const MAKE_CODES = /^(vehicle_make_|vehicle_colour_)/;
type Duplicate = { ticket: string; state: string; mine: boolean };

/** Stage 1: the customer's number and the car, then the ticket is sent at once. The number as it will be read sits
 *  beside the Send button, so the valet reads it back to the customer; nothing else asks for confirmation. */
export function CustomerStage({ refresh, register = api.valet.intake, onSent }: {
  refresh: () => Promise<void>;
  /** The supervisor's console registers into the waiting list instead (ADR-0031). */
  register?: (body: Schemas["ValetIntakeRequestRequest"], key: string) => Promise<{ ticket: string }>;
  onSent?: (ticket: string) => void;
}) {
  const { t, verror, state, lang } = useT();
  const [d, setD] = useState<Draft>(readDraft);
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<{ card?: string; phone?: string; plate?: string; make?: string; model?: string;
    other?: string }>({});
  const [duplicate, setDuplicate] = useState<Duplicate | null>(null);
  const phoneInput = useRef<HTMLDivElement>(null);
  // One key per exact request: a double tap repeats nothing; a corrected request is a new action.
  const sent = useRef<{ body: string; key: string } | null>(null);
  const set = (patch: Partial<Draft>) => setD((prev) => {
    const next = { ...prev, ...patch };
    saveDraft(next);
    return next;
  });
  const readable = readablePhone(d.phone);

  async function send(confirmDuplicate = false) {
    if (busy) return;
    const card = Number(d.card);
    if (!d.card || card < 1 || card > 999) return setErrors({ card: t("cardNumberMissing") });
    const body = { card_number: card, guest_phone: d.phone.raw, guest_region: d.phone.region, language: d.language,
      ...plateBody(d.plate), ...carBody(d.car, lang), confirm_duplicate: confirmDuplicate };
    const fingerprint = JSON.stringify(body);
    if (sent.current?.body !== fingerprint) sent.current = { body: fingerprint, key: newKey() };
    setBusy(true);
    setErrors({});
    try {
      const done = await register(body, sent.current.key);
      sent.current = null;
      clearDraft();
      setD(readDraft());
      setDuplicate(null);
      onSent?.(done.ticket);
      await refresh();
    } catch (err) {
      const code = err instanceof ApiError ? err.code : "generic";
      if (code === "possible_duplicate" && err instanceof ApiError) {
        setDuplicate({ ticket: String(err.detail.ticket ?? ""), state: String(err.detail.ticket_state ?? ""),
          mine: Boolean(err.detail.mine) });
      } else if (CARD_CODES.test(code) && err instanceof ApiError) {
        // which car holds the number or its hook (2026-12-17), so the supervisor knows what to release
        const held = err.detail.ticket ? ` (${String(err.detail.ticket)}${err.detail.project ? ` · ${String(err.detail.project)}` : ""})` : "";
        setErrors({ card: verror(code) + held });
      } else if (CARD_CODES.test(code)) setErrors({ card: verror(code) });
      else if (PHONE_CODES.test(code)) setErrors({ phone: verror(code) });
      else if (PLATE_CODES.test(code)) setErrors({ plate: verror(code) });
      else if (MAKE_CODES.test(code)) setErrors({ make: verror(code) });
      else if (code === "vehicle_model_invalid") setErrors({ model: verror(code) });
      else setErrors({ other: verror(code) });
      if (err instanceof ApiError && err.status >= 400 && err.status < 500) sent.current = null;
    } finally {
      setBusy(false);
    }
  }
  function submit(e: FormEvent) {
    e.preventDefault();
    void send(false);
  }

  return (
    <form className="task-form" onSubmit={submit} noValidate data-stage="customer">
      {/* The key tag (ADR-0022, ADR-0023): it goes on the key, the ticket takes its number, and the customer gets the same number on their WhatsApp card. */}
      <div className="field card-field">
        <label htmlFor="card-number">{t("cardNumber")}</label>
        <p className="field-hint" id="card-number-hint">{t("cardNumberHint")}</p>
        <input id="card-number" className="card-number-input" inputMode="numeric" dir="ltr" autoComplete="off" maxLength={3}
          value={d.card} onChange={(e) => set({ card: cardDigits(e.target.value) })} autoFocus
          aria-describedby={errors.card ? "card-number-hint card-number-error" : "card-number-hint"}
          aria-invalid={errors.card ? true : undefined} />
        {errors.card ? <p className="form-error" id="card-number-error" role="alert">{errors.card}</p> : null}
      </div>
      <div ref={phoneInput}>
        <PhoneField value={d.phone} onChange={(phone) => set({ phone })} error={errors.phone} />
      </div>
      <fieldset className="choices choices-inline">
        <legend>{t("messageLanguage")}</legend>
        {(["ar", "en"] as const).map((l) => (
          <label key={l} className={`choice ${d.language === l ? "is-on" : ""}`} lang={l}>
            <input type="radio" name="lang" checked={d.language === l} onChange={() => set({ language: l })} />
            <span>{l === "ar" ? t("langAr") : t("langEn")}</span>
          </label>
        ))}
      </fieldset>
      <PlateField value={d.plate} onChange={(plate) => set({ plate })} error={errors.plate} />
      <VehicleFields value={d.car} onChange={(car) => set({ car })}
        errors={{ make: errors.make, model: errors.model }} />

      {duplicate ? (
        <div className="notice notice-warning duplicate" role="alert" data-testid="possible-duplicate">
          <p><strong>{t("duplicateTitle")}</strong> <Id>{duplicate.ticket}</Id> · {state(duplicate.state)}</p>
          <p>{duplicate.mine ? t("duplicateMine") : t("duplicateAsk")}</p>
          {duplicate.mine ? (
            <button type="button" className="btn btn-primary" onClick={() => navigate("/work")}>{t("navMyWork")}</button>
          ) : (
            <button type="button" className="btn btn-secondary" disabled={busy} onClick={() => void send(true)}>
              {t("duplicateAnyway")}
            </button>
          )}
        </div>
      ) : null}
      {errors.other ? <p className="form-error" role="alert">{errors.other}</p> : null}

      <div className="send-row">
        <p className="send-to" aria-live="polite">
          <span className="muted">{readable ? t("ticketGoesTo") : t("ticketGoesToNone")}</span>
          {readable ? <bdi dir="ltr" className="phone-confirm">{readable}</bdi> : null}
          {readable ? (
            <button type="button" className="btn btn-quiet"
              onClick={() => phoneInput.current?.querySelector("input")?.focus()}>{t("editPhone")}</button>
          ) : null}
        </p>
        <button type="submit" className="btn btn-primary btn-big" disabled={busy}>
          <Icon name="send" /> {busy ? t("sending") : t("sendTicket")}
        </button>
      </div>
    </form>
  );
}

/** One correction request. A key per exact body: a double tap repeats nothing, an edited body is a new action. */
function useCorrection(refresh: () => Promise<void>) {
  const keys = useRef(new Map<string, string>());
  const [busy, setBusy] = useState<string | null>(null);
  async function submit<B>(name: string, body: B, fn: (body: B, key: string) => Promise<unknown>,
    refused: (code: string, err: ApiError | null) => void): Promise<boolean> {
    if (busy) return false;
    const id = `${name}:${JSON.stringify(body)}`;
    const key = keys.current.get(id) ?? newKey();
    keys.current.set(id, key);
    setBusy(name);
    try {
      await fn(body, key);
      keys.current.delete(id);
      await refresh();
      return true;
    } catch (err) {
      const apiErr = err instanceof ApiError ? err : null;
      if (apiErr && apiErr.status >= 400 && apiErr.status < 500) keys.current.delete(id);
      refused(apiErr ? apiErr.code : "generic", apiErr);
      return false;
    } finally {
      setBusy(null);
    }
  }
  return { submit, busy };
}

/** Corrections while registering (ADR-0014): the car until parking is recorded; the customer's number and message
 *  language only before Start parking, while the customer is still there. A corrected number sends a new ticket and
 *  the old link stops working. */
function Corrections({ task, refresh, onClose }: { task: ValetTask; refresh: () => Promise<void>;
  onClose: () => void }) {
  const { t, verror, state, lang } = useT();
  const ticket = task.ticket;
  const entry = ticket.entry!;
  const [plate, setPlate] = useState<PlateValue>({ kind: entry.plate_kind === "NONE" ? "OTHER" : entry.plate_kind,
    letters: entry.plate_letters,
    digits: entry.plate_digits, text: entry.plate_text, reason: entry.plate_missing_reason });
  const [car, setCar] = useState<CarValue>(() => carFromEntry(entry));
  const [phone, setPhone] = useState<PhoneValue>(EMPTY_PHONE);
  const [language, setLanguage] = useState<"ar" | "en">(entry.language);
  const [errors, setErrors] = useState<{ plate?: string; make?: string; model?: string; car?: string; phone?: string;
    number?: string }>({});
  const [duplicate, setDuplicate] = useState<Duplicate | null>(null);
  const { submit, busy } = useCorrection(refresh);
  const readable = readablePhone(phone);

  async function saveCar(confirmDuplicate = false) {
    setErrors({});
    const ok = await submit("car", { ...plateBody(plate), ...carBody(car, lang), confirm_duplicate: confirmDuplicate },
      (body, key) => api.valet.correctVehicle(ticket.id, body, key), (code, err) => {
        if (code === "possible_duplicate" && err) {
          setDuplicate({ ticket: String(err.detail.ticket ?? ""), state: String(err.detail.ticket_state ?? ""),
            mine: Boolean(err.detail.mine) });
        } else if (PLATE_CODES.test(code)) setErrors({ plate: verror(code) });
        else if (MAKE_CODES.test(code)) setErrors({ make: verror(code) });
        else if (code === "vehicle_model_invalid") setErrors({ model: verror(code) });
        else setErrors({ car: verror(code) });
      });
    if (ok) onClose();
  }
  async function sendNumber() {
    setErrors({});
    const ok = await submit("phone", { guest_phone: phone.raw, guest_region: phone.region, language },
      (body, key) => api.valet.correctPhone(ticket.id, body, key), (code) => {
        if (PHONE_CODES.test(code)) setErrors({ phone: verror(code) });
        else setErrors({ number: verror(code) });
      });
    if (ok) onClose();
  }

  return (
    <div className="corrections" data-testid="corrections">
      <form className="task-form" noValidate aria-labelledby="fix-car-h"
        onSubmit={(e) => { e.preventDefault(); void saveCar(false); }}>
        <h3 id="fix-car-h">{t("correctCarTitle")}</h3>
        <PlateField value={plate} onChange={setPlate} error={errors.plate} />
        <VehicleFields value={car} onChange={setCar} errors={{ make: errors.make, model: errors.model }} />
        {duplicate ? (
          <div className="notice notice-warning duplicate" role="alert">
            <p><strong>{t("duplicateTitle")}</strong> <Id>{duplicate.ticket}</Id> · {state(duplicate.state)}</p>
            <p>{duplicate.mine ? t("duplicateMine") : t("duplicateAsk")}</p>
            {duplicate.mine ? null : (
              <button type="button" className="btn btn-secondary" disabled={busy !== null}
                onClick={() => void saveCar(true)}>{t("duplicateAnyway")}</button>
            )}
          </div>
        ) : null}
        {errors.car ? <p className="form-error" role="alert">{errors.car}</p> : null}
        <button type="submit" className="btn btn-primary" disabled={busy !== null}>
          <Icon name="check" /> {t("saveCar")}
        </button>
      </form>

      {!ticket.parking_started ? (
        <form className="task-form" noValidate aria-labelledby="fix-phone-h"
          onSubmit={(e) => { e.preventDefault(); void sendNumber(); }}>
          <h3 id="fix-phone-h">{t("correctPhoneTitle")}</h3>
          <PhoneField id="fix-phone" value={phone} onChange={setPhone} error={errors.phone} />
          <fieldset className="choices choices-inline">
            <legend>{t("messageLanguage")}</legend>
            {(["ar", "en"] as const).map((l) => (
              <label key={l} className={`choice ${language === l ? "is-on" : ""}`} lang={l}>
                <input type="radio" name="fix-lang" checked={language === l} onChange={() => setLanguage(l)} />
                <span>{l === "ar" ? t("langAr") : t("langEn")}</span>
              </label>
            ))}
          </fieldset>
          <p className="muted small">{t("correctPhoneHint")}</p>
          {errors.number ? <p className="form-error" role="alert">{errors.number}</p> : null}
          <div className="send-row">
            {readable ? <p className="send-to"><span className="muted">{t("ticketGoesTo")}</span>
              <bdi dir="ltr" className="phone-confirm">{readable}</bdi></p> : null}
            <button type="submit" className="btn btn-primary" disabled={busy !== null || !readable}>
              <Icon name="send" /> {t("sendToNewNumber")}
            </button>
          </div>
        </form>
      ) : null}
      <button type="button" className="btn btn-quiet" onClick={onClose}>{t("closeCorrection")}</button>
    </div>
  );
}

/** Start over (ADR-0014): before Start parking the customer still has the car and keys, so the registering valet may
 *  cancel the ticket and begin again. The customer is told it was cancelled. */
function StartOver({ task, refresh }: { task: ValetTask; refresh: () => Promise<void> }) {
  const { t } = useT();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState<"mistake" | "customer_left" | "">("");
  const [keysBack, setKeysBack] = useState(false);
  const { run, busy, problem } = useAction(refresh);
  if (!open) {
    return <button type="button" className="btn btn-quiet btn-danger-quiet start-over-open" onClick={() => setOpen(true)}>
      <Icon name="refresh" size={18} /> {t("startOver")}</button>;
  }
  const entry = task.ticket.entry;
  return (
    <form className="task-form start-over" data-testid="start-over" noValidate onSubmit={(e) => {
      e.preventDefault();
      if (!reason || !keysBack) return;
      void run(`start-over:${reason}`, (key) => api.valet.startOver(task.ticket.id,
        { reason, guest_has_vehicle_and_keys: keysBack }, key), () => {
        if (entry) { // the car and its card come back to the first stage (the card is free again); the number is typed again
          saveDraft({ card: String(Number(task.ticket.number.replace(/\D/g, "")) || ""), phone: EMPTY_PHONE, language: entry.language, car: carFromEntry(entry),
            plate: { kind: entry.plate_kind === "NONE" ? "OTHER" : entry.plate_kind, letters: entry.plate_letters,
              digits: entry.plate_digits,
              text: entry.plate_text, reason: entry.plate_missing_reason } });
        }
      });
    }}>
      <h3>{t("startOver")}</h3>
      <p className="muted small">{t("startOverHint")}</p>
      <fieldset className="choices choices-inline">
        <legend>{t("startOverWhy")}</legend>
        {(["mistake", "customer_left"] as const).map((r) => (
          <label key={r} className={`choice ${reason === r ? "is-on" : ""}`}>
            <input type="radio" name="start-over-reason" checked={reason === r} onChange={() => setReason(r)} />
            <span>{t(`reason_${r}` as StringKey)}</span>
          </label>
        ))}
      </fieldset>
      <label className="check"><input type="checkbox" checked={keysBack}
        onChange={(e) => setKeysBack(e.target.checked)} /> {t("customerHasCarKeys")}</label>
      {problem ? <p className="form-error" role="alert">{problem}</p> : null}
      <button type="submit" className="btn btn-danger" disabled={busy !== null || !reason || !keysBack}>
        {t("confirmStartOver")}
      </button>
      <button type="button" className="btn btn-quiet" onClick={() => setOpen(false)}>{t("closeCorrection")}</button>
    </form>
  );
}

type Upload = { id: string; url: string; status: "uploading" | "done" | "failed"; file: File; key: string };

/** Stage 2: at least one photo (ADR-0025), more welcome, then Start parking (the car may move only after this). The
 *  customer's ticket message is shown as the provider reports it; there is no question about it. */
function PhotosStage({ task, refresh }: { task: ValetTask; refresh: () => Promise<void> }) {
  const { t, verror } = useT();
  const [uploads, setUploads] = useState<Upload[]>([]);
  const [problem, setProblem] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const { run, busy, problem: startProblem } = useAction(refresh);
  const stored = task.ticket.photos;
  const required = task.ticket.photos_required;
  const ready = task.step === "start_parking";

  async function upload(u: Upload) {
    setUploads((all) => all.map((x) => (x.id === u.id ? { ...x, status: "uploading" } : x)));
    try {
      await api.valet.photo(task.ticket.id, await preparePhoto(u.file), u.key);
      setUploads((all) => all.map((x) => (x.id === u.id ? { ...x, status: "done" } : x)));
      URL.revokeObjectURL(u.url); // the stored photo is shown from the server's count; free the preview (B08-05)
      setProblem("");
      await refresh();
    } catch (err) {
      setUploads((all) => all.map((x) => (x.id === u.id ? { ...x, status: "failed" } : x)));
      setProblem(err instanceof ApiError && err.status !== 0 ? verror(err.code) : t("photoFailed"));
    }
  }
  async function picked(files: FileList | null) {
    const list = Array.from(files ?? []);
    if (input.current) input.current.value = "";
    for (const file of list) {
      const u: Upload = { id: newKey(), url: URL.createObjectURL(file), status: "uploading", file, key: newKey() };
      setUploads((all) => [...all, u]);
      await upload(u); // one at a time: the counter always matches what the server holds
    }
  }
  return (
    <div className="task-form" data-stage="photos">
      <p className="task-say"><Icon name="camera" /> {t("photosTitle")} <span className="photo-count" aria-live="polite" dir="ltr">
        <Id>{stored}</Id>{stored < required ? <> / <Id>{required}</Id></> : null}</span></p>
      {!ready ? <p className="muted">{t("photosHint")}</p> : null}
      {uploads.length ? (
        <ul className="thumbs">
          {uploads.map((u) => (
            <li key={u.id} className={`thumb is-${u.status}`}>
              <img src={u.url} alt="" />
              {u.status === "uploading" ? <span className="thumb-state">{t("uploading")}</span> : null}
              {u.status === "failed" ? (
                <button type="button" className="thumb-state" onClick={() => void upload(u)}>
                  <Icon name="refresh" size={16} /> {t("retry")}
                </button>
              ) : null}
              {u.status === "done" ? <span className="thumb-ok"><Icon name="check" size={16} /></span> : null}
            </li>
          ))}
        </ul>
      ) : null}
      {problem ? <p className="form-error" role="alert">{problem}</p> : null}
      {/* More photos stay welcome after the first one, until parking starts. */}
      <label className={`btn ${ready ? "btn-secondary" : "btn-primary btn-big"} file-button`}>
        <Icon name="camera" /> {t("takePhoto")}
        <input ref={input} type="file" accept="image/*" capture="environment" multiple
          onChange={(e) => void picked(e.target.files)} />
      </label>
      {ready ? (
        <>
          <p className="muted">{t("photosThenPark")}</p>
          {startProblem ? <p className="form-error" role="alert">{startProblem}</p> : null}
          <button type="button" className="btn btn-primary btn-big" disabled={busy !== null}
            onClick={() => run("start-parking", (key) => api.valet.startParking(task.ticket.id, key))}>
            <Icon name="car" /> {t("startParking")}
          </button>
        </>
      ) : null}
    </div>
  );
}

function MessageLine({ task }: { task: ValetTask }) {
  const { t } = useT();
  const status = task.ticket.message;
  if (!status) return null;
  const tone = status === "failed" || status === "unknown" ? "warning" : status === "delivered" || status === "read"
    ? "success" : "neutral";
  return (
    <p className={`message-line is-${tone}`} data-testid="message-status" data-status={status}>
      <Icon name="message" size={16} /> {t("msgLabel")}: {t(`msg_${status}` as StringKey)}
    </p>
  );
}

/** Register car in three stages. Stage 1 lives on this screen; from stage 2 the server's record decides, so a reload,
 *  a second tab or a supervisor's intervention always resumes at the right place. */
export function Register({ work, refresh }: { work: ValetWork; refresh: () => Promise<void> }) {
  const { t } = useT();
  const [parked, setParked] = useState<string | null>(null);
  const [correcting, setCorrecting] = useState(false);
  const { run, busy, problem } = useAction(refresh);
  const task = work.intake;
  const registering = task?.ticket.number;
  // Once the server shows this valet's registration, the answers typed for it are done with, even when the reply to
  // Send ticket was lost: otherwise the next car would open with this customer's number (B08-03). Start over writes
  // the car back afterwards, without the number.
  useEffect(() => {
    if (registering) clearDraft();
  }, [registering]);

  if (parked) {
    return (
      <main className="valet-page">
        <section className="card task-card is-done" data-testid="parked-done">
          <p className="done-mark"><Icon name="check" size={32} /></p>
          <h2>{t("parkedDone")} <Id>{parked}</Id></h2>
          <button type="button" className="btn btn-primary btn-big" onClick={() => navigate("/work")}>{t("navMyWork")}</button>
          <button type="button" className="btn btn-secondary" onClick={() => setParked(null)}>{t("registerCar")}</button>
        </section>
      </main>
    );
  }
  if (!task && !work.shift) return <main className="valet-page"><p className="state-block">{t("noShiftBody")}</p></main>;

  const stage = task ? SERVER_STAGE[task.step] ?? 2 : 1;
  // Not theirs yet: a handover to acknowledge, or a waiting car offered to them (ADR-0031), answered on My work.
  const answerFirst = task?.step === "custody_ack" || task?.step === "offer";
  return (
    <main className="valet-page">
      <section className="card task-card flow" aria-labelledby="reg-h" data-testid="register" data-step={task?.step ?? "customer"}>
        <header className="task-head">
          <h2 id="reg-h">{t("registerCar")}</h2>
          {task ? <span className="ticket-no"><Id>{task.ticket.number}</Id></span> : null}
        </header>
        <Stages stage={stage} />
        {task ? (
          <div className="task-vehicle-row">
            <p className="task-vehicle">{task.ticket.vehicle}</p>
            {task.ticket.entry && !answerFirst && !correcting ? (
              <button type="button" className="btn btn-quiet" onClick={() => setCorrecting(true)}>
                <Icon name="edit" size={18} /> {t("correctDetails")}</button>
            ) : null}
          </div>
        ) : null}
        {task ? <MessageLine task={task} /> : null}
        {task?.ticket.early_request ? <p className="notice notice-warning"><Icon name="clock" /> {t("earlyRequest")}</p> : null}

        {!task ? <CustomerStage refresh={refresh} /> : null}
        {task && correcting ? (
          <Corrections key={task.ticket.id} task={task} refresh={refresh} onClose={() => setCorrecting(false)} />
        ) : null}
        {!correcting && (task?.step === "photos" || task?.step === "start_parking") ? (
          <PhotosStage task={task} refresh={refresh} />
        ) : null}
        {!correcting && task?.step === "park" ? (
          <>
            <p className="task-say"><Icon name="pin" /> {t("parkTitle")}</p>
            {problem ? <p className="form-error" role="alert">{problem}</p> : null}
            <LocationPicker work={work} submitLabel={t("confirmParked")} busy={busy !== null}
              onSubmit={(body) => run(`park:${JSON.stringify(body)}`, (key) => api.valet.park(task.ticket.id, body, key),
                () => setParked(task.ticket.number))} />
          </>
        ) : null}
        {answerFirst ? (
          <button type="button" className="btn btn-primary btn-big" onClick={() => navigate("/work")}>{t("navMyWork")}</button>
        ) : null}
        {task && !correcting && task.ticket.state === "RECEIVED" && !task.ticket.parking_started
          && !answerFirst ? <StartOver key={task.ticket.id} task={task} refresh={refresh} /> : null}
        {task && task.ticket.state === "RECEIVED" && task.ticket.parking_started ? (
          <p className="muted small">{t("wrongCar")}</p>
        ) : null}
      </section>
    </main>
  );
}
