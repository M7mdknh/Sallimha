import type { Me } from "../api/client";
import { Icon } from "../components/Icon";
import { devText } from "../dev/strings";
import { navigate, usePath } from "../router";
import { useT } from "../strings";

/** Settings' sections. Everyday configuration first; delivery diagnostics, WhatsApp status and the development
 *  simulator are grouped under Advanced, away from ordinary staff screens (ADR-0011). The simulator tab exists only
 *  in development builds (dev/tools.d.ts) and only when the server says the simulator is on. */
export function SettingsTabs({ me }: { me: Me }) {
  const { t, lang } = useT();
  const path = usePath();
  const tabs: [string, string, string][] = [
    ["/settings/operation", t("setOperation"), "pin"], ["/settings", t("setTimings"), "clock"],
    ["/settings/cards", t("cardsTitle"), "key"]];
  const advanced: [string, string, string][] = [
    ["/settings/delivery", t("setDelivery"), "send"], ["/settings/whatsapp", t("setIntegration"), "message"]];
  if (__SALLIMHA_DEV_TOOLS__ && me.simulator) advanced.push(["/dev/simulator", devText(lang, "setSimulator"), "refresh"]);
  const link = ([href, label, icon]: [string, string, string]) => (
    <a key={href} href={href}
      aria-current={path === href || (href === "/settings/operation" && path.startsWith("/settings/places/")) ? "page" : undefined}
      onClick={(e) => { e.preventDefault(); navigate(href); }}>
      <Icon name={icon} size={18} /> {label}
    </a>
  );
  return (
    <nav className="subtabs" aria-label={t("navSettings")}>
      {tabs.map(link)}
      <span className="subtabs-sep" aria-hidden="true" />
      <span className="subtabs-label">{t("setAdvanced")}</span>
      {advanced.map(link)}
    </nav>
  );
}
