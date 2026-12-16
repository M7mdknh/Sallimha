import { useId, useState, type FormEvent } from "react";

import { api, ApiError } from "../api/client";
import type { Lang } from "../i18n";

/** The booking form on the customer page (ADR-0029): another way to book beside WhatsApp, with
 *  the WhatsApp form's own questions and choices. It sends nothing to WhatsApp; the team contacts the number. */

const TYPES = ["wedding", "conference", "party", "hospitality", "other"] as const;
const CARS = ["lt50", "50_150", "150_300", "300"] as const;
const TIMES = Array.from({ length: 48 }, (_, i) => `${String(Math.floor(i / 2)).padStart(2, "0")}:${i % 2 ? "30" : "00"}`);

const COPY = {
  ar: {
    or: "أو",
    open: "عبّئ طلب الحجز هنا",
    intro: "بدون واتساب: أرسل التفاصيل من هنا، ويتواصل معك فريقنا على رقمك بالسعر والتفاصيل.",
    name: "اسمك",
    phone: "رقم الجوال",
    phoneHint: "نتواصل معك عليه، بواتساب أو باتصال.",
    type: "نوع المناسبة",
    place: "مكان المناسبة",
    placeHint: "اسم القاعة أو الفندق، والحي.",
    date: "تاريخ المناسبة",
    start: "من الساعة",
    end: "إلى الساعة",
    endHint: "إن انتهت المناسبة بعد منتصف الليل فاختر الوقت من «صباح اليوم التالي».",
    endFirst: "اختر وقت البدء أولًا",
    sameDay: "نفس اليوم",
    nextMorning: "صباح اليوم التالي",
    cars: "عدد السيارات المتوقّع",
    notes: "ملاحظات",
    optional: "(اختياري)",
    choose: "اختر",
    submit: "إرسال طلب الحجز",
    sending: "جارٍ الإرسال…",
    close: "إخفاء النموذج",
    received: (ref: string) => `وصلنا طلبك رقم ${ref}`,
    receivedBody: "يتواصل معك فريقنا قريبًا على الرقم الذي كتبته. احتفظ برقم الطلب إن أردت مراجعتنا.",
    another: "إرسال طلب آخر",
    types: { wedding: "زواج", conference: "مؤتمر", party: "حفلة خاصة", hospitality: "فندق أو مطعم", other: "أخرى" },
    carsLabels: { lt50: "أقل من 50", "50_150": "50 – 150", "150_300": "150 – 300", "300": "أكثر من 300" },
    am: "ص", pm: "م",
    errRequired: "هذا مطلوب.",
    errPhone: "تحقّق من رقم الجوال، مثل 05xxxxxxxx.",
    errDate: "اختر تاريخًا من اليوم إلى سنة من الآن.",
    errSome: "راجع الحقول المعلّمة.",
    errLimit: "وصلتنا من هذا الرقم طلبات كافية اليوم، وسيتواصل معك فريقنا. للاستعجال راسلنا على واتساب.",
    errBusy: "طلبات كثيرة من هذا الجهاز. حاول بعد ربع ساعة، أو راسلنا على واتساب.",
    errOffline: "تعذّر الإرسال. تحقّق من الاتصال وحاول مرة أخرى.",
  },
  en: {
    or: "or",
    open: "Fill in the booking request here",
    intro: "No WhatsApp needed: send the details here, and our team will contact you on your number with a price and details.",
    name: "Your name",
    phone: "Mobile number",
    phoneHint: "We’ll contact you on it, by WhatsApp or a call.",
    type: "Type of event",
    place: "Place of the event",
    placeHint: "The hall or hotel, and the district.",
    date: "Date of the event",
    start: "From",
    end: "Until",
    endHint: "If the event ends after midnight, choose the time under “next morning”.",
    endFirst: "Choose the start first",
    sameDay: "Same day",
    nextMorning: "next morning",
    cars: "Expected number of cars",
    notes: "Notes",
    optional: "(optional)",
    choose: "Choose",
    submit: "Send booking request",
    sending: "Sending…",
    close: "Hide the form",
    received: (ref: string) => `We received your request ${ref}`,
    receivedBody: "Our team will contact you soon on the number you gave. Keep the request number if you need to ask us about it.",
    another: "Send another request",
    types: { wedding: "Wedding", conference: "Conference", party: "Private party", hospitality: "Hotel or restaurant", other: "Other" },
    carsLabels: { lt50: "Under 50", "50_150": "50 – 150", "150_300": "150 – 300", "300": "Over 300" },
    am: "am", pm: "pm",
    errRequired: "This is required.",
    errPhone: "Check the mobile number, e.g. 05xxxxxxxx or +966…",
    errDate: "Choose a date from today up to a year ahead.",
    errSome: "Check the marked fields.",
    errLimit: "We already have enough requests from this number today; our team will contact you. If it is urgent, message us on WhatsApp.",
    errBusy: "Too many requests from this device. Try again in a quarter of an hour, or message us on WhatsApp.",
    errOffline: "Couldn’t send. Check your connection and try again.",
  },
} as const;

