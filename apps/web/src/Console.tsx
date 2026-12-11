import { lazy, Suspense, type ReactElement } from "react";

import { isAdmin, type Me } from "./api/client";
import { Shell } from "./components/Shell";
import { Forbidden, SkeletonRows } from "./components/States";
import { Carryover } from "./pages/Carryover";
import { Dashboard } from "./pages/Dashboard";
import { Incidents } from "./pages/Incidents";
import { Integrations } from "./pages/Integrations";
import { Live } from "./pages/Live";
import { Manage } from "./pages/Manage";
import { Operations } from "./pages/Operations";
import { OpsHome } from "./pages/Ops";
import { Outages } from "./pages/Outages";
import { PrintCards } from "./pages/PrintCards";
import { Project } from "./pages/Project";
import { Report } from "./pages/Report";
import { Requests } from "./pages/Requests";
import { Settings } from "./pages/Settings";
import { Team } from "./pages/Team";
import { lastEvent, rememberEvent } from "./session";

// Development builds only (dev/tools.d.ts): a production build drops this branch and the simulator chunk with it.
const Simulator = __SALLIMHA_DEV_TOOLS__ ? lazy(() => import("./dev/Simulator")) : null;

/** The supervisor and admin console, loaded only for those roles: valets and the sign-in page never download it. */
export default function Console({ me, path }: { me: Me; path: string }) {
  const scoped = path.match(/^\/events\/(\d+)(?:\/(tickets|incidents|report|settings)(?:\/(\d+))?)?\/?$/);
  const eventId = scoped ? Number(scoped[1]) : undefined;
  if (eventId) rememberEvent(eventId);
  const sub = scoped?.[3] ? Number(scoped[3]) : undefined;
  const adminOnly = (page: () => ReactElement) => () => (isAdmin(me) ? page() : <main className="page"><Forbidden /></main>);
  const pages: Record<string, () => ReactElement> = {
    "/operations": () => <OpsHome me={me} />,
    "/team": () => <Team me={me} eventHint={lastEvent()} />,
    "/requests": () => <Requests me={me} />,
    "/staff": () => <Team me={me} eventHint={lastEvent()} />,
    "/outages": () => <Outages me={me} eventId={lastEvent()} />,
    "/carryover": adminOnly(() => <Carryover me={me} eventId={lastEvent()} />),
    "/dashboard": adminOnly(() => <Dashboard me={me} eventHint={lastEvent()} />),
    "/settings": adminOnly(() => <Settings me={me} />),
    "/settings/operation": adminOnly(() => <Manage me={me} />),
    "/settings/cards": adminOnly(() => <PrintCards me={me} />),
    "/settings/delivery": adminOnly(() => <Operations me={me} />),
    "/settings/whatsapp": adminOnly(() => <Integrations me={me} />),
  };
  const placePage = path.match(/^\/settings\/places\/(\d+)(?:\/(projects|details|zones|defaults))?\/?$/);
  let page = <OpsHome me={me} />;
  if (scoped && scoped[2] === "incidents") page = <Incidents eventId={eventId!} incidentId={sub} me={me} />;
  else if (scoped && scoped[2] === "report") page = <Report eventId={eventId!} me={me} />;
  else if (scoped && scoped[2] === "settings") page = isAdmin(me) ? <Project eventId={eventId!} me={me} />
    : <main className="page"><Forbidden /></main>;
  else if (scoped) page = <Live me={me} eventId={eventId!} ticketId={scoped[2] === "tickets" ? sub : undefined} />;
  else if (placePage) page = isAdmin(me) ? <Manage me={me} placeId={Number(placePage[1])} tab={placePage[2]} />
    : <main className="page"><Forbidden /></main>;
  else if (pages[path]) page = pages[path]();
  else if (Simulator && path === "/dev/simulator" && me.simulator) {
    page = <Suspense fallback={<main className="page"><SkeletonRows /></main>}><Simulator me={me} /></Suspense>;
  }
  return (
    <Shell me={me}>
      {page}
    </Shell>
  );
}
