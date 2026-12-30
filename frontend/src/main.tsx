// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { lazy, StrictMode, Suspense, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./design/v1.1/fonts.css";
import "./design/v1.1/tokens.css";
import "./styles.css";
import "./design/v1.1/surfaces.css";
import "./app-shell.css";
import "./coach.css";
import { initializeTheme, LegalNotice } from "./Design";
import App from "./App";
import { ErrorBoundary } from "./ErrorBoundary";
import { authApi } from "./api";

const Retrospective = lazy(() => import("./Retrospective"));
const DelayedSeries = lazy(() => import("./DelayedSeries"));

initializeTheme();

const fallback = (
  <div className="operation-status" role="status">
    Loading view…
  </div>
);

const workspace = new URLSearchParams(location.search).get("workspace");
function Archive({route}: {route: string}) {
  const [local, setLocal] = useState<boolean | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    authApi.me(controller.signal)
      .then(status => { if (!controller.signal.aborted) setLocal(status.auth_mode === "LOCAL_LOOPBACK"); })
      .catch(() => { if (!controller.signal.aborted) setLocal(false); });
    return () => controller.abort();
  }, []);
  if (local === null) return fallback;
  if (route !== "timed-replay" && !local) return <main className="archive-required">
    <h1>Local archive required</h1>
    <p>Historical and delayed analysis use a configured local source. Try the offline fictional example here.</p>
    <a className="button button-primary" href="?workspace=timed-replay">Timed Replay</a>
    <a className="button button-secondary" href="./">Series</a>
    <LegalNotice />
  </main>;
  return <Suspense fallback={fallback}>
    {route === "delayed-analysis" ? <DelayedSeries /> :
      <Retrospective timed={route === "timed-replay"} local={local}/>}
  </Suspense>;
}

const view = workspace && ["delayed-analysis", "timed-replay", "retrospective"].includes(workspace)
  ? <Archive route={workspace}/> : <App/>;

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ErrorBoundary label="Kairon Rift">{view}</ErrorBoundary>
  </StrictMode>,
);
