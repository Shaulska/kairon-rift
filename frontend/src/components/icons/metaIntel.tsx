import type React from 'react';
import { IconBase } from './IconBase';
import type { KaironIconProps } from './types';

/** 05/18 · patch-regime — Patch Regime — active patch layer over archived versions */
export const PatchRegimeIcon: React.FC<KaironIconProps> = ({ duotone = false, ...props }) => (
  <IconBase {...props}>
    {duotone && (
      <>
      <polygon points="12,4 20.5,8.5 12,13 3.5,8.5" fill="currentColor" fillOpacity="0.10" stroke="none" />
      </>
    )}
    <polygon points="12,4 20.5,8.5 12,13 3.5,8.5" />
    <path d="M3.5 13l8.5 4.5L20.5 13" strokeOpacity="0.6" />
    <path d="M3.5 17l8.5 4.5L20.5 17" strokeOpacity="0.35" />
  </IconBase>
);

/** 06/18 · matchup-versus — Matchups 1v1 / 2v2 — crossed tactical vectors */
export const MatchupVersusIcon: React.FC<KaironIconProps> = ({ duotone = false, ...props }) => (
  <IconBase {...props}>
    {duotone && (
      <>
      <polygon points="12,9 15,12 12,15 9,12" fill="currentColor" fillOpacity="0.10" stroke="none" />
      </>
    )}
    <path d="M5 19L18.5 5.5" />
    <path d="M14.5 5.5h4v4" />
    <path d="M6.2 14.8l3 3" />
    <path d="M19 19L5.5 5.5" />
    <path d="M9.5 5.5h-4v4" />
    <path d="M17.8 14.8l-3 3" />
  </IconBase>
);

/** 07/18 · soloq-spike — Pro SoloQ Radar — clean breakout spike trend */
export const SoloqSpikeIcon: React.FC<KaironIconProps> = ({ duotone = false, ...props }) => (
  <IconBase {...props}>
    {duotone && (
      <>
      <path d="M3.5 15.5h3.8l2.7-4.5 2.5 3.2L18 6v13.5H3.5Z" fill="currentColor" fillOpacity="0.10" stroke="none" />
      </>
    )}
    <path d="M3.5 19.5h17" />
    <path d="M3.5 15.5h3.8l2.7-4.5 2.5 3.2L18 6" />
    <path d="M14.8 6H18v3.2" />
  </IconBase>
);

/** 08/18 · scrim-private — Private Club Scrims — isolated perimeter shield */
export const ScrimPrivateIcon: React.FC<KaironIconProps> = ({ duotone = false, ...props }) => (
  <IconBase {...props}>
    {duotone && (
      <>
      <path d="M12 6.25L16 7.85V11.45C16 14.35 14.35 16.45 12 17.45C9.65 16.45 8 14.35 8 11.45V7.85L12 6.25Z" fill="currentColor" fillOpacity="0.10" stroke="none" />
      </>
    )}
    <path d="M12 2.75L19.25 5.5V11.5C19.25 16.35 16.25 19.75 12 21.25C7.75 19.75 4.75 16.35 4.75 11.5V5.5L12 2.75Z" />
    <path d="M12 6.25L16 7.85V11.45C16 14.35 14.35 16.45 12 17.45C9.65 16.45 8 14.35 8 11.45V7.85L12 6.25Z" />
    <circle cx="12" cy="11" r="1" fill="currentColor" stroke="none" />
    <path d="M12 12.1V13.8" />
  </IconBase>
);

/** 09/18 · jungle-clear — Early Game Jungle Pathing — clean full-clear S-route */
export const JungleClearIcon: React.FC<KaironIconProps> = ({ duotone = false, ...props }) => (
  <IconBase {...props}>
    {duotone && (
      <>
      <circle cx="5.5" cy="18" r="1.85" fill="currentColor" fillOpacity="0.10" stroke="none" />
      </>
    )}
    <circle cx="5.5" cy="18" r="1.85" />
    <path d="M7.35 18H14a3 3 0 0 0 0-6h-4a3 3 0 0 1 0-6h9" />
    <path d="M16.25 3.5L19 6l-2.75 2.5" />
  </IconBase>
);

/** 10/18 · support-flow — Early Game Support Openings — support beacon with directional flow waves */
export const SupportFlowIcon: React.FC<KaironIconProps> = ({ duotone = false, ...props }) => (
  <IconBase {...props}>
    {duotone && (
      <>
      <polygon points="7.5,8.5 11,12 7.5,15.5 4,12" fill="currentColor" fillOpacity="0.10" stroke="none" />
      </>
    )}
    <polygon points="7.5,8.5 11,12 7.5,15.5 4,12" />
    <circle cx="7.5" cy="12" r="0.8" fill="currentColor" stroke="none" />
    <path d="M13.5 8.5a5 5 0 0 1 0 7" />
    <path d="M17 5.5a9.2 9.2 0 0 1 0 13" strokeOpacity="0.65" />
  </IconBase>
);
