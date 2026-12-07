import { useCallback, useEffect, useMemo, useState } from "react";

import { api, type Schemas } from "../api/client";
import { useT } from "../strings";
import { Combobox, normalizeSearch, type ComboOption } from "./Combobox";

type Catalogue = Schemas["VehicleCatalogue"];
type Colour = Schemas["ColourEnum"] | "";
export type CarValue = { makeId: number | null; makeOther: string; modelId: number | null; modelOther: string;
  colour: Colour };
export const EMPTY_CAR: CarValue = { makeId: null, makeOther: "", modelId: null, modelOther: "", colour: "" };

let cached: Promise<Catalogue> | null = null;

/** The car catalogue (ADR-0015), fetched once per session when a car is first entered. */
function useCatalogue() {
  const [data, setData] = useState<Catalogue | null>(null);
  const [failed, setFailed] = useState(false);
  const load = useCallback(() => {
    setFailed(false);
    cached ??= api.vehicleCatalogue();
    cached.then(setData).catch(() => { cached = null; setFailed(true); });
  }, []);
  useEffect(load, [load]);
  return { data, failed, retry: load };
}

/** The request fields for the server: the make (picked or typed), the model and the colour, plus the valet's language
 *  so the description reads naturally to them. */
export function carBody(car: CarValue, lang: "ar" | "en") {
  return { make_id: car.makeId, make_other: car.makeId ? "" : car.makeOther.trim(), model_id: car.modelId,
    model_other: car.modelId ? "" : car.modelOther.trim(), colour: car.colour, display_language: lang };
}

export function carFromEntry(entry: { make_id: number | null; make_other: string; model_id: number | null;
  model_other: string; colour: string }): CarValue {
  return { makeId: entry.make_id, makeOther: entry.make_other, modelId: entry.model_id, modelOther: entry.model_other,
    colour: entry.colour as Colour };
}

const SWATCH: Record<string, string> = {
  white: "#ffffff", black: "#1c1c1c", silver: "#c4c7cc", grey: "#7c7f85", red: "#c62828", maroon: "#6d1b2b",
  blue: "#1f5fbf", green: "#2e7d32", brown: "#6d4c35", beige: "#d9c7a7", gold: "#c6a15b", yellow: "#f2c230",
  orange: "#e5791f",
};

/** Make and model from searchable lists, so they are not mistyped; a car missing from the list can be typed. The
 *  colour is one tap from a fixed list. */
export function VehicleFields({ value, onChange, errors }: { value: CarValue; onChange: (v: CarValue) => void;
  errors?: { make?: string; model?: string } }) {
  const { t, lang } = useT();
  const { data, failed, retry } = useCatalogue();
  const set = (patch: Partial<CarValue>) => onChange({ ...value, ...patch });

  const makes: ComboOption[] = useMemo(() => (data?.makes ?? []).map((m) => ({
    id: m.id, label: lang === "ar" && m.ar ? m.ar : m.en, secondary: m.ar ? (lang === "ar" ? m.en : m.ar) : undefined,
    search: normalizeSearch([m.en, m.ar, ...m.aliases].join(" ")),
  })), [data, lang]);
  const make = data?.makes.find((m) => m.id === value.makeId) ?? null;
  const models: ComboOption[] = useMemo(() => (make?.models ?? []).map((m) => ({
    id: m.id, label: m.name, search: normalizeSearch(m.name),
  })), [make]);
  const hasMake = Boolean(value.makeId || value.makeOther.trim());

  // If the list cannot load, the make and model can still be typed (and any refusal is still shown): a failed list
  // never leaves the valet unable to register a car.
  const ready = Boolean(data) || failed;
  return (
    <div className="vehicle-fields" data-testid="vehicle-fields" aria-busy={ready ? undefined : true}>
      {failed ? (
        <div className="notice notice-warning" role="alert">
          <p>{t("catalogueFailed")}</p>
          <button type="button" className="btn btn-secondary" onClick={retry}>{t("retry")}</button>
        </div>
      ) : null}
      <Combobox label={t("carMake")} options={makes} selectedId={value.makeId} typed={value.makeOther}
        placeholder={ready ? t("carMakePlaceholder") : t("catalogueLoading")} disabled={!ready}
        error={errors?.make} testId="car-make"
        onPick={(o) => set({ makeId: o.id, makeOther: "", modelId: null, modelOther: "" })}
        onTyped={(text) => set({ makeId: null, makeOther: text, modelId: null, modelOther: "" })} />
      <Combobox label={t("carModel")} options={models} selectedId={value.modelId} typed={value.modelOther}
        placeholder={hasMake ? t("carModelPlaceholder") : t("chooseMakeFirst")} disabled={!ready || !hasMake}
        error={errors?.model} testId="car-model"
        onPick={(o) => set({ modelId: o.id, modelOther: "" })} onTyped={(text) => set({ modelId: null, modelOther: text })} />
      <fieldset className="choices colour-choices">
        <legend>{t("carColour")}</legend>
        {(data?.colours ?? []).map((c) => (
          <label key={c.code} className={`choice colour-choice ${value.colour === c.code ? "is-on" : ""}`}>
            <input type="radio" name="car-colour" checked={value.colour === c.code}
              onChange={() => set({ colour: c.code as Colour })} />
            {SWATCH[c.code] ? <span className="swatch" style={{ background: SWATCH[c.code] }} aria-hidden="true" /> : null}
            <span>{lang === "ar" ? c.ar : c.en}</span>
          </label>
        ))}
      </fieldset>
    </div>
  );
}
