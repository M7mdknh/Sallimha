import "./print-cards.css";

import { useState } from "react";

import type { Me } from "../api/client";
import { Icon } from "../components/Icon";
import { useT } from "../strings";
import { SettingsTabs } from "./SettingsTabs";

/** Key tags (ADR-0022, ADR-0023): logo / number, clipped to the key. The customer gets the same number on their digital
 *  card on WhatsApp, so there is no printed customer card. Printed double-sided on A4: each sheet is a front page then a
 *  back page, the back's columns mirrored so a long-edge flip puts every number behind its own logo. */
const LAYOUT = { cols: 6, rows: 5 } as const; // 30 × 50 mm key tags: 30 per sheet
const MAX_PER_PRINT = 500; // one print job: up to 500 numbers (17 sheets)

const pad = (n: number) => String(n).padStart(3, "0");

function chunks(numbers: number[], size: number): number[][] {
  const out: number[][] = [];
  for (let i = 0; i < numbers.length; i += size) out.push(numbers.slice(i, i + size));
  return out;
}

/** Rows of a sheet; the back page reverses each row so the long-edge flip lines it up with the front. */
function rowsOf(numbers: (number | null)[], cols: number, mirrored: boolean): (number | null)[][] {
  const rows = chunks(numbers as number[], cols) as (number | null)[][];
  return mirrored ? rows.map((row) => [...row, ...Array(cols - row.length).fill(null)].reverse()) : rows;
}

function TagFront() {
  return (
    <div className="pc-piece pc-tag">
      <span className="pc-hole" aria-hidden="true" />
      <img className="pc-tag-emblem" src="/brand/assets/sallimhum-emblem.webp" alt="" />
      <span className="pc-tag-name">سلّمهم</span>
    </div>
  );
}

function TagBack({ n }: { n: number }) {
  return (
    <div className="pc-piece pc-tag">
      <span className="pc-hole" aria-hidden="true" />
      <span className="pc-tag-number">{pad(n)}</span>
      <span className="pc-tag-name">سلّمهم · Sallimhum</span>
    </div>
  );
}

function Sheet({ numbers, side }: { numbers: number[]; side: "front" | "back" }) {
  const rows = rowsOf(numbers, LAYOUT.cols, side === "back");
  return (
    <section className="pc-sheet pc-sheet-tags" data-side={side}>
      {rows.map((row, r) => (
        <div className="pc-row" key={r}>
          {row.map((n, c) => {
            if (n === null) return <div className="pc-piece pc-empty" key={`e${c}`} />;
            return side === "front" ? <TagFront key={n} /> : <TagBack key={n} n={n} />;
          })}
        </div>
      ))}
    </section>
  );
}

/** Settings → Key tags: choose the numbers, preview the A4 sheets, print. */
export function PrintCards({ me }: { me: Me }) {
  const { t } = useT();
  const [from, setFrom] = useState("1");
  const [to, setTo] = useState("30");
  const start = Math.max(1, Math.min(999, Number(from) || 1));
  const end = Math.max(start, Math.min(999, Number(to) || start, start + MAX_PER_PRINT - 1));
  const numbers = Array.from({ length: end - start + 1 }, (_, i) => start + i);
  const perSheet = LAYOUT.cols * LAYOUT.rows;
  const sheets = chunks(numbers, perSheet);
  return (
    <main className="page pc-page">
      <div className="pc-controls">
        <h1>{t("cardsTitle")}</h1>
        <SettingsTabs me={me} />
        <p className="muted">{t("cardsHint")}</p>
        <form className="form-grid" onSubmit={(e) => { e.preventDefault(); window.print(); }}>
          <label className="field"><span>{t("cardsFrom")}</span>
            <input dir="ltr" inputMode="numeric" value={from} onChange={(e) => setFrom(e.target.value.replace(/\D/g, "").slice(0, 3))} /></label>
          <label className="field"><span>{t("cardsTo")}</span>
            <input dir="ltr" inputMode="numeric" value={to} onChange={(e) => setTo(e.target.value.replace(/\D/g, "").slice(0, 3))} /></label>
          <p className="muted span-all" role="status">
            {pad(start)}–{pad(end)} · {sheets.length} {t("cardsSheets")} ({sheets.length * 2} {t("cardsPages")})
          </p>
          <ol className="pc-steps span-all">
            <li>{t("cardsStep1")}</li>
            <li>{t("cardsStep2")}</li>
            <li>{t("cardsStep3")}</li>
          </ol>
          <div className="span-all">
            <button type="submit" className="btn btn-primary"><Icon name="print" /> {t("cardsPrint")}</button>
          </div>
        </form>
      </div>
      <div className="pc-preview" aria-label={t("cardsPreview")}>
        {sheets.map((sheet, i) => (
          <div className="pc-pair" key={i}>
            <Sheet numbers={sheet} side="front" />
            <Sheet numbers={sheet} side="back" />
          </div>
        ))}
      </div>
    </main>
  );
}
