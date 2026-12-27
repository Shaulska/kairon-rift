// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { gameCount } from "./sampleSize";
import "./win-rate.css";

export function WinRate({ value, pill = false }: { value: number | null; pill?: boolean }) {
  if (value === null) return <>—</>;
  // Compare at the same precision as the printed rate, including at band edges.
  const rate = (value * 100).toFixed(1);
  const points = Number(rate);
  const band = points <= 45 ? "low" : points < 48 ? "below" :
    points <= 52 ? "even" : points < 55 ? "above" : "high";
  return <span className={pill ? "matchups-rate matchups-rate--pill" : "matchups-rate"} data-band={band}>{rate}%</span>;
}

export function WinRateNote({ weight }: { weight?: number }) {
  return <>
    {weight != null && <>To smooth small samples, we give a 50% baseline the weight of {gameCount(weight)}.
      As the sample grows, the observed results carry more weight. </>}
    The 95% range is the Wilson confidence interval for the observed win rate. A wider range means more uncertainty.
  </>;
}
