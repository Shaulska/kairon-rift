// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { KaironIcon, type KaironIconName } from "./components/icons";
import type { ForgeRole } from "./WorkspaceShellContext";
import "./role-mark.css";

export const roleOrder: ForgeRole[] = ["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT"];

export const lanes = {
  TOP: { icon: "role-top", name: "Top" },
  JUNGLE: { icon: "role-jungle", name: "Jungle" },
  MIDDLE: { icon: "role-mid", name: "Middle" },
  BOTTOM: { icon: "role-bot", name: "Bottom" },
  SUPPORT: { icon: "role-support", name: "Support" },
} satisfies Record<ForgeRole, { icon: KaironIconName; name: string }>;

// Keep unfamiliar provider labels intact. A missing role cannot imply a specific lane.
export function RoleMark({ lane, size = 20 }: { lane: string; size?: number }) {
  const key = lane.toUpperCase();
  if (!Object.hasOwn(lanes, key)) return <>{lane}</>;
  const { icon, name } = lanes[key as ForgeRole];
  return (
    <span className="kr-role-mark" title={name} data-lane={key}>
      <KaironIcon name={icon} size={size} />
      <span className="kr-role-name">{lane}</span>
    </span>
  );
}
