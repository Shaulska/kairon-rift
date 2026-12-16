import type React from 'react';
import { IconBase } from './IconBase';
import type { KaironIconProps } from './types';

export const ScoutingIcon: React.FC<KaironIconProps> = (props) => (
  <IconBase variant="linear" {...props}>
    <circle cx="7" cy="16" r="3.75" />
    <circle cx="17" cy="16" r="3.75" />
    <path d="M10.75 15.5H13.25" />
    <path d="M3.5 14.5L5.7 7.1A1.8 1.8 0 0 1 7.45 5.75H9.5V11.25" />
    <path d="M20.5 14.5L18.3 7.1A1.8 1.8 0 0 0 16.55 5.75H14.5V11.25" />
    <path d="M9.5 9.5H14.5" />
  </IconBase>
);

export const CoachDecisionIcon: React.FC<KaironIconProps> = (props) => (
  <IconBase variant="linear" {...props}>
    <rect x="8.5" y="2.75" width="7" height="3.25" rx="1.25" />
    <path d="M8.5 4.5H6.5A2 2 0 0 0 4.5 6.5V19A2 2 0 0 0 6.5 21H17.5A2 2 0 0 0 19.5 19V6.5A2 2 0 0 0 17.5 4.5H15.5" />
    <path d="M8.75 13.25L11 15.5L15.5 10.75" />
  </IconBase>
);

export const PlanEditIcon: React.FC<KaironIconProps> = (props) => (
  <IconBase variant="linear" {...props}>
    <rect x="8.5" y="2.75" width="7" height="3.25" rx="1.25" />
    <path d="M8.5 4.5H6.5A2 2 0 0 0 4.5 6.5V19A2 2 0 0 0 6.5 21H10.5" />
    <path d="M19.5 10V6.5A2 2 0 0 0 17.5 4.5H15.5" />
    <path d="M13.25 20.75L14 17.25L18.9 12.35A1.55 1.55 0 0 1 21.1 14.55L16.2 19.45L13.25 20.75Z" />
  </IconBase>
);

export const ReplayClipIcon: React.FC<KaironIconProps> = (props) => (
  <IconBase variant="linear" {...props}>
    <path d="M4.25 12A7.75 7.75 0 1 0 6.55 6.5L4 9" />
    <path d="M4 4.75V9H8.25" />
    <path d="M10.25 9.25L15.25 12L10.25 14.75V9.25Z" />
  </IconBase>
);
