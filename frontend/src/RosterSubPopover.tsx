// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { useEffect, useState } from "react";
import type { RosterPlayer } from "../../contracts/generated/http";
import { ChampionChip, useChampionDisplay } from "./Champion";
import { RoleMark, roleOrder as ROLES } from "./RoleMark";
import type { WorkspaceSnapshot } from "./types";
import { Badge, Button } from "./WorkspaceUi";
import { MANUAL_SIX_PLAYER_PRESET } from "./ScenarioChooser";

type Role = RosterPlayer["role"];

export function RosterSubPopover({
  state,
  disabled,
  canManageLineup,
  onClose,
  onPatchLineup,
}: {
  state: WorkspaceSnapshot;
  disabled: boolean;
  canManageLineup: boolean;
  onClose: () => void;
  onPatchLineup: (
    mapNo: number,
    fields: {
      starter_ids?: string[];
      substitutions?: Record<string, string>;
      players?: RosterPlayer[];
    },
  ) => Promise<void>;
}) {
  const { roster, series, draft } = state;
  const { name, images, chip, chips } = useChampionDisplay(state, !!roster || series.fixture_id === "practice-cloud9-g2");
  const mapNo = series.game_no;
  const editable =
    canManageLineup && state.stage === "DRAFT" && !draft.locked && !disabled;

  const canRegister = editable && draft.actions.length === 0 &&
    (series.completed_maps.every(m => m.history_basis === "STAFF_ATTESTED") ||
      (mapNo === 2 && series.fixture_id === "practice-cloud9-g2"));
  const currentMapLineup = roster?.lineups.find((l) => l.game_no === mapNo);
  const baseLineup = currentMapLineup ?? roster?.lineups.at(-1);

  const buildRoleMap = (): Record<Role, string> => {
    const out = {
      TOP: "",
      JUNGLE: "",
      MIDDLE: "",
      BOTTOM: "",
      SUPPORT: "",
    } as Record<Role, string>;
    if (!roster) return out;
    for (const role of ROLES) {
      const activeId = roster.map_lineups?.[String(mapNo)]?.[role];
      if (activeId) {
        out[role] = activeId;
        continue;
      }
      const fromBase = roster.players.find(
        (p) => p.role === role && baseLineup?.starter_ids.includes(p.player_id),
      );
      out[role] =
        fromBase?.player_id ??
        roster.players.find((p) => p.role === role)?.player_id ??
        "";
    }
    return out;
  };

  const [selectedByRole, setSelectedByRole] = useState<Record<Role, string>>(buildRoleMap);

  useEffect(() => {
    setSelectedByRole(buildRoleMap());
  }, [state.context_ref.context_hash, mapNo]);

  const benchPlayers =
    roster?.players.filter(
      (p) => !Object.values(selectedByRole).includes(p.player_id),
    ) ?? [];

  const baselineByRole = buildRoleMap();
  const substitutions: Record<string, string> = {};
  for (const role of ROLES) {
    if (selectedByRole[role] && selectedByRole[role] !== baselineByRole[role]) {
      substitutions[role] = selectedByRole[role];
    }
  }
  const hasSubChanges = Object.keys(substitutions).length > 0;
  const needsInitialMapConfirm = Boolean(roster && !currentMapLineup);

  const historicalMapEntries = Object.entries(roster?.map_lineups ?? {})
    .map(([key, mapRoles]) => ({ mapNo: Number(key), mapRoles }))
    .filter((item) => Number.isFinite(item.mapNo))
    .sort((a, b) => a.mapNo - b.mapNo);

  const playerLabel = (playerId: string) => {
    const player = roster?.players.find((p) => p.player_id === playerId);
    if (!player) return playerId;
    return player.display_name ? `${player.display_name} (${player.player_id})` : player.player_id;
  };

  async function applyLineup() {
    if (!editable || !roster) return;
    if (hasSubChanges) {
      await onPatchLineup(mapNo, { substitutions });
    } else if (needsInitialMapConfirm) {
      await onPatchLineup(mapNo, {
        starter_ids: ROLES.map((role) => selectedByRole[role]),
      });
    }
  }

  async function registerPreset() {
    if (!canRegister || roster) return;
    const known = new Set(draft.pool.map((c) => c.champion_id));
    const poolIds = draft.pool.map((c) => c.champion_id);
    const toNonEmpty = (ids: string[], fallback: string[]): RosterPlayer["champion_ids"] => {
      const list = ids.length > 0 ? ids : fallback;
      return list as RosterPlayer["champion_ids"];
    };
    const players: RosterPlayer[] =
      state.series.origin === "MANUAL"
        ? MANUAL_SIX_PLAYER_PRESET.map((row, idx) => {
            const declared = row.champions
              .split(/[,\s]+/)
              .map((item) => item.trim())
              .filter((id) => known.has(id));
            return {
              player_id: row.player_id,
              display_name: row.display_name,
              role: row.role,
              champion_ids: toNonEmpty(declared, poolIds.slice(idx * 4, idx * 4 + 4)),
            };
          })
        : [
            { player_id: "TOP_1", role: "TOP", champion_ids: toNonEmpty(["C07", "C13"].filter((id) => known.has(id)), poolIds.slice(0, 2)) },
            { player_id: "JUNGLE_1", role: "JUNGLE", champion_ids: toNonEmpty(["C10", "C16", "C26"].filter((id) => known.has(id)), poolIds.slice(2, 4)) },
            { player_id: "MIDDLE_1", role: "MIDDLE", champion_ids: toNonEmpty(["C11", "C21", "C31"].filter((id) => known.has(id)), poolIds.slice(4, 6)) },
            { player_id: "BOTTOM_1", role: "BOTTOM", champion_ids: toNonEmpty(["C18", "C28", "C38"].filter((id) => known.has(id)), poolIds.slice(6, 8)) },
            { player_id: "SUPPORT_1", role: "SUPPORT", champion_ids: toNonEmpty(["C19", "C29", "C39"].filter((id) => known.has(id)), poolIds.slice(8, 10)) },
            { player_id: "TOP_2", role: "TOP", champion_ids: toNonEmpty(["C07", "C08", "C23"].filter((id) => known.has(id)), poolIds.slice(10, 12)) },
          ];
    await onPatchLineup(mapNo, {
      players,
      starter_ids: players.slice(0, 5).map((p) => p.player_id),
    });
  }

  return (
    <section
      className="kr-roster-popover"
      role="dialog"
      aria-label="Roster and substitutions"
      data-testid="roster-sub-popover"
    >
      <div className="kr-peek-card-head">
        <div>
          <p className="section-kicker">MAP {mapNo} STARTING FIVE</p>
          <h3>Roster &amp; Substitutions</h3>
        </div>
        <Button variant="ghost" onClick={onClose}>
          Close
        </Button>
      </div>

      {!roster ? (
        <>
          <p className="body-muted">
            No series roster is registered yet.
            {canRegister && state.series.fixture_id === "practice-cloud9-g2" &&
              <> Fictional TOP · Kira starts without {chip("Rumble")} or {chip("Jayce")}. Bram covers both on the bench.</>}
            {canRegister
              ? " Use the fictional preset or enter your own pools in Team lineup before the first turn."
              : " Register before the first turn of a new series or Game 2 practice."}
          </p>
          {canRegister && (
            <Button variant="secondary" onClick={() => void registerPreset()}>
              Register 6-player preset for Map {mapNo}
            </Button>
          )}
          {!canManageLineup && (
            <p className="role-authority-hint">Coach authority required</p>
          )}
        </>
      ) : (
        <>
          <div className="kr-peek-card-head">
            <Badge tone={hasSubChanges ? "neutral" : roster.status === "POOL_FITS" ? "positive" : "warning"}>
              {hasSubChanges ? "Substitution preview" : roster.status === "POOL_FITS" ? "Pool fits starting five" : "Pool conflict"}
            </Badge>
            <span className="kr-mono-meta">
              {draft.locked
                ? "Locked for this map"
                : editable
                  ? "Editable before draft lock"
                  : !canManageLineup
                    ? "Coach authority required"
                    : "Read-only"}
            </span>
          </div>

          {ROLES.map((role) => {
            const rolePlayers = roster.players.filter((p) => p.role === role);
            const activeId = selectedByRole[role];
            const goals = state.assessment?.branches.map(b => b.pick_id) ??
              (series.fixture_id === "practice-cloud9-g2" && mapNo === 2 ? ["Rumble", "Jayce"] : []);
            const opts = [...(roster.options_by_player[activeId] ?? [])]
              .sort((a,b) => Number(goals.includes(b)) - Number(goals.includes(a)));
            return (
              <div className="kr-roster-sub-row" key={role}>
                <RoleMark lane={role} size={22} />
                <div>
                  <select
                    aria-label={`${role} starter`}
                    className="brief-control kr-bar-select"
                    value={activeId}
                    disabled={!editable || rolePlayers.length <= 1}
                    onChange={(e) =>
                      setSelectedByRole((prev) => ({
                        ...prev,
                        [role]: e.target.value,
                      }))
                    }
                  >
                    {rolePlayers.map((player) => (
                      <option key={player.player_id} value={player.player_id}>
                        {player.display_name
                          ? `${player.display_name} (${player.player_id})`
                          : player.player_id}{" "}
                        · {(roster.options_by_player[player.player_id] ?? []).length} open
                      </option>
                    ))}
                  </select>
                  {opts.length ? <>
                    <span className="sr-only">{opts.map(name).join(", ")}</span>
                    <span className="champ-row" aria-hidden="true">{opts.map(id =>
                      <ChampionChip key={id} name={name(id)} imagePath={images[id]} highlighted={goals.includes(id)} />
                    )}</span>
                  </> : <div className="kr-mono-meta">No open picks</div>}
                </div>
              </div>
            );
          })}

          {benchPlayers.length > 0 && (
            <div>
              <p className="section-kicker">BENCH ({benchPlayers.length})</p>
              {benchPlayers.map(p => {
                const open = roster.options_by_player[p.player_id] ?? [];
                return <div key={p.player_id}>
                  <span className="kr-role-pair"><RoleMark lane={p.role} /> {playerLabel(p.player_id)} · {open.length} open</span>
                  {chips(open)}
                </div>;
              })}
            </div>
          )}

          {!canManageLineup ? (
            <p className="role-authority-hint">Coach authority required</p>
          ) : (
            (hasSubChanges || needsInitialMapConfirm) && (
              <Button
                disabled={!editable}
                onClick={() => void applyLineup()}
              >
                {hasSubChanges
                  ? `Apply substitution for Map ${mapNo}`
                  : `Confirm five for Map ${mapNo}`}
              </Button>
            )
          )}

          {historicalMapEntries.length > 0 && (
            <div className="kr-roster-history">
              <p className="section-kicker">Lineup history · Past maps locked</p>
              {historicalMapEntries.map(({ mapNo: entryMapNo, mapRoles }) => (
                <div
                  key={entryMapNo}
                  className="kr-mono-wrap"
                  data-testid={`map-lineup-${entryMapNo}`}
                >
                  <strong>Map {entryMapNo}:</strong>{" "}
                  {ROLES.map(r => {
                    const id = mapRoles[r];
                    const player = roster.players.find(p => p.player_id === id);
                    return <span className="kr-role-pair" key={r}>
                      <RoleMark lane={r} size={18} /> {player?.display_name
                        ? <><span className="sr-only">{id} </span>{player.display_name}</>
                        : id ?? "—"}
                    </span>;
                  })}
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </section>
  );
}
