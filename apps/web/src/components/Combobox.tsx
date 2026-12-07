import { useId, useMemo, useRef, useState, type KeyboardEvent } from "react";

import { useT } from "../strings";

export type ComboOption = { id: number; label: string; secondary?: string; search: string };

const ARABIC_DIGITS = "٠١٢٣٤٥٦٧٨٩";
const PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹";

/** Search text that ignores what people type differently: case, Arabic diacritics and tatweel, the hamza forms of
 *  alef, ة/ه, ى/ي, Arabic and Persian digits, spaces, hyphens and dots. */
export function normalizeSearch(text: string): string {
  return text.toLowerCase()
    .replace(/[ً-ٰٟـ]/g, "")
    .replace(/[أإآٱ]/g, "ا").replace(/ى/g, "ي").replace(/ة/g, "ه").replace(/ؤ/g, "و").replace(/ئ/g, "ي")
    .replace(/[٠-٩]/g, (d) => String(ARABIC_DIGITS.indexOf(d)))
    .replace(/[۰-۹]/g, (d) => String(PERSIAN_DIGITS.indexOf(d)))
    .replace(/[\s\-_.]/g, "");
}

const MAX_SHOWN = 60;

/** A searchable list (WAI-ARIA combobox with a listbox). Picking from the list is the normal path; when nothing
 *  matches, the typed text can be used instead, clearly marked as not from the list, so nobody is blocked. */
export function Combobox({ label, options, selectedId, typed, onPick, onTyped, placeholder, disabled, error, hint,
  testId }: {
  label: string; options: ComboOption[]; selectedId: number | null; typed: string;
  onPick: (option: ComboOption) => void; onTyped: (text: string) => void; placeholder?: string; disabled?: boolean;
  error?: string; hint?: string; testId?: string;
}) {
  const { t } = useT();
  const id = useId();
  const listId = `${id}-list`;
  const selected = options.find((o) => o.id === selectedId) ?? null;
  const shown = selected ? selected.label : typed;
  const [query, setQuery] = useState<string | null>(null); // null: not editing, the input shows the choice
  const [active, setActive] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const open = query !== null;

  const matches = useMemo(() => {
    if (query === null) return [];
    const q = normalizeSearch(query);
    const found = q ? options.filter((o) => o.search.includes(q)) : options;
    // Matches that start with the query come first, then the rest in list order.
    return [...found.filter((o) => o.search.startsWith(q)), ...found.filter((o) => !o.search.startsWith(q))]
      .slice(0, MAX_SHOWN);
  }, [options, query]);
  const offerTyped = open && query!.trim().length >= 1 &&
    !options.some((o) => normalizeSearch(o.label) === normalizeSearch(query!));
  const count = matches.length + (offerTyped ? 1 : 0);

  function pick(index: number) {
    if (index < matches.length) onPick(matches[index]);
    else if (offerTyped) onTyped(query!.trim());
    setQuery(null);
  }
  function keyDown(e: KeyboardEvent<HTMLInputElement>) {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (!open) setQuery(shown);
      setActive((a) => Math.min(a + 1, Math.max(count - 1, 0)));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((a) => Math.max(a - 1, 0));
    } else if (e.key === "Enter" && open) {
      e.preventDefault();
      if (count > 0) pick(Math.min(active, count - 1));
    } else if (e.key === "Escape" && open) {
      e.preventDefault();
      setQuery(null);
    }
  }
  const optionId = (i: number) => `${id}-opt-${i}`;

  return (
    <div className={`field combobox ${open ? "is-open" : ""}`} data-testid={testId}>
      <label htmlFor={`${id}-input`}>{label}</label>
      <input ref={input} id={`${id}-input`} role="combobox" aria-expanded={open} aria-controls={listId}
        aria-autocomplete="list" aria-activedescendant={open && count ? optionId(Math.min(active, count - 1)) : undefined}
        aria-invalid={error ? true : undefined} aria-describedby={hint ? `${id}-hint` : undefined}
        value={open ? query! : shown} placeholder={placeholder} disabled={disabled} dir="auto" autoComplete="off"
        spellCheck={false} enterKeyHint="next"
        onFocus={() => { setQuery(""); setActive(0); }}
        onChange={(e) => { setQuery(e.target.value); setActive(0); }}
        onBlur={() => setQuery(null)} onKeyDown={keyDown} />
      {hint ? <small id={`${id}-hint`} className="muted">{hint}</small> : null}
      {open ? (
        <ul id={listId} role="listbox" aria-label={label} className="combo-list">
          {matches.map((o, i) => (
            <li key={o.id} id={optionId(i)} role="option" aria-selected={i === active}
              className={i === active ? "is-active" : ""}
              onMouseDown={(e) => { e.preventDefault(); pick(i); }} onMouseEnter={() => setActive(i)}>
              <span className="combo-label" dir="auto">{o.label}</span>
              {o.secondary ? <span className="combo-secondary" dir="auto">{o.secondary}</span> : null}
            </li>
          ))}
          {offerTyped ? (
            <li id={optionId(matches.length)} role="option" aria-selected={active === matches.length}
              className={`combo-typed ${active === matches.length ? "is-active" : ""}`}
              onMouseDown={(e) => { e.preventDefault(); pick(matches.length); }}
              onMouseEnter={() => setActive(matches.length)}>
              <span className="combo-label" dir="auto">«{query!.trim()}»</span>
              <span className="combo-secondary">{t("notInListTyped")}</span>
            </li>
          ) : null}
          {count === 0 ? <li className="combo-empty" role="presentation">{t("noMatches")}</li> : null}
        </ul>
      ) : null}
      {error ? <p className="form-error" role="alert">{error}</p> : null}
    </div>
  );
}
