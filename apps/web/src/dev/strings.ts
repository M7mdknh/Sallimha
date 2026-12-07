// Copy for the development simulator only, kept out of the main string tables so production builds omit it.
import { useLang, type Lang } from "../i18n";

const ar = {
  simulator: "المحاكي",
  setSimulator: "محاكي واتساب (للتطوير فقط)",
  simOutageOff: "مزوّد واتساب المحاكى يعمل.",
  simOutageOn: "محاكاة انقطاع واتساب: لا تُرسل أي رسالة ولا تصل أي رسالة حتى إيقاف المحاكاة.",
  simOutageStart: "محاكاة انقطاع واتساب",
  simOutageEnd: "إنهاء الانقطاع المحاكى",
  simNextFail: "اجعل الرسالة التالية تفشل",
  simNextFailHint: "محاكاة: الرسالة التالية إلى أي عميل تفشل نهائيًا.",
  simNextFailArmed: "محاكاة: الرسالة التالية ستفشل.",
  simPhones: "الهواتف",
  simPickPhone: "اختر هاتفًا لعرض المحادثة.",
  simMessage: "رسالة",
  simSend: "إرسال",
  simPhoto: "صورة",
  simEmpty: "لا توجد رسائل بعد.",
  simCarPhoto: "صورة المركبة",
  simAddGuest: "رقم ضيف (اختياري)",
  simOpen: "فتح المحادثة",
};

type DevKey = keyof typeof ar;

const en: Record<DevKey, string> = {
  simulator: "Simulator",
  setSimulator: "WhatsApp simulator (development only)",
  simOutageOff: "The simulated WhatsApp provider is up.",
  simOutageOn: "Simulated WhatsApp outage: nothing is sent or received until it is switched off.",
  simOutageStart: "Simulate WhatsApp outage",
  simOutageEnd: "End simulated outage",
  simNextFail: "Make the next message fail",
  simNextFailHint: "Simulated: the next message to any customer fails permanently.",
  simNextFailArmed: "Simulated: the next message will fail.",
  simPhones: "Phones",
  simPickPhone: "Choose a phone to see its conversation.",
  simMessage: "Message",
  simSend: "Send",
  simPhoto: "Photo",
  simEmpty: "No messages yet.",
  simCarPhoto: "Car photo",
  simAddGuest: "Guest number (optional)",
  simOpen: "Open conversation",
};

export const devText = (lang: Lang, key: DevKey) => (lang === "ar" ? ar : en)[key];

export function useDevT() {
  const lang = useLang();
  return (key: DevKey) => devText(lang, key);
}
