import "leaflet/dist/leaflet.css";

import L from "leaflet";
import { useEffect, useRef, useState } from "react";

import { api } from "../api/client";
import { useT } from "../strings";
import { Icon } from "./Icon";
import { mapsUrl, type Pin, pinFromText } from "./MapPicker";

const RIYADH: Pin = { lat: 24.7136, lng: 46.6753 };
const PLUM = "#62429B";

type Found = { label: string; detail: string; lat: number; lng: number };

// Saudi Arabia (min lon, min lat, max lon, max lat): searches stay inside it (ADR-0027).
const SAUDI = [34.5, 16.3, 55.7, 32.3] as const;
const TYPE_PAUSE_MS = 450;

type PhotonFeature = { geometry: { coordinates: [number, number] };
  properties: { name?: string; street?: string; housenumber?: string; district?: string; locality?: string;
    city?: string; county?: string; state?: string } };

/** Suggestions from Photon (komoot, free, OpenStreetMap data, made for search-as-you-type), near the map's view. */
async function photon(text: string, near: Pin): Promise<Found[]> {
  const url = `https://photon.komoot.io/api/?limit=8&lat=${near.lat}&lon=${near.lng}&bbox=${SAUDI.join(",")}`
    + `&q=${encodeURIComponent(text)}`;
  const response = await fetch(url, { headers: { Accept: "application/json" } });
  if (!response.ok) throw new Error(String(response.status));
  const features = ((await response.json()) as { features: PhotonFeature[] }).features ?? [];
  return features.map(({ geometry, properties: p }) => ({
    label: p.name || [p.street, p.housenumber].filter(Boolean).join(" ") || "—",
    detail: [p.district || p.locality, p.city || p.county, p.state].filter(Boolean).join("، "),
    lat: round(geometry.coordinates[1]), lng: round(geometry.coordinates[0]),
  }));
}

/** OpenStreetMap's Nominatim, only on Search (their policy: no search-as-you-type), inside Saudi Arabia. */
async function nominatim(text: string, lang: string): Promise<Found[]> {
  const url = `https://nominatim.openstreetmap.org/search?format=jsonv2&limit=8&countrycodes=sa&accept-language=${lang}`
    + `&q=${encodeURIComponent(text)}`;
  const response = await fetch(url, { headers: { Accept: "application/json" } });
  if (!response.ok) throw new Error(String(response.status));
  const rows = (await response.json()) as { display_name: string; lat: string; lon: string }[];
  return rows.map((r) => {
    const [label, ...rest] = r.display_name.split(/,\s*/);
    return { label, detail: rest.slice(0, 3).join("، "), lat: round(Number(r.lat)), lng: round(Number(r.lon)) };
  });
}

/** Leaflet with OpenStreetMap tiles (free, no key; attribution shown as their policy requires). A tap moves the pin.
 *  Finding the place (ADR-0027, all free): suggestions while typing, near the map's view, inside Saudi Arabia; a
 *  pasted Google Maps link, a share link from the app included (the server reads its redirect); or "lat, lng". */
