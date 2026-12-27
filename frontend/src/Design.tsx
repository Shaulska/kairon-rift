import { useSyncExternalStore } from "react";
import { readStorage, writeStorage } from "./storage";
import { Icon } from "./Icons";
import { ProductLinks } from "./ProductLinks";

const themeKey = "rift-oracle.theme.v1";

export function initializeTheme() {
  const light = readStorage("localStorage", themeKey) === "light";
  document.documentElement.dataset.theme = light ? "light" : "dark";
}

export const BRAND_PATH =
  "M-285.722,253.924 C-269.202,250.013 -255.575,231.196 -243.037,214.651 C-230.674,198.336 -219.370,184.230 -209.346,168.557 C-187.084,133.748 -171.138,91.208 -166.085,49.077 C-163.097,24.166 -163.918,-0.602 -159.775,-25.586 C-156.323,-46.408 -149.422,-67.381 -138.585,-85.363 C-118.545,-118.617 -85.042,-141.642 -48.309,-153.915 C-5.179,-168.324 42.404,-167.908 85.290,-182.434 C122.271,-194.961 155.758,-218.598 187.087,-241.273 C194.946,-246.960 202.669,-252.588 210.333,-259.351 C217.887,-266.018 225.384,-273.790 230.258,-282.609 C235.373,-291.863 237.600,-302.270 234.980,-311.019 C232.383,-319.692 225.022,-326.736 217.235,-333.183 C185.977,-359.061 147.858,-375.317 108.342,-385.761 C16.785,-409.958 -82.275,-402.951 -167.512,-363.837 C-237.347,-331.790 -297.903,-278.192 -338.866,-212.855 C-387.352,-135.517 -408.386,-41.733 -397.030,49.064 C-391.600,92.487 -378.761,135.226 -360.222,174.225 C-351.784,191.974 -342.165,208.949 -330.741,226.164 C-325.118,234.638 -319.056,243.170 -311.527,248.464 C-303.717,253.955 -294.327,255.961 -285.722,253.924 Z";

export function Brand({ compact = false }: { compact?: boolean }) {
  return (
    <span className="oracle-brand" role="img" aria-label="Kairon Rift">
      <svg className="brand-mark" viewBox="-500 -500 1000 1000" width="32" height="32" aria-hidden="true">
        <g fill="currentColor">
          <path d={BRAND_PATH} />
          <path d={BRAND_PATH} transform="rotate(180)" />
          <rect x="-80.249" y="-80.249" width="160.499" height="160.499" rx="15.250" transform="rotate(45)" />
        </g>
      </svg>
      <span className={compact ? "brand-name sr-only" : "brand-name"}>KAIRON RIFT</span>
    </span>
  );
}

const isDark = () => document.documentElement.dataset.theme !== "light";

export function toggleTheme() {
  const next = isDark() ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  writeStorage("localStorage", themeKey, next);
}

// The command palette and the toolbar both change the document theme.
function subscribeTheme(notify: () => void) {
  const observer = new MutationObserver(notify);
  observer.observe(document.documentElement, { attributeFilter: ["data-theme"] });
  return () => observer.disconnect();
}

export function ThemeToggle() {
  const dark = useSyncExternalStore(subscribeTheme, isDark);
  return (
    <button type="button" className="theme-toggle" aria-label="Dark theme" aria-pressed={dark} onClick={toggleTheme}>
      <Icon name={dark ? "moon" : "sun"} size={16} />
    </button>
  );
}

export const riotNotice = "Kairon Rift isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games " +
  "or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all " +
  "associated properties are trademarks or registered trademarks of Riot Games, Inc.";

export function LegalNotice({ links = false }: { links?: boolean }) {
  return (
    <footer className="legal-notice">
      {links && <ProductLinks />}
      {riotNotice}
    </footer>
  );
}
