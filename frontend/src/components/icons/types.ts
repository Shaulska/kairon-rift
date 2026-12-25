import type { SVGProps } from "react";

export type KaironIconSize = 16 | 18 | 20 | 24 | 32 | number;

export interface KaironIconProps extends SVGProps<SVGSVGElement> {
  /** Optical size in pixels (default: 24, UI standard: 18). */
  size?: KaironIconSize;
  /** Stroke width override (1.75 for linear domain icons, 1.3 for hairline contour icons). */
  strokeWidth?: number;
  /** Enable subtle 10% currentColor duotone surface fill on contour/navigation icons (default: false). */
  duotone?: boolean;
  /** Accessible label; when omitted, icon is marked aria-hidden="true". */
  title?: string;
}

export type DomainIconName =
  // 1. Draft & Pool (Class A — 1.75px monoline)
  | "flex-pick"
  | "draft-pick"
  | "fearless-lock"
  | "draft-ban"
  // 2. Scouting & Review (Class A — 1.75px monoline)
  | "scouting"
  | "coach-decision"
  | "plan-edit"
  | "replay-clip"
  // 3. Plan & Timing (Class A — 1.75px monoline)
  | "action-window"
  | "prep-deadline"
  | "fallback-route"
  | "nexus-goal"
  // 4. Macro Actions (Class A — 1.75px monoline)
  | "ward-add"
  | "ward-remove"
  | "cross-map-trade"
  | "recall-base"
  | "rotation"
  // 5. Roles (Class B — Solid / Duotone)
  | "role-top"
  | "role-jungle"
  | "role-mid"
  | "role-bot"
  | "role-support"
  // 6. Map Objectives (Class B — Solid)
  | "objective-dragon"
  | "objective-baron"
  | "objective-turret"
  | "objective-void-grubs"
  | "objective-rift-herald"
  | "objective-atakhan";

export type ContourIconName =
  | "contour-intel"
  | "contour-draft"
  | "contour-series"
  | "contour-lab"
  | "patch-regime"
  | "matchup-versus"
  | "soloq-spike"
  | "scrim-private"
  | "jungle-clear"
  | "support-flow"
  | "playbook-team"
  | "sandbox-personal"
  | "structural-passport"
  | "coach-override"
  | "fearless-lock-duotone"
  | "replay-rofl"
  | "as-known-then"
  | "byo-storage";

export type KaironIconName = DomainIconName | ContourIconName;
