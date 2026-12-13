import { lazy, Suspense } from "react";

import { SkeletonRows } from "./States";

export type Pin = { lat: number; lng: number };

// The map (Leaflet and OpenStreetMap tiles) is its own chunk: only the Places screens that set a location load it.
const Impl = lazy(() => import("./MapPickerImpl"));

/** Choose a place's location: search or paste a Google Maps link, use the current location, or tap the map. */
export function MapPicker(props: { value: Pin | null; onChange: (pin: Pin) => void; label: string }) {
  return (
    <Suspense fallback={<SkeletonRows rows={2} />}>
      <Impl {...props} />
    </Suspense>
  );
}

/** Coordinates in a pasted Google Maps link or typed as "lat, lng"; null when there are none (a search instead). */
export function pinFromText(text: string): Pin | null {
  const patterns = [
    /!3d(-?\d{1,2}\.\d+)!4d(-?\d{1,3}\.\d+)/, // …!3d24.7136!4d46.6753: the place's own pin, before the view
    /[?&](?:q|query|ll|destination)=(-?\d{1,2}\.\d+),\s*(-?\d{1,3}\.\d+)/, // ?q=24.7136,46.6753
    /@(-?\d{1,2}\.\d+),\s*(-?\d{1,3}\.\d+)/, // …/@24.7136,46.6753,15z: the view's centre
    /^\s*(-?\d{1,2}\.\d+)\s*[,،]\s*(-?\d{1,3}\.\d+)\s*$/, // 24.7136, 46.6753
  ];
  for (const pattern of patterns) {
    const m = text.match(pattern);
    if (m) {
      const lat = Number(m[1]);
      const lng = Number(m[2]);
      if (Math.abs(lat) <= 90 && Math.abs(lng) <= 180) return { lat, lng };
    }
  }
  return null;
}

export const mapsUrl = (pin: Pin) => `https://www.google.com/maps?q=${pin.lat},${pin.lng}`;
