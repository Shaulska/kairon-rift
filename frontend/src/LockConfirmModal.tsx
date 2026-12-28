// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { useEffect, useRef } from "react";
import type { WorkspaceSnapshot } from "./types";
import { viewTitle } from "./WorkspaceShellContext";
import { Badge, Button } from "./WorkspaceUi";

export function LockConfirmModal({
  open,
  state,
  disabled,
  canActivatePlan,
  championFor,
  onConfirmActivate,
  onReviewFirst,
}: {
  open: boolean;
  state: WorkspaceSnapshot;
  disabled: boolean;
  canActivatePlan: boolean;
  championFor: (id: string) => string;
  onConfirmActivate: (recordOnly: boolean) => void;
  onReviewFirst: () => void;
}) {
  const dialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open) {
      if (!dialog.open) dialog.showModal();
    } else if (dialog.open) {
      dialog.close();
    }
  }, [open]);

  const plan = state.plan;
  const recordOnly = Boolean(
    state.readiness?.status === "POOL_CONFLICT" || state.readiness?.stale,
  );
  const readinessLabel =
    state.readiness?.status === "POOL_FITS"
      ? "Roster pool fits"
      : state.readiness?.status === "POOL_CONFLICT"
        ? "Roster pool conflict"
        : state.readiness?.stale
          ? "Readiness stale"
          : "Practice / unverified roster";

  return (
    <dialog
      ref={dialogRef}
      className="kr-z3-dialog"
      aria-labelledby="lock-confirm-title"
      data-testid="lock-confirm-modal"
      onCancel={(event) => {
        event.preventDefault();
        onReviewFirst();
      }}
    >
      <div className="panel-heading">
        <div>
          <p className="section-kicker">
            MAP {state.series.game_no} · DRAFT LOCKED · COACH FINAL AUTHORITY
          </p>
          <h2 id="lock-confirm-title">Confirm plan activation</h2>
        </div>
        <Badge tone={recordOnly ? "warning" : "positive"}>{readinessLabel}</Badge>
      </div>

      <div className="kr-peek-list" style={{ marginBlock: "12px" }}>
        {state.series.teams.map((team) => {
          const picks = state.draft.picks[team.team_id] ?? [];
          return (
            <div className="kr-peek-card" key={team.team_id}>
              <strong>{team.name} locked picks</strong>
              <p className="kr-mono-wrap">{picks.map(championFor).join(" · ") || "None"}</p>
            </div>
          );
        })}

        {plan && (
          <div className="kr-peek-card">
            <div className="kr-peek-card-head">
              <strong>{plan.title}</strong>
              <Badge tone="warning">PROPOSED · v{plan.plan_version}</Badge>
            </div>
            <p>{plan.series_intent}</p>
          </div>
        )}
      </div>

      {!canActivatePlan ? (
        <div className="kr-brief-controls">
          <p className="role-authority-hint">
            Draft locked &amp; plan proposed. Coach activation is required.
          </p>
          <div className="kr-brief-actions">
            <Button disabled title="Coach authority required">
              Propose to Coach
            </Button>
            <Button variant="secondary" onClick={onReviewFirst}>
              Review plan
            </Button>
          </div>
        </div>
      ) : recordOnly ? (
        <div className="kr-brief-controls">
          <p className="body-muted">
            Current roster readiness flags a conflict or stale lineup. Reassess before activating,
            or record the map without approving team intent.
          </p>
          <div className="kr-brief-actions">
            <Button
              disabled={disabled || !plan}
              onClick={() => onConfirmActivate(true)}
            >
              Record only (no plan activation)
            </Button>
            <Button variant="secondary" onClick={onReviewFirst}>
              Reassess in plan view
            </Button>
          </div>
        </div>
      ) : (
        <div className="kr-brief-controls">
          <p className="body-muted">
            Activating this proposed plan locks strategic intent for Map {state.series.game_no}{" "}
            and advances to Step 3 ({viewTitle("replay", state)}).
          </p>
          <div className="kr-brief-actions">
            <Button
              disabled={disabled || !plan}
              icon="check"
              onClick={() => onConfirmActivate(false)}
            >
              Confirm &amp; Activate Plan
            </Button>
            <Button variant="secondary" onClick={onReviewFirst}>
              Review full plan first
            </Button>
          </div>
        </div>
      )}
    </dialog>
  );
}
