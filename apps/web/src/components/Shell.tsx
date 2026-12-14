import { type ReactNode, useEffect, useRef, useState } from "react";

import { api, isAdmin, type Me } from "../api/client";
import { setLang } from "../i18n";
import { REQUESTS_CHANGED } from "../requestsChanged";
import { navigate, usePath } from "../router";
import { usePoll } from "../usePoll";
import { useT, type StringKey } from "../strings";
import { Icon } from "./Icon";

/** Links by role (AT-59, ADR-0011). Hiding a link is a convenience only; every page's API refuses out-of-role reads.
 *  Supervisors: Operations and Team. Admins add Dashboard and Settings. Valets use their own app (ValetApp). */
function navLinks(me: Me): [string, StringKey][] {
  const operations: [string, StringKey] = ["/operations", "navOps"]; // the list of projects; each opens on its own
  if (!isAdmin(me)) return [operations, ["/team", "navTeam"], ["/requests", "navRequests"]];
  return [["/dashboard", "navDashboard"], operations, ["/team", "navTeam"], ["/requests", "navRequests"],
    ["/settings", "navSettings"]];
}

/** Which top-level section a path belongs to, so sub-pages keep their section highlighted. */
function section(path: string, links: [string, StringKey][]): string | undefined {
  const find = (key: StringKey) => links.find(([, k]) => k === key)?.[0];
  if (/^\/events\/\d+\/report/.test(path)) return find("navDashboard");
  if (/^\/events\/\d+\/settings/.test(path)) return find("navSettings");
  if (/^\/(events|operations|outages|carryover)/.test(path)) return find("navOps");
  if (path.startsWith("/settings") || path.startsWith("/dev/")) return find("navSettings");
  return links.map(([href]) => href).find((href) => path === href || path.startsWith(`${href}/`));
}

export function Shell({ me, children }: { me: Me; children: ReactNode }) {
  const { t, lang } = useT();
  const path = usePath();
  const links = navLinks(me);
  const current = section(path, links);
  // What waits for the team (ADR-0020): new bookings (admins), new phone-died car help, and conversations whose last
  // message is the customer's. The Requests page shows the same counts on its tabs.
  const summary = usePoll(api.requestsSummary, 30_000, []);
  useEffect(() => {
    const again = () => void summary.refresh();
    window.addEventListener(REQUESTS_CHANGED, again);
    return () => window.removeEventListener(REQUESTS_CHANGED, again);
  }, [summary.refresh]);
  const pending = summary.data
    ? summary.data.bookings_new + summary.data.car_help_new + summary.data.conversations_waiting : 0;
  // On a phone the admin's five sections scroll sideways: keep the current one in view, and fade the edge while more
  // sections are hidden past it, so Settings is never silently off screen.
  const navRef = useRef<HTMLElement>(null);
  const [hidden, setHidden] = useState({ before: false, after: false });
  useEffect(() => {
    const nav = navRef.current;
    if (!nav) return undefined;
    const measure = () => {
      const scrolled = Math.abs(nav.scrollLeft); // negative while scrolled in right-to-left
      const before = scrolled > 16; // more than the nav's own inline padding
      const after = nav.scrollWidth - nav.clientWidth - scrolled > 16;
      setHidden((h) => (h.before === before && h.after === after ? h : { before, after }));
    };
    nav.querySelector<HTMLElement>('[aria-current="page"]')?.scrollIntoView({ block: "nearest", inline: "nearest" });
    measure();
    nav.addEventListener("scroll", measure, { passive: true });
    window.addEventListener("resize", measure);
    return () => { nav.removeEventListener("scroll", measure); window.removeEventListener("resize", measure); };
  }, [current, lang]);
  return (
    <div className="app">
      <header className="topbar">
        <a href="/" className="brand" onClick={(e) => { e.preventDefault(); navigate("/"); }}>
          <img src="/brand/assets/sallimhum-mark-64.png" alt="" width={32} height={32} />
          <span className="brand-name">{t("appName")}</span>
        </a>
        <nav className={`nav${hidden.before ? " has-before" : ""}${hidden.after ? " has-more" : ""}`}
          aria-label={t("mainNav")} ref={navRef}>
          {links.map(([href, label]) => (
            <a key={href} href={href} className="nav-link" aria-current={href === current ? "page" : undefined}
              onClick={(e) => { e.preventDefault(); navigate(href); }}>
              {t(label)}
              {label === "navRequests" && pending > 0 ? (
                <span className="nav-badge">{pending}<span className="visually-hidden"> {t("pendingRequests")}</span></span>
              ) : null}
            </a>
          ))}
        </nav>
        <div className="topbar-end">
          <span className="who">{me.name}</span>
          <button type="button" className="btn btn-quiet on-dark" onClick={() => setLang(lang === "ar" ? "en" : "ar")}>
            {lang === "ar" ? "English" : "العربية"}
          </button>
          <button
            type="button"
            className="btn btn-quiet on-dark"
            aria-label={t("signOut")}
            onClick={async () => {
              await api.logout().catch(() => undefined);
              window.location.assign("/login");
            }}
          >
            <Icon name="logout" /> <span className="hide-narrow">{t("signOut")}</span>
          </button>
        </div>
      </header>
      {children}
    </div>
  );
}
