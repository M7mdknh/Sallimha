import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";

import { ApiError, api, isAdmin, type Me, SESSION_CHECK_EVENT } from "./api/client";
import { ChunkBoundary } from "./components/ChunkBoundary";
import { LoadFailed, SkeletonRows } from "./components/States";
import { Login } from "./pages/Login";
import { navigate, usePath } from "./router";

// Each role downloads only its own screens (bundle split at the role boundary).
const ValetApp = lazy(() => import("./valet/ValetApp").then((m) => ({ default: m.ValetApp })));
const Console = lazy(() => import("./Console"));
// The customer page at the site root (ADR-0021): its own chunk, so staff screens never load it and it never loads them.
const Landing = lazy(() => import("./pages/Landing"));

type Session = { status: "loading" } | { status: "anonymous" } | { status: "error" } | { status: "ready"; me: Me };

/** Where each role starts: valets on their work, supervisors on Operations, admins on the Dashboard. */
const homeFor = (me: Me) => (me.role === "VALET" ? "/work" : isAdmin(me) ? "/dashboard" : "/operations");

/** Only "not signed in" answers mean signed out; a server error or outage (5xx, a proxy's 502 during a deploy) is a
 *  failure to load, shown with a retry, and the address is kept (B07-03). */
const signedOut = (err: unknown) => err instanceof ApiError && (err.status === 401 || err.status === 403);

const RETURN_TO = "sallimha.returnTo";
function remember(path: string) {
  try {
    if (path !== "/login" && path !== "/") sessionStorage.setItem(RETURN_TO, path);
  } catch { /* storage blocked: the person starts from their home page */ }
}
function takeReturnPath(): string | null {
  try {
    const path = sessionStorage.getItem(RETURN_TO);
    sessionStorage.removeItem(RETURN_TO);
    return path;
  } catch {
    return null;
  }
}

export function App() {
  const path = usePath();
  const [session, setSession] = useState<Session>({ status: "loading" });
  const sessionRef = useRef(session);
  sessionRef.current = session;

  const load = useCallback(async () => {
    try {
      setSession({ status: "ready", me: await api.me() });
    } catch (err) {
      setSession(signedOut(err) ? { status: "anonymous" } : { status: "error" });
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  // A request was refused as not signed in or not allowed: ask once who is signed in. If nobody is (the session
  // expired, or an admin changed or ended the person's access), return to sign-in and come back here afterwards.
  useEffect(() => {
    let checking = false;
    const check = () => {
      if (checking || sessionRef.current.status !== "ready") return;
      checking = true;
      api.me().then(
        () => undefined,
        (err) => {
          if (signedOut(err)) {
            remember(window.location.pathname);
            setSession({ status: "anonymous" });
          }
        },
      ).finally(() => { checking = false; });
    };
    window.addEventListener(SESSION_CHECK_EVENT, check);
    return () => window.removeEventListener(SESSION_CHECK_EVENT, check);
  }, []);

  useEffect(() => {
    if (session.status === "anonymous" && path !== "/login" && path !== "/") {
      remember(path);
      navigate("/login", true);
    }
    if (session.status === "ready" && (path === "/login" || path === "/")) {
      navigate(takeReturnPath() ?? homeFor(session.me), true);
    }
  }, [session, path]);

  // Visitors at the site root see the customer page at once; a signed-in person is sent on to their screens as soon as
  // the session check answers (the effect above), and a failed check never shows a staff error to a visitor.
  if (path === "/" && session.status !== "ready") {
    return (
      <ChunkBoundary fallback={<main className="page"><LoadFailed onRetry={() => window.location.reload()} /></main>}>
        <Suspense fallback={<div className="lp-loading" />}><Landing /></Suspense>
      </ChunkBoundary>
    );
  }
  if (session.status === "loading") return <main className="page"><SkeletonRows /></main>;
  if (session.status === "error") return <main className="page"><LoadFailed onRetry={load} /></main>;
  if (session.status === "anonymous") return <Login onSignedIn={load} />;

  const me = session.me;
  return (
    <ChunkBoundary fallback={<main className="page"><LoadFailed onRetry={() => window.location.reload()} /></main>}>
      <Suspense fallback={<main className="page"><SkeletonRows /></main>}>
        {me.role === "VALET" ? <ValetApp me={me} /> : <Console me={me} path={path} />}
      </Suspense>
    </ChunkBoundary>
  );
}
