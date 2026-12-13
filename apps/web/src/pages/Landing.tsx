import "./landing.css";

import { useEffect, useRef, useState } from "react";

import { api, type Schemas } from "../api/client";
import { setLang, useLang } from "../i18n";
import { navigate } from "../router";
import LandingBooking from "./LandingBooking";

/** The establishment's registration (Commercial Registration certificate supplied by the owner, 11 Dec 2026). The
 *  link is the one its QR code carries: the official Saudi Business Center record. */
const CR_NUMBER = "7055500784";
const CR_VERIFY_URL = "https://qr.saudibusiness.gov.sa/viewcr?nCrNumber=DWb3tKy9hrRdSTmrjR6Jyg==";
const SAMPLE_TICKET = "027";

/** "+966551989418" → "+966 55 198 9418", as Saudi mobile numbers are read aloud; any other number as given. */
const spaced = (n: string) => (/^\+9665\d{8}$/.test(n) ? `${n.slice(0, 4)} ${n.slice(4, 6)} ${n.slice(6, 9)} ${n.slice(9)}` : n);

const COPY = {
  ar: {
    switchTo: "English",
    headline: "وصلت، والباقي علينا.",
    what: "خدمة صف السيارات لمناسباتك في المدينة\u00A0المنورة.",
    how: "نستلم سيارة ضيفك عند الباب، وتصله تذكرتها على واتساب، ويطلبها من هناك حين يستعد للمغادرة.",
    cta: "احجز عبر واتساب",
    ctaShort: "واتساب",
    ctaFailed: "تعذّر تحميل رابط واتساب. اضغط لإعادة المحاولة.",
    qr: "امسح الرمز لتفتح المحادثة من جوالك",
    ticketTitle: "ما يصل ضيفك على واتساب",
    ticketLabel: "تذكرة",
    sample: "مثال توضيحي: مقتطفات من رسائل خدمتنا، برقم تذكرة تجريبي.",
    stages: [
      { title: "يسلّم سيارته عند الباب",
        message: `استلمنا مركبتك ونقوم بركنها الآن. تذكرتك رقم ${SAMPLE_TICKET}. سنرسل لك بطاقة سيارتك عند اكتمال الركن.` },
      { title: "يطلبها حين يستعد للمغادرة",
        message: `تم ركن مركبتك، وهذه بطاقتها. تذكرتك ${SAMPLE_TICKET}. أظهر البطاقة للفاليه عند استلام سيارتك.`,
        button: "اطلب سيارتي" },
      { title: "يستلمها من الفاليه",
        message: `مركبتك جاهزة عند المدخل الرئيسي. أظهر رسالة التذكرة ${SAMPLE_TICKET} للموظف عند الاستلام.`,
        note: "يطابق الفاليه رقم التذكرة واللوحة مع بطاقة السيارة قبل التسليم." },
    ],
    bookTitle: "احجز سلّمهم لمناسبتك",
    bookBody: "أرسل لنا تاريخ المناسبة ووقتها ومكانها وعدد السيارات المتوقّع، عبر واتساب أو من النموذج هنا، ويتواصل معك فريقنا بالسعر والتفاصيل.",
    bookTypes: ["الزواجات", "المؤتمرات", "الحفلات الخاصة", "الفنادق والمطاعم"],
    bookCta: "أرسل تفاصيل مناسبتك",
    phoneTitle: "جوالك خارج الخدمة؟",
    phoneBody: "راسلنا من أي جوال آخر واختر من القائمة «اطلب سيارتي — جوالي خارج الخدمة». يتحقّق المشرف من هويتك ومن مفتاح السيارة قبل أن تُسلَّم إليك.",
    regTitle: "منشأة سعودية مسجّلة",
    regName: "الاسم التجاري",
    regNameValue: "مؤسسة فريق سلمهم لصف السيارات",
    regNumber: "رقم السجل التجاري",
    regCity: "المدينة",
    regCityValue: "المدينة المنورة",
    regVerify: "تحقّق من السجل لدى المركز السعودي للأعمال",
    closeTitle: "مناسبتك القادمة في المدينة؟",
    closeBody: "اكتب لنا على واتساب، ونرتّب صف السيارات معك.",
    team: "دخول الفريق",
    newTab: "(يفتح في نافذة جديدة)",
  },
  en: {
    switchTo: "العربية",
    headline: "Arrive. We’ll take it from here.",
    what: "Valet parking for your events in Madinah.",
    how: "We take your guest’s car at the door, their ticket arrives on WhatsApp, and they request the car from there when they are ready to leave.",
    cta: "Book on WhatsApp",
    ctaShort: "WhatsApp",
    ctaFailed: "Couldn’t load the WhatsApp link. Tap to try again.",
    qr: "Scan to open the chat on your phone",
    ticketTitle: "What your guest receives on WhatsApp",
    ticketLabel: "Ticket",
    sample: "Sample: excerpts from our messages, with a made-up ticket number.",
    stages: [
      { title: "Hands over the car at the door",
        message: `We have received your car and are parking it now. Your ticket is ${SAMPLE_TICKET}. We will send you your car card when it is parked.` },
      { title: "Requests it when ready to leave",
        message: `Your car is parked; here is its card. Ticket ${SAMPLE_TICKET}. Show the card to the valet when you collect your car.`,
        button: "Request my car" },
      { title: "Collects it from the valet",
        message: `Your car is ready at the main entrance. Show ticket ${SAMPLE_TICKET} to the attendant at pickup.`,
        note: "The valet checks the ticket number and the plate against the car card before handing over." },
    ],
    bookTitle: "Book Sallimhum for your event",
    bookBody: "Send us the date, time and place of your event and the number of cars you expect, on WhatsApp or with the form here, and our team will contact you with a price and details.",
    bookTypes: ["Weddings", "Conferences", "Private parties", "Hotels and restaurants"],
    bookCta: "Send your event details",
    phoneTitle: "Phone switched off?",
    phoneBody: "Message us from any other phone and choose “Request my car — My phone is off” from the menu. A supervisor checks your identity and the car key before the car is handed to you.",
    regTitle: "A registered Saudi establishment",
    regName: "Registered name",
    regNameValue: "مؤسسة فريق سلمهم لصف السيارات",
    regNameLatin: "fariq salammahum Establishment",
    regNumber: "Commercial Registration",
    regCity: "City",
    regCityValue: "Madinah",
    regVerify: "Verify the registration with the Saudi Business Center",
    closeTitle: "Your next event in Madinah?",
    closeBody: "Write to us on WhatsApp and we will arrange the valet parking with you.",
    team: "Team sign-in",
    newTab: "(opens in a new tab)",
  },
} as const;