type Field = "name" | "phone" | "event_type" | "place" | "date" | "start" | "end" | "cars";
const REQUIRED: Field[] = ["name", "phone", "event_type", "place", "date", "start", "end", "cars"];

/** Today in Madinah (the server's display time zone), as YYYY-MM-DD: the earliest date the server accepts. */
function todayInMadinah(): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Riyadh" }).format(new Date());
}

function inAYear(day: string): string {
  const d = new Date(`${day}T12:00:00Z`);
  d.setUTCFullYear(d.getUTCFullYear() + 1);
  return d.toISOString().slice(0, 10);
}

function showTime(value: string, am: string, pm: string): string {
  const [h, m] = value.split(":").map(Number);
  return `${h % 12 || 12}:${String(m).padStart(2, "0")} ${h < 12 ? am : pm}`;
}

function dayLabel(day: string, lang: Lang, plusDays = 0): string {
  const d = new Date(`${day}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + plusDays);
  return d.toLocaleDateString(lang === "ar" ? "ar-SA-u-nu-latn-ca-gregory" : "en-GB",
    { timeZone: "UTC", weekday: "long", day: "numeric", month: "long" });
}

/** End choices after the chosen start (2026-12-16): the rest of that day, then the next morning up to noon, each under
 *  its own date, since most events end after midnight. The server reads an end at or before the start as the next
 *  day, so the values stay "HH:MM". */
function endGroups(start: string): { same: string[]; next: string[] } {
  if (!start) return { same: [], next: [] };
  return { same: TIMES.filter((t) => t > start), next: TIMES.filter((t) => t <= start && t <= "12:00") };
}

const EMPTY = { name: "", phone: "", event_type: "", place: "", date: "", start: "", end: "", cars: "", notes: "", website: "" };

export default function LandingBooking({ lang, onOpenChange }: { lang: Lang; onOpenChange?: (open: boolean) => void }) {
  const c = COPY[lang];
  const id = useId();
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState(EMPTY);
  const [errors, setErrors] = useState<Partial<Record<Field, string>>>({});
  const [problem, setProblem] = useState("");
  const [sending, setSending] = useState(false);
  const [reference, setReference] = useState("");
  const today = todayInMadinah();
  const ends = endGroups(form.start);

  const set = (key: keyof typeof EMPTY) => (e: { target: { value: string } }) => {
    // a new start changes what each end means (same day or next morning): the end is chosen again
    setForm((f) => ({ ...f, [key]: e.target.value, ...(key === "start" && e.target.value !== f.start ? { end: "" } : {}) }));
    if (key in errors) setErrors((x) => ({ ...x, [key]: undefined }));
  };

  async function submit(e: FormEvent) {
    e.preventDefault();
    const missing: Partial<Record<Field, string>> = {};
    REQUIRED.forEach((k) => { if (!form[k].trim()) missing[k] = c.errRequired; });
    if (form.date && (form.date < today || form.date > inAYear(today))) missing.date = c.errDate;
    setErrors(missing);
    if (Object.keys(missing).length) {
      setProblem(c.errSome);
      document.getElementById(`${id}-${Object.keys(missing)[0]}`)?.focus();
      return;
    }
    setProblem("");
    setSending(true);
    try {
      const done = await api.publicBooking({ ...form, event_type: form.event_type as (typeof TYPES)[number],
        cars: form.cars as (typeof CARS)[number], language: lang });
      setReference(done.reference);
      setForm(EMPTY);
    } catch (err) {
      if (err instanceof ApiError && err.code === "invalid_input" && err.fields) {
        const found: Partial<Record<Field, string>> = {};
        Object.keys(err.fields).forEach((k) => {
          if ((REQUIRED as string[]).includes(k)) {
            found[k as Field] = k === "phone" ? c.errPhone : k === "date" ? c.errDate : c.errRequired;
          }
        });
        setErrors(found);
        setProblem(Object.keys(found).length ? c.errSome : c.errOffline); // nothing visible to mark: say it plainly
      } else if (err instanceof ApiError && err.code === "booking_limit") {
        setProblem(c.errLimit);
      } else if (err instanceof ApiError && err.status === 429) {
        setProblem(c.errBusy);
      } else {
        setProblem(c.errOffline);
      }
    } finally {
      setSending(false);
    }
  }

  const fid = (k: string) => `${id}-${k}`;
  const described = (k: Field, hint?: boolean) =>
    [hint ? `${fid(k)}-hint` : "", errors[k] ? `${fid(k)}-err` : ""].filter(Boolean).join(" ") || undefined;
  const err = (k: Field) => errors[k] ? <p className="lp-field-err" id={`${fid(k)}-err`}>{errors[k]}</p> : null;

  return (
    <div className="lp-webbook">
      <p className="lp-or" aria-hidden="true"><span>{c.or}</span></p>
      <button type="button" className="lp-action lp-action-plum" aria-expanded={open} aria-controls={fid("panel")}
        onClick={() => { setOpen(!open); onOpenChange?.(!open); }} data-testid="web-booking-open">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <rect x="3.5" y="5" width="17" height="15" rx="2.5" stroke="currentColor" strokeWidth="2" />
          <path d="M3.5 10h17M8 3v4M16 3v4" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
        </svg>
        {open ? c.close : c.open}
      </button>

      <div id={fid("panel")} hidden={!open}>
        {reference ? (
          <div className="lp-received" role="status" data-testid="web-booking-received">
            <h3>{c.received(reference)}</h3>
            <p>{c.receivedBody}</p>
            <button type="button" className="lp-link-button" onClick={() => setReference("")}>{c.another}</button>
          </div>
        ) : (
          <form className="lp-form" noValidate onSubmit={submit} aria-labelledby={fid("intro")}>
            <p className="lp-form-intro" id={fid("intro")}>{c.intro}</p>

            <div className="lp-field">
              <label htmlFor={fid("name")}>{c.name}</label>
              <input id={fid("name")} value={form.name} onChange={set("name")} maxLength={120} autoComplete="name"
                aria-invalid={!!errors.name} aria-describedby={described("name")} />
              {err("name")}
            </div>
            <div className="lp-field">
              <label htmlFor={fid("phone")}>{c.phone}</label>
              <input id={fid("phone")} value={form.phone} onChange={set("phone")} maxLength={32} type="tel" dir="ltr"
                inputMode="tel" autoComplete="tel" aria-invalid={!!errors.phone} aria-describedby={described("phone", true)} />
              <p className="lp-field-hint" id={`${fid("phone")}-hint`}>{c.phoneHint}</p>
              {err("phone")}
            </div>
            <div className="lp-field">
              <label htmlFor={fid("event_type")}>{c.type}</label>
              <select id={fid("event_type")} value={form.event_type} onChange={set("event_type")}
                aria-invalid={!!errors.event_type} aria-describedby={described("event_type")}>
                <option value="">{c.choose}</option>
                {TYPES.map((t) => <option key={t} value={t}>{c.types[t]}</option>)}
              </select>
              {err("event_type")}
            </div>
            <div className="lp-field">
              <label htmlFor={fid("cars")}>{c.cars}</label>
              <select id={fid("cars")} value={form.cars} onChange={set("cars")}
                aria-invalid={!!errors.cars} aria-describedby={described("cars")}>
                <option value="">{c.choose}</option>
                {CARS.map((k) => <option key={k} value={k}>{c.carsLabels[k]}</option>)}
              </select>
              {err("cars")}
            </div>
            <div className="lp-field lp-field-wide">
              <label htmlFor={fid("place")}>{c.place}</label>
              <input id={fid("place")} value={form.place} onChange={set("place")} maxLength={160}
                aria-invalid={!!errors.place} aria-describedby={described("place", true)} />
              <p className="lp-field-hint" id={`${fid("place")}-hint`}>{c.placeHint}</p>
              {err("place")}
            </div>
            <div className="lp-field">
              <label htmlFor={fid("date")}>{c.date}</label>
              <input id={fid("date")} type="date" value={form.date} onChange={set("date")} min={today} max={inAYear(today)}
                aria-invalid={!!errors.date} aria-describedby={described("date")} />
              {err("date")}
            </div>
            <div className="lp-field-pair">
              <div className="lp-field">
                <label htmlFor={fid("start")}>{c.start}</label>
                <select id={fid("start")} value={form.start} onChange={set("start")}
                  aria-invalid={!!errors.start} aria-describedby={described("start")}>
                  <option value="">{c.choose}</option>
                  {TIMES.map((t) => <option key={t} value={t}>{showTime(t, c.am, c.pm)}</option>)}
                </select>
                {err("start")}
              </div>
              <div className="lp-field">
                <label htmlFor={fid("end")}>{c.end}</label>
                <select id={fid("end")} value={form.end} onChange={set("end")} disabled={!form.start}
                  aria-invalid={!!errors.end} aria-describedby={described("end", true)}>
                  <option value="">{form.start ? c.choose : c.endFirst}</option>
                  <optgroup label={form.date ? `${c.sameDay} · ${dayLabel(form.date, lang)}` : c.sameDay}>
                    {ends.same.map((t) => <option key={t} value={t}>{showTime(t, c.am, c.pm)}</option>)}
                  </optgroup>
                  <optgroup label={form.date ? `${c.nextMorning} · ${dayLabel(form.date, lang, 1)}` : c.nextMorning}>
                    {ends.next.map((t) => (
                      <option key={t} value={t}>{showTime(t, c.am, c.pm)} ({c.nextMorning})</option>
                    ))}
                  </optgroup>
                </select>
                {err("end")}
              </div>
              <p className="lp-field-hint lp-field-wide" id={`${fid("end")}-hint`}>{c.endHint}</p>
            </div>
            <div className="lp-field lp-field-wide">
              <label htmlFor={fid("notes")}>{c.notes} <span className="lp-optional">{c.optional}</span></label>
              <textarea id={fid("notes")} value={form.notes} onChange={set("notes")} maxLength={500} rows={3} />
            </div>
            {/* Left empty by people; automated senders fill every field. */}
            <div className="lp-trap" aria-hidden="true">
              <label htmlFor={fid("website")}>Website</label>
              <input id={fid("website")} tabIndex={-1} autoComplete="off" value={form.website} onChange={set("website")} />
            </div>

            {problem ? <p className="lp-form-problem" role="alert">{problem}</p> : null}
            <button type="submit" className="lp-action lp-action-gold lp-form-submit" disabled={sending}>
              {sending ? c.sending : c.submit}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
