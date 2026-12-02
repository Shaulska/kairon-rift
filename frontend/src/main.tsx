import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource/poppins/latin-700.css";
import "@fontsource/inter/latin-400.css";
import "@fontsource/inter/latin-600.css";
import "@fontsource/space-grotesk/latin-600.css";
import "@fontsource/ibm-plex-mono/latin-500.css";
import "./design/v0.4/tokens.css";
import "./styles.css";
import { initializeTheme } from "./Design";
import Retrospective from "./Retrospective";
import App from "./App";

initializeTheme();

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    {new URLSearchParams(location.search).get("workspace") === "retrospective" ? <Retrospective /> : <App />}
  </StrictMode>,
);