/** WhatsApp's chat bubble with a handset, drawn here (one stroke family with the page's other marks). */
function WhatsAppGlyph({ size = 24 }: { size?: number }) {
  return (
    <svg className="lp-glyph" width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" />
      <path transform="translate(7.1 7.1) scale(0.42)" fill="currentColor"
        d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z" />
    </svg>
  );
}

function Check() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path d="M4.5 12.5 9.5 17.5 19.5 6.5" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

/** The public WhatsApp link and QR (GET /api/public/contact; the front desk's own number and ready message). */
function useContact() {
  const [contact, setContact] = useState<Schemas["FrontDeskEntry"] | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let live = true;
    setFailed(false);
    api.publicContact().then((c) => { if (live) setContact(c); }).catch(() => { if (live) setFailed(true); });
    return () => { live = false; };
  }, [attempt]);
  return { contact, failed, retry: () => setAttempt((n) => n + 1) };
}

/** The WhatsApp action: the link once known; while it loads, the same label, inert; if it could not load, a retry that
 *  says so (the page's one job never fails silently). */
function WhatsAppAction({ link, label, failed, failedLabel, onRetry, id }: { link: string; label: string;
  failed: boolean; failedLabel: string; onRetry: () => void; id?: string }) {
  if (!link && failed) {
    return <button type="button" className="lp-action lp-action-gold is-failed" id={id} onClick={onRetry}><WhatsAppGlyph /> {failedLabel}</button>;
  }
  if (!link) {
    return <span className="lp-action lp-action-gold is-waiting" aria-disabled="true" id={id}><WhatsAppGlyph /> {label}</span>;
  }
  return (
    <a className="lp-action lp-action-gold" href={link} target="_blank" rel="noopener noreferrer" id={id}>
      <WhatsAppGlyph /> {label}
    </a>
  );
}

