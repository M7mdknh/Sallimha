import { useT } from "../strings";
import { Icon } from "./Icon";

/** The place's location in Google Maps for valets and supervisors (ADR-0024); "location not set" for a place from
 *  before locations were required. Opens outside the app. */
export function PlaceMapLink({ url, button = false }: { url: string | null | undefined; button?: boolean }) {
  const { t } = useT();
  if (!url) return <span className="muted" data-testid="place-map-missing">{t("placeNoLocation")}</span>;
  return (
    <a className={button ? "btn btn-secondary" : "place-map-link"} href={url} target="_blank" rel="noopener noreferrer"
      data-testid="place-map-link">
      <Icon name="pin" size={16} /> {t("placeMapLink")}
    </a>
  );
}
