import { useEffect, useRef, useState } from "react";

import type { Lang } from "../i18n";

/** The service in 56 seconds, in the visitor's language, in the hero's phone-shaped place (ADR-0021 amendment
 *  2026-12-14). It starts muted, as browsers require, and loops; Pause and Sound are always offered, and it does not
 *  start by itself for visitors who ask for reduced motion. Made from marketing/video (the product's own messages and
 *  card, a sample ticket). */

const COPY = {
  ar: {
    title: "شاهد الخدمة من الحجز إلى التسليم",
    sample: "مثال توضيحي برقم تذكرة تجريبي.",
    play: "تشغيل الفيديو", pause: "إيقاف الفيديو", soundOn: "تشغيل الصوت", soundOff: "كتم الصوت",
  },
  en: {
    title: "See the service from booking to handover",
    sample: "Sample with a made-up ticket number.",
    play: "Play the video", pause: "Pause the video", soundOn: "Turn sound on", soundOff: "Mute",
  },
} as const;

function reducedMotion(): boolean {
  return typeof window !== "undefined" && !!window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
}

export default function LandingVideo({ lang }: { lang: Lang }) {
  const c = COPY[lang];
  const video = useRef<HTMLVideoElement>(null);
  const [playing, setPlaying] = useState(false);
  const [muted, setMuted] = useState(true);

  // A new language loads the other file; it plays (muted) unless the visitor prefers reduced motion.
  useEffect(() => {
    const el = video.current;
    if (!el) return;
    el.muted = muted;
    if (!reducedMotion()) el.play().catch(() => setPlaying(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lang]);

  const toggle = () => {
    const el = video.current;
    if (!el) return;
    if (el.paused) void el.play().catch(() => undefined);
    else el.pause();
  };
  const sound = () => {
    const el = video.current;
    if (!el) return;
    el.muted = !el.muted;
    setMuted(el.muted);
    if (!el.muted && el.paused) void el.play().catch(() => undefined);
  };

  return (
    <figure className="lp-video" aria-labelledby="lp-video-h">
      <div className="lp-device">
        <video key={lang} ref={video} src={`/video/sallimhum-${lang}.mp4`} poster={`/video/sallimhum-${lang}.jpg`}
          muted={muted} playsInline loop preload="metadata" aria-labelledby="lp-video-h" data-testid="lp-video"
          onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} />
        <div className="lp-video-controls">
          <button type="button" className="lp-video-btn" onClick={toggle} aria-label={playing ? c.pause : c.play}>
            {playing ? (
              <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="5" width="4" height="14" rx="1" fill="currentColor" /><rect x="14" y="5" width="4" height="14" rx="1" fill="currentColor" /></svg>
            ) : (
              <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14l11-7z" fill="currentColor" /></svg>
            )}
          </button>
          <button type="button" className="lp-video-btn" onClick={sound} aria-label={muted ? c.soundOn : c.soundOff}
            aria-pressed={!muted}>
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path d="M4 9h4l5-4v14l-5-4H4z" fill="currentColor" />
              {muted ? <path d="m16 9 5 6m0-6-5 6" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
                : <path d="M16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />}
            </svg>
          </button>
        </div>
      </div>
      <figcaption>
        <span id="lp-video-h" className="lp-video-title">{c.title}</span>
        <span className="lp-video-sample">{c.sample}</span>
      </figcaption>
    </figure>
  );
}
