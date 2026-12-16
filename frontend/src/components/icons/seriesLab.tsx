import type React from "react";
import { IconBase } from "./IconBase";
import type { KaironIconProps } from "./types";

/** 15/18 · fearless-lock-duotone — Fearless Pool / Used Champions Lock (duotone contour variant) */
export const FearlessLockDuotoneIcon: React.FC<KaironIconProps> = ({ duotone = false, ...props }) => (
  <IconBase {...props}>
    {duotone && (
      <rect x="5.5" y="9.5" width="13" height="9" rx="2.2" fill="currentColor" fillOpacity="0.10" stroke="none" />
    )}
    <path d="M8.5 9.5V7a3.5 3.5 0 0 1 7 0v2.5" />
    <rect x="5.5" y="9.5" width="13" height="9" rx="2.2" />
    <circle cx="12" cy="13.2" r="1" />
    <path d="M12 14.2v1.8" />
    <path d="M8 20.8h8" strokeOpacity="0.55" />
  </IconBase>
);

/** 16/18 · replay-rofl — Local .rofl Replay & Timeline scrubber */
export const ReplayRoflIcon: React.FC<KaironIconProps> = ({ duotone = false, ...props }) => (
  <IconBase {...props}>
    {duotone && (
      <rect x="3" y="4.5" width="18" height="12" rx="2.5" fill="currentColor" fillOpacity="0.10" stroke="none" />
    )}
    <rect x="3" y="4.5" width="18" height="12" rx="2.5" />
    <path d="M10.25 8.15L14.75 10.5L10.25 12.85Z" />
    <line x1="4" y1="19.75" x2="20" y2="19.75" />
    <circle cx="10.5" cy="19.75" r="1.25" fill="currentColor" stroke="none" />
  </IconBase>
);

/** 17/18 · as-known-then — Epistemic Time-Gate — AS_KNOWN_THEN historical cutoff */
export const AsKnownThenIcon: React.FC<KaironIconProps> = ({ duotone = false, ...props }) => (
  <IconBase {...props}>
    {duotone && (
      <circle cx="12.25" cy="13" r="7.25" fill="currentColor" fillOpacity="0.10" stroke="none" />
    )}
    <path d="M10.25 3.25h4" />
    <path d="M12.25 3.25v2.5" />
    <path d="M5.85 9.65a7.25 7.25 0 1 1 .85 7.95" />
    <path d="M5.55 6.85v2.95h2.95" />
    <path d="M12.25 9.25V13l2.5 1.5" />
    <circle cx="12.25" cy="13" r="0.65" fill="currentColor" stroke="none" />
  </IconBase>
);

/** 18/18 · byo-storage — BYO Storage — self-hosted server rack node */
export const ByoStorageIcon: React.FC<KaironIconProps> = ({ duotone = false, ...props }) => (
  <IconBase {...props}>
    {duotone && (
      <>
        <rect x="4" y="4" width="16" height="6.5" rx="1.5" fill="currentColor" fillOpacity="0.10" stroke="none" />
        <rect x="4" y="13.5" width="16" height="6.5" rx="1.5" fill="currentColor" fillOpacity="0.10" stroke="none" />
      </>
    )}
    <rect x="4" y="4" width="16" height="6.5" rx="1.5" />
    <rect x="4" y="13.5" width="16" height="6.5" rx="1.5" />
    <line x1="7.5" y1="10.5" x2="7.5" y2="13.5" />
    <line x1="16.5" y1="10.5" x2="16.5" y2="13.5" />
    <circle cx="7.25" cy="7.25" r="0.65" fill="currentColor" stroke="none" />
    <line x1="11.5" y1="7.25" x2="17" y2="7.25" />
    <circle cx="7.25" cy="16.75" r="0.65" fill="currentColor" stroke="none" />
    <line x1="11.5" y1="16.75" x2="17" y2="16.75" />
  </IconBase>
);
