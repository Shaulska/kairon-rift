import { useEffect, useState } from "react";
import type { PatchRegimesResponse } from "../../contracts/generated/http";
import { api, ApiError } from "./api";
import { Button } from "./WorkspaceUi";
import { PatchReference } from "./PatchReference";
import { SeriesPlanning } from "./SeriesPlanning";
import type { WorkspaceSnapshot } from "./types";

export function MetaPatchesPanel({ state, nameFor, championFor, onAuthError }: {
  onAuthError: (error: unknown) => void;
  state: WorkspaceSnapshot;
  nameFor: (id: string) => string;
  championFor: (id: string) => string;
}) {
  const [data, setData] = useState<PatchRegimesResponse | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    api.patchRegimes(controller.signal)
      .then(result => { if (!controller.signal.aborted) setData(result); })
      .catch(error => {
        if (controller.signal.aborted) return;
        if (error instanceof ApiError && error.status === 401) onAuthError(error);
        else setFailed(true);
      });
    return () => controller.abort();
  }, [attempt, onAuthError]);

  const active = data?.active_regime;
  return <>
    <section className="panel evidence-stack" aria-label="Workspace rules">
      <p className="section-kicker">Current rehearsal · Map {state.series.game_no}</p>
      <h2>{state.context.patch_id ? `Patch ${state.context.patch_id}` : "Workspace patch unknown"}</h2>
      <h3>{state.ruleset.label}</h3>
      <p>Confirmed picks leave both teams’ pools for later maps. Bans apply only to the current map.</p>
      <p className="body-muted">{state.ruleset.ruleset_id} · {state.ruleset.provenance} · DISABLEMENTS_UNVERIFIED</p>
    </section>
    <section className="panel evidence-stack" aria-label="Patch regimes">
      <h2>{active ? `Active era ${active.era_id} · From patch ${active.reset_patch}` : "Patch regimes"}</h2>
      {failed ? <div role="alert">
        Patch history unavailable. Check the scouting horizon before using earlier maps.{" "}
        <Button onClick={() => { setFailed(false); setAttempt(n => n + 1); }}>Retry</Button>
      </div> : !data ? <p role="status">Loading patch history…</p> : <>
        {!data.configured ? <p>Local patch registry unconfigured. No default floor is connected.</p>
          : !active && <p>No major reset recorded. All available patches remain in scope.</p>}
        {active && <>
          <p>Scouting excludes earlier maps by default. Widen From patch to compare archival play.
            Saved replays keep their original cutoff.</p>
          <p className="body-muted">PRE_RESET_ARCHIVAL · M02 · {data.model_regime_status.M02_L2_cond}</p>
        </>}
        {data.regimes.length > 0 && <details>
          <summary>Patch history ({data.regimes.length})</summary>
          {data.regimes.map(item => <p key={item.reset_patch}>
            {item.reset_patch} · {item.regime_class} · {item.status} · {item.detected_at_utc}
          </p>)}
        </details>}
      </>}
    </section>
    <SeriesPlanning state={state} nameFor={nameFor} championFor={championFor} />
    <section className="panel evidence-stack" aria-label="Patch reference">
      <p className="section-kicker">Separate reference · Applicability unknown</p>
      <h2>Check a second-cast timing</h2>
      <p>Compare the reviewed cooldown change with the setup window before relying on another cast.</p>
      <PatchReference />
      <p className="body-muted">Season launches such as 27.01 open a new era when registered, unless an operator overrides the classification.</p>
    </section>
  </>;
}
