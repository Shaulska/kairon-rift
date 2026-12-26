// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { lazy, StrictMode, Suspense } from "react";
import { createRoot } from "react-dom/client";
import "./design/v1.1/fonts.css";
import "./design/v1.1/tokens.css";
import "./styles.css";
import "./design/v1.1/surfaces.css";
import "./app-shell.css";
import "./coach.css";
import { initializeTheme } from "./Design";
import App from "./App";

const Retrospective = lazy(() => import("./Retrospective"));
const DelayedSeries = lazy(() => import("./DelayedSeries"));

initializeTheme();

const fallback = (
  <div className="operation-status" role="status">
    Loading view…
  </div>
);

const workspace = new URLSearchParams(location.search).get("workspace");
const view =
  workspace === "delayed-analysis" ? (
    <Suspense fallback={fallback}>
      <DelayedSeries />
    </Suspense>
  ) : workspace === "timed-replay" ? (
    <Suspense fallback={fallback}>
      <Retrospective timed />
    </Suspense>
  ) : workspace === "retrospective" ? (
    <Suspense fallback={fallback}>
      <Retrospective />
    </Suspense>
  ) : (
    <App />
  );

createRoot(document.getElementById("root")!).render(
  <StrictMode>{view}</StrictMode>,
);
