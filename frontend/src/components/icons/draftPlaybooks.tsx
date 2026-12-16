import type React from "react";
import { IconBase } from "./IconBase";
import type { KaironIconProps } from "./types";

/** 11/18 · playbook-team — Team Playbooks — open tactical playbook */
export const PlaybookTeamIcon: React.FC<KaironIconProps> = ({ duotone = false, ...props }) => (
  <IconBase {...props}>
    {duotone && (
      <path d="M12 6.5c1.2-1.3 3-2 5-2h2.5A1.5 1.5 0 0 1 21 6v11.5a1.5 1.5 0 0 1-1.5 1.5H17c-2 0-3.8.7-5 2V6.5Z" fill="currentColor" fillOpacity="0.10" stroke="none" />
    )}
    <path d="M12 6.5C10.8 5.2 9 4.5 7 4.5H4.5A1.5 1.5 0 0 0 3 6v11.5A1.5 1.5 0 0 0 4.5 19H7c2 0 3.8.7 5 2" />
    <path d="M12 6.5c1.2-1.3 3-2 5-2h2.5A1.5 1.5 0 0 1 21 6v11.5a1.5 1.5 0 0 1-1.5 1.5H17c-2 0-3.8.7-5 2" />
    <path d="M12 6.5V21" />
    <path d="M6 9.5h3.5" />
    <path d="M6 12.5h3.5" />
    <path d="M14.7 13.8l3.5-3.5" />
    <path d="M16 10.3h2.2v2.2" />
  </IconBase>
);

/** 12/18 · sandbox-personal — Personal Sandbox — dashed draft frame with edit pencil */
export const SandboxPersonalIcon: React.FC<KaironIconProps> = ({ duotone = false, ...props }) => (
  <IconBase {...props}>
    {duotone && (
      <rect x="3.5" y="3.5" width="17" height="17" rx="2.5" fill="currentColor" fillOpacity="0.10" stroke="none" />
    )}
    <path d="M14.5 3.5H6a2.5 2.5 0 0 0-2.5 2.5v12A2.5 2.5 0 0 0 6 20.5h12a2.5 2.5 0 0 0 2.5-2.5v-5" strokeDasharray="2.5 2.2" />
    <path d="M7.2 8.5h4.2" />
    <path d="M7.2 12h2.8" />
    <path d="M19.8 4.2a1.6 1.6 0 0 1 0 2.26l-6.3 6.3-2.9.64.64-2.9 6.3-6.3a1.6 1.6 0 0 1 2.26 0Z" />
  </IconBase>
);

/** 13/18 · structural-passport — Structural Composition Passport — 5-axis balance radar */
export const StructuralPassportIcon: React.FC<KaironIconProps> = ({ duotone = false, ...props }) => (
  <IconBase {...props}>
    {duotone && (
      <polygon points="12,6.2 17.6,10.6 15.1,16.8 8.4,17.4 6.6,10.7" fill="currentColor" fillOpacity="0.10" stroke="none" />
    )}
    <g strokeOpacity="0.28"><path d="M12 12.5 L12 3.5" /><path d="M12 12.5 L20.5 9.7" /><path d="M12 12.5 L17.3 19.7" /><path d="M12 12.5 L6.7 19.7" /><path d="M12 12.5 L3.5 9.7" /></g>
    <polygon points="12,3.5 20.5,9.7 17.3,19.7 6.7,19.7 3.5,9.7" />
    <polygon points="12,6.2 17.6,10.6 15.1,16.8 8.4,17.4 6.6,10.7" />
    <circle cx="12" cy="12.5" r="0.85" fill="currentColor" stroke="none" />
  </IconBase>
);

/** 14/18 · coach-override — COACH_OVERRIDE — manual coach sign-off with clear air gap */
export const CoachOverrideIcon: React.FC<KaironIconProps> = ({ duotone = false, ...props }) => (
  <IconBase {...props}>
    {duotone && (
      <circle cx="8.5" cy="7.5" r="3" fill="currentColor" fillOpacity="0.10" stroke="none" />
    )}
    <circle cx="8.5" cy="7.5" r="3" />
    <path d="M3.25 19.5a5.25 5.25 0 0 1 9.25-3.4" />
    <path d="M14.75 16.75l2 2 4-4.25" />
  </IconBase>
);
