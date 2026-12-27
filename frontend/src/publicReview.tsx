// SPDX-License-Identifier: AGPL-3.0-only
import { useState } from "react";
import { createRoot } from "react-dom/client";
import "./design/v1.1/fonts.css";
import "./design/v1.1/tokens.css";
import "./styles.css";
import "./design/v1.1/surfaces.css";
import { Brand, initializeTheme, LegalNotice, ThemeToggle } from "./Design";
import { ProductLinks } from "./ProductLinks";
import "./public-review.css";

initializeTheme();

// These are fictional practice logs. No authenticated app, network reads or persistent player state.
const sample = [
  { champion: "Orianna", games: [0, 1, 0, 0, 1, 0, 0, 1, 0, 2, 0, 1, 1, 1],
    prompt: "Ask your mid laner which matchup they practiced. Would Orianna still be a fallback if the first pick is banned?",
    exercise: "Compare the first three waves against a ranged opponent. Choose one trade to repeat in a scrim." },
  { champion: "Azir", games: [1, 1, 0, 2, 1, 0, 1, 0, 0, 0, 1, 0, 0, 0],
    prompt: "One game is too little to infer a change in the draft plan. Check the practice schedule first.",
    exercise: "Ask the player which matchups still need work. Keep the existing draft options open." },
] as const;
const sum = (values: readonly number[]) => values.reduce((total, value) => total + value, 0);

function Practice() {
  const [choice, setChoice] = useState(0);
  const row = sample[choice];
  const current = row.games.slice(7);
  const count = sum(current);
  return <>
    <div className="kr-ex-switch" role="group" aria-label="Choose a champion">
      {sample.map(({ champion }, i) => (
        <button key={champion} type="button" aria-pressed={choice === i} onClick={() => setChoice(i)}>
          {champion}
        </button>
      ))}
    </div>
    <div aria-live="polite" aria-atomic="true">
      <div className="kr-week">
        <p><strong>{count}</strong> {count === 1 ? "game" : "games"} in 7 days</p>
        <p>Previous week <b>{sum(row.games.slice(0, 7))}</b></p>
      </div>
      <ol className="kr-week-plot" aria-label={row.champion + " games by day"}>
        {current.map((n, day) => (
          <li key={day}>
            <span>{n}</span>
            <div aria-hidden="true" style={{ height: n * 24 + 2 }} />
            <small>{["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][day]}</small>
          </li>
        ))}
      </ol>
      <p className="kr-guidance">{row.prompt}</p>
    </div>
    <details key={choice}>
      <summary>Plan a follow-up</summary>
      <p>{row.exercise}</p>
    </details>
  </>;
}

createRoot(document.getElementById("identity")!).render(<Brand />);
createRoot(document.getElementById("theme")!).render(<ThemeToggle />);
createRoot(document.getElementById("product-footer")!).render(<><ProductLinks /><LegalNotice /></>);
const practice = document.getElementById("practice-log");
if (practice) createRoot(practice).render(<Practice />);
