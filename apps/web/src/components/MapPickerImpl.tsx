import "leaflet/dist/leaflet.css";

import L from "leaflet";
import { useEffect, useRef, useState } from "react";

import { useT } from "../strings";
import { Icon } from "./Icon";
import { mapsUrl, type Pin, pinFromText } from "./MapPicker";

const RIYADH: Pin = { lat: 24.7136, lng: 46.6753 };
const PLUM = "#62429B";

type Found = { display_name: string; lat: string; lon: string };

/** Leaflet with OpenStreetMap tiles (free, no key; attribution shown as their policy requires). A tap moves the pin.
 *  The search box also takes a pasted Google Maps link or "lat, lng"; a search goes to OpenStreetMap's Nominatim
 *  only when the admin presses Search (their policy: no search-as-you-type). */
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

  useEffect(() => {
    if (!box.current) return;
    const start = value ?? RIYADH;
    const m = L.map(box.current, { zoomControl: true }).setView([start.lat, start.lng], value ? 16 : 11);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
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

  async function search(e: { preventDefault: () => void }) {
    e.preventDefault();
    setProblem("");
    setFound(null);
    const text = query.trim();
    if (!text) return;
    const pin = pinFromText(text);
    if (pin) return go(pin);
    if (/goo\.gl|maps\.app/.test(text)) return setProblem(t("mapShortLink"));
    setBusy(true);
    try {
      const url = `https://nominatim.openstreetmap.org/search?format=jsonv2&limit=5&accept-language=${lang}`
        + `&q=${encodeURIComponent(text)}`;
      const response = await fetch(url, { headers: { Accept: "application/json" } });
      if (!response.ok) throw new Error(String(response.status));
      const rows = (await response.json()) as Found[];
      setFound(rows);
      if (rows.length === 1) go({ lat: round(Number(rows[0].lat)), lng: round(Number(rows[0].lon)) });
    } catch {
      setProblem(t("mapSearchFailed"));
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
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") void search(e); }} />
        </label>
        <button type="button" className="btn btn-secondary" disabled={busy} onClick={(e) => void search(e)}>
          {t("find")}
        </button>
        <button type="button" className="btn btn-quiet" onClick={here}><Icon name="pin" /> {t("mapHere")}</button>
      </div>
      {found && found.length > 1 ? (
        <ul className="rows map-results">
          {found.map((f) => (
            <li key={`${f.lat},${f.lon}`}>
              <button type="button" className="row row-button"
                onClick={() => { go({ lat: round(Number(f.lat)), lng: round(Number(f.lon)) }); setFound(null); }}>
                <bdi>{f.display_name}</bdi>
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