export default function MapPickerImpl({ value, onChange, label }: { value: Pin | null; onChange: (pin: Pin) => void;
  label: string }) {
  const { t, lang } = useT();
  const box = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const marker = useRef<L.CircleMarker | null>(null);
  const change = useRef(onChange);
  change.current = onChange;
  const [query, setQuery] = useState("");
  const [found, setFound] = useState<Found[] | null>(null);
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);
  const typed = useRef(0); // the latest keystroke's number: an older reply never replaces a newer one

  useEffect(() => {
    if (!box.current) return;
    const start = value ?? RIYADH;
    const m = L.map(box.current, { zoomControl: true }).setView([start.lat, start.lng], value ? 16 : 11);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        + ' · <a href="https://photon.komoot.io">Photon</a>',
    }).addTo(m);
    m.on("click", (e: L.LeafletMouseEvent) => change.current({ lat: round(e.latlng.lat), lng: round(e.latlng.lng) }));
    map.current = m;
    return () => { m.remove(); map.current = null; marker.current = null; };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const m = map.current;
    if (!m) return;
    if (!value) { marker.current?.remove(); marker.current = null; return; }
    if (marker.current) marker.current.setLatLng([value.lat, value.lng]);
    else marker.current = L.circleMarker([value.lat, value.lng], { radius: 10, color: "#fff", weight: 3,
      fillColor: PLUM, fillOpacity: 1 }).addTo(m);
  }, [value?.lat, value?.lng]); // eslint-disable-line react-hooks/exhaustive-deps

  function go(pin: Pin) {
    onChange(pin);
    map.current?.setView([pin.lat, pin.lng], 17);
  }

  const centre = (): Pin => {
    const c = map.current?.getCenter();
    return c ? { lat: round(c.lat), lng: round(c.lng) } : (value ?? RIYADH);
  };
  const isLink = (text: string) => /^https?:\/\//i.test(text) || /goo\.gl|google\.[a-z.]+\/maps/i.test(text);

  /** Suggestions while typing: a pause, then Photon near the map's view. Links and coordinates wait for Search. */
  function typing(text: string) {
    setQuery(text);
    setProblem("");
    const mine = ++typed.current;
    const clean = text.trim();
    if (clean.length < 3 || isLink(clean) || pinFromText(clean)) { setFound(null); return; }
    window.setTimeout(() => {
      if (mine !== typed.current) return;
      photon(clean, centre()).then((rows) => { if (mine === typed.current) setFound(rows); }).catch(() => undefined);
    }, TYPE_PAUSE_MS);
  }

  async function search(e: { preventDefault: () => void }) {
    e.preventDefault();
    setProblem("");
    setFound(null);
    const text = query.trim();
    if (!text) return;
    const pin = pinFromText(text);
    if (pin) return go(pin);
    setBusy(true);
    const mine = ++typed.current;
    try {
      if (isLink(text)) { // a share link from the app: the server reads where it leads
        const where = await api.resolveMapLink(text);
        return go({ lat: where.lat, lng: where.lng });
      }
      let rows: Found[];
      try { rows = await photon(text, centre()); } catch { rows = []; }
      if (rows.length === 0) rows = await nominatim(text, lang); // the second free source
      if (mine !== typed.current) return;
      setFound(rows);
      if (rows.length === 1) go({ lat: rows[0].lat, lng: rows[0].lng });
    } catch (err) {
      const code = (err as { code?: string }).code;
      setProblem(code === "map_link_invalid" ? t("error_map_link_invalid")
        : code === "map_link_unresolved" ? t("error_map_link_unresolved") : t("mapSearchFailed"));
    } finally {
      setBusy(false);
    }
  }

  function here() {
    setProblem("");
    if (!("geolocation" in navigator)) return setProblem(t("mapNoGeolocation"));
    navigator.geolocation.getCurrentPosition(
      (p) => go({ lat: round(p.coords.latitude), lng: round(p.coords.longitude) }),
      () => setProblem(t("mapNoGeolocation")),
      { enableHighAccuracy: true, timeout: 15_000 },
    );
  }

  return (
    <fieldset className="map-picker">
      <legend>{label}</legend>
      <p className="muted">{t("mapHint")}</p>
      <div className="inline-form">
        <label className="field grow">
          <span className="visually-hidden">{t("mapSearch")}</span>
          <input type="search" dir="auto" value={query} placeholder={t("mapSearch")} aria-label={t("mapSearch")}
            onChange={(e) => typing(e.target.value)} autoComplete="off"
            onKeyDown={(e) => { if (e.key === "Enter") void search(e); }} />
        </label>
        <button type="button" className="btn btn-secondary" disabled={busy} onClick={(e) => void search(e)}>
          {t("find")}
        </button>
        <button type="button" className="btn btn-quiet" onClick={here}><Icon name="pin" /> {t("mapHere")}</button>
      </div>
      {found && found.length > 0 ? (
        <ul className="rows map-results">
          {found.map((f) => (
            <li key={`${f.lat},${f.lng}`}>
              <button type="button" className="row row-button"
                onClick={() => { go({ lat: f.lat, lng: f.lng }); setFound(null); }}>
                <span className="row-title"><bdi>{f.label}</bdi></span>
                {f.detail ? <span className="muted"><bdi>{f.detail}</bdi></span> : null}
              </button>
            </li>
          ))}
        </ul>
      ) : null}
      {found && found.length === 0 ? <p className="muted">{t("findNone")}</p> : null}
      {problem ? <p className="form-error" role="alert">{problem}</p> : null}
      <div ref={box} className="map-box" role="application" aria-label={t("mapTapHint")} />
      <p className="map-readout" aria-live="polite">
        {value ? (
          <>
            <Icon name="check" size={18} /> <span dir="ltr">{value.lat.toFixed(5)}, {value.lng.toFixed(5)}</span>
            <a href={mapsUrl(value)} target="_blank" rel="noopener noreferrer">{t("openInMaps")}</a>
          </>
        ) : <span className="muted">{t("mapNoPin")}</span>}
      </p>
    </fieldset>
  );
}

const round = (n: number) => Math.round(n * 1e6) / 1e6;
