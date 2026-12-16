import type React from 'react';
import { IconBase } from './IconBase';
import type { KaironIconProps } from './types';

export const ActionWindowIcon: React.FC<KaironIconProps> = (props) => (
  <IconBase variant="linear" {...props}>
    <circle cx="12" cy="12" r="8.5" />
    <path d="M12 7.25V12H16.25" />
    <path d="M12 5.25A6.75 6.75 0 0 1 18.75 12" />
  </IconBase>
);

export const PrepDeadlineIcon: React.FC<KaironIconProps> = (props) => (
  <IconBase variant="linear" {...props}>
    <circle cx="12" cy="13.5" r="7.25" />
    <path d="M9.5 3.25H14.5" />
    <path d="M12 3.25V6.25" />
    <path d="M17.25 8.25L18.75 6.75" />
    <path d="M12 9.5V13.5L14.75 15" />
  </IconBase>
);

export const FallbackRouteIcon: React.FC<KaironIconProps> = (props) => (
  <IconBase variant="linear" {...props}>
    <path d="M4 17V10.5A5.5 5.5 0 0 1 9.5 5H13.5A5.5 5.5 0 0 1 19 10.5V16.5" />
    <path d="M16.25 13.75L19 16.5L21.75 13.75" />
    <path d="M9.75 14.25L13.75 18.25" />
    <path d="M13.75 14.25L9.75 18.25" />
  </IconBase>
);

export const NexusGoalIcon: React.FC<KaironIconProps> = (props) => (
  <IconBase variant="linear" {...props}>
    <polygon points="12 3.25 16.5 11.25 12 18.25 7.5 11.25" />
    <path d="M12 3.25V18.25" />
    <path d="M7.5 11.25H16.5" />
    <path d="M5.5 13.75A7.5 7.5 0 0 0 8.5 19.75" />
    <path d="M18.5 13.75A7.5 7.5 0 0 1 15.5 19.75" />
  </IconBase>
);