/** The customer page at the site root (ADR-0021): what Sallimhum is, what guests receive, how organisers book, the
 *  registration, and WhatsApp everywhere. Every fact here is the owner's; the ticket number is a labelled sample. */
export default function Landing() {
  const lang = useLang();
  const c = COPY[lang];
  const { contact, failed, retry } = useContact();
  const link = contact?.link ?? "";
  const action = { link, failed, failedLabel: c.ctaFailed, onRetry: retry };
  const ticket = useRef<HTMLDivElement>(null);
  const heroAction = useRef<HTMLDivElement>(null);
  const closeAction = useRef<HTMLDivElement>(null);
  const [stamped, setStamped] = useState(false);
  const [floating, setFloating] = useState(false);
  const [formOpen, setFormOpen] = useState(false); // the floating button would cover the booking form's fields

  useEffect(() => { document.title = lang === "ar" ? "سلّمهم | صف السيارات في المدينة المنورة"
    : "Sallimhum | Valet parking in Madinah"; }, [lang]);

  // The one authored moment: the ticket's stages are stamped in turn when it comes into view.
  useEffect(() => {
    const el = ticket.current;
    if (!el || typeof IntersectionObserver === "undefined") { setStamped(true); return; }
    const seen = new IntersectionObserver(([entry]) => { if (entry.isIntersecting) { setStamped(true); seen.disconnect(); } },
      { threshold: 0.35 });
    seen.observe(el);
    return () => seen.disconnect();
  }, []);

  // The floating WhatsApp button shows only while neither of the page's own WhatsApp actions is on screen.
  useEffect(() => {
    const targets = [heroAction.current, closeAction.current].filter(Boolean) as Element[];
    if (!targets.length || typeof IntersectionObserver === "undefined") return;
    const visible = new Map<Element, boolean>();
    const watch = new IntersectionObserver((entries) => {
      entries.forEach((e) => visible.set(e.target, e.isIntersecting));
      setFloating(![...visible.values()].some(Boolean));
    });
    targets.forEach((t) => { visible.set(t, true); watch.observe(t); });
    return () => watch.disconnect();
  }, []);

  const number = spaced(contact?.number ?? "");
  return (
    <div className="lp">
      <header className="lp-top">
        <img className="lp-top-mark" src="/brand/assets/sallimhum-emblem.webp" alt="سلّمهم — Sallimhum" width={56} height={51} />
        <button type="button" className="lp-lang" lang={lang === "ar" ? "en" : "ar"}
          onClick={() => setLang(lang === "ar" ? "en" : "ar")}>{c.switchTo}</button>
      </header>

      <main>
        <section className="lp-hero" aria-labelledby="lp-headline">
          <div className="lp-hero-copy">
            <img className="lp-emblem" src="/brand/assets/sallimhum-emblem.webp" alt="" width={280} height={257} />
            <h1 id="lp-headline">{c.headline}</h1>
            <p className="lp-what">{c.what}</p>
            <p className="lp-how">{c.how}</p>
            <div className="lp-hero-action" ref={heroAction}>
              <WhatsAppAction {...action} label={c.cta} id="lp-book" />
              {number ? <p className="lp-number"><bdi dir="ltr">{number}</bdi></p> : null}
            </div>
            {contact?.qr_svg_data_uri ? (
              <figure className="lp-qr">
                <img src={contact.qr_svg_data_uri} alt="" width={132} height={132} />
                <figcaption>{c.qr}</figcaption>
              </figure>
            ) : null}
          </div>

          <div className={`lp-ticket ${stamped ? "is-stamped" : ""}`} ref={ticket} aria-labelledby="lp-ticket-h">
            <div className="lp-ticket-head">
              <h2 id="lp-ticket-h">{c.ticketTitle}</h2>
              <p className="lp-ticket-number"><span>{c.ticketLabel}</span> <bdi dir="ltr">{SAMPLE_TICKET}</bdi></p>
            </div>
            <div className="lp-tear" aria-hidden="true" />
            <ol className="lp-stages">
              {c.stages.map((s, i) => (
                <li key={s.title} style={{ ["--i" as string]: i }}>
                  <span className="lp-stamp"><Check /></span>
                  <div>
                    <h3>{s.title}</h3>
                    <blockquote className="lp-msg">
                      <p>{s.message}</p>
                      {"button" in s ? <span className="lp-msg-button">{s.button}</span> : null}
                    </blockquote>
                    {"note" in s ? <p className="lp-stage-note">{s.note}</p> : null}
                  </div>
                </li>
              ))}
            </ol>
            <p className="lp-sample">{c.sample}</p>
          </div>
        </section>

        <section className="lp-book" aria-labelledby="lp-book-h">
          <div className="lp-wrap">
            <h2 id="lp-book-h">{c.bookTitle}</h2>
            <p className="lp-lead">{c.bookBody}</p>
            <ul className="lp-types">
              {c.bookTypes.map((type) => <li key={type}>{type}</li>)}
            </ul>
            <WhatsAppAction {...action} label={c.bookCta} />
            <LandingBooking lang={lang} onOpenChange={setFormOpen} />
          </div>
        </section>

        <section className="lp-phone" aria-labelledby="lp-phone-h">
          <div className="lp-wrap">
            <h2 id="lp-phone-h">{c.phoneTitle}</h2>
            <p className="lp-lead">{c.phoneBody}</p>
          </div>
        </section>

        <section className="lp-reg" aria-labelledby="lp-reg-h">
          <div className="lp-wrap">
            <div className="lp-badge">
            <img className="lp-badge-mark" src="/brand/assets/sallimhum-emblem.webp" alt="" width={64} height={59} />
            <h2 id="lp-reg-h">{c.regTitle}</h2>
            <dl className="lp-reg-facts">
              <div><dt>{c.regName}</dt><dd><bdi lang="ar">{c.regNameValue}</bdi>
                {"regNameLatin" in c ? <span className="lp-reg-latin" lang="en">{c.regNameLatin}</span> : null}</dd></div>
              <div><dt>{c.regNumber}</dt><dd><bdi dir="ltr">{CR_NUMBER}</bdi></dd></div>
              <div><dt>{c.regCity}</dt><dd>{c.regCityValue}</dd></div>
            </dl>
            <a className="lp-verify" href={CR_VERIFY_URL} target="_blank" rel="noopener noreferrer">
              {c.regVerify}<span className="visually-hidden"> {c.newTab}</span><svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path d="M14 5h5v5M19 5l-8 8M17 14v5H5V7h5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </a>
            </div>
          </div>
        </section>
      </main>

      <footer className="lp-close" aria-labelledby="lp-close-h">
        <div className="lp-wrap">
          <h2 id="lp-close-h">{c.closeTitle}</h2>
          <p>{c.closeBody}</p>
          <div ref={closeAction}><WhatsAppAction {...action} label={c.cta} /></div>
          <p className="lp-foot">
            {number ? <bdi dir="ltr">{number}</bdi> : null}
            <span>{c.regCityValue}</span>
            <span>{c.regNumber} <bdi dir="ltr">{CR_NUMBER}</bdi></span>
            <a href="/login" onClick={(e) => { e.preventDefault(); navigate("/login"); }}>{c.team}</a>
          </p>
        </div>
      </footer>

      {link ? (
        <a className={`lp-float ${floating && !formOpen ? "is-shown" : ""}`} href={link} target="_blank"
          rel="noopener noreferrer" aria-hidden={!floating || formOpen} tabIndex={floating && !formOpen ? 0 : -1}>
          <WhatsAppGlyph size={26} /> <span>{c.ctaShort}</span>
        </a>
      ) : null}
    </div>
  );
}
