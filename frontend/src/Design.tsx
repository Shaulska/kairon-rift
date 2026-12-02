import { useState } from "react";
import { readStorage, writeStorage } from "./storage";
import { Icon } from "./Icons";

const themeKey = "rift-oracle.theme.v1";

export function initializeTheme() {
  const dark = readStorage("localStorage", themeKey) === "dark";
  document.documentElement.dataset.theme = dark ? "dark" : "light";
}

export function Brand() {
  return (
    <span className="oracle-brand" role="img" aria-label="Kairon Rift">
      <img src="/brand/v0.4/oracle-flow-geometric.svg" alt="" width="32" height="32" />
      <span className="brand-name">KAIRON RIFT</span>
    </span>
  );
}

export function ThemeToggle() {
  const [dark, setDark] = useState(document.documentElement.dataset.theme === "dark");
  function toggle() {
    const next = dark ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    setDark(!dark);
    writeStorage("localStorage", themeKey, next);
  }
  return (
    <button type="button" className="theme-toggle" aria-label="Dark theme" aria-pressed={dark} onClick={toggle}>
      <Icon name={dark ? "moon" : "sun"} size={16} />
      {dark ? "Dark" : "Light"}
    </button>
  );
}

export function LegalNotice() {
  return (
    <footer className="legal-notice">
      Kairon Rift isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games
      or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all
      associated properties are trademarks or registered trademarks of Riot Games, Inc.
    </footer>
  );
}
