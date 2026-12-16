// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./design/v1.1/fonts.css";
import "./design/v1.1/tokens.css";
import "./styles.css";
import "./design/v1.1/surfaces.css";
import "./app-shell.css";
import { initializeTheme } from "./Design";
import Retrospective from "./Retrospective";
import DelayedSeries from "./DelayedSeries";
import App from "./App";

initializeTheme();

const workspace = new URLSearchParams(location.search).get("workspace");
const view = workspace === "delayed-analysis" ? <DelayedSeries />
  : workspace === "timed-replay" ? <Retrospective timed />
  : workspace === "retrospective" ? <Retrospective /> : <App />;

createRoot(document.getElementById("root")!).render(
  <StrictMode>{view}</StrictMode>,
);
