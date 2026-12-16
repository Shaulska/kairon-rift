import type React from 'react';
import { IconBase } from './IconBase';
import type { KaironIconProps } from './types';

export const FlexPickIcon: React.FC<KaironIconProps> = (props) => (
  <IconBase variant="linear" {...props}>
    <path d="M3.5 12H9" />
    <path d="M9 12C11.5 12 12 7 15 7H20" />
    <path d="M17 4.25L20 7L17 9.75" />
    <path d="M9 12C11.5 12 12 17 15 17H20" />
    <path d="M17 14.25L20 17L17 19.75" />
  </IconBase>
);

export const DraftPickIcon: React.FC<KaironIconProps> = (props) => (
  <IconBase variant="linear" {...props}>
    <rect x="3.5" y="3.5" width="17" height="17" rx="3.5" />
    <path d="M8.25 12.25L10.85 14.85L15.75 9.5" />
  </IconBase>
);

export const FearlessLockIcon: React.FC<KaironIconProps> = (props) => (
  <IconBase variant="linear" {...props}>
    <rect x="5" y="10.5" width="14" height="10" rx="2.5" />
    <path d="M8 10.5V7.5A4 4 0 0 1 16 7.5V10.5" />
    <path d="M12 14.5V16.75" />
  </IconBase>
);

export const DraftBanIcon: React.FC<KaironIconProps> = (props) => (
  <IconBase variant="linear" {...props}>
    <circle cx="12" cy="12" r="8.5" />
    <path d="M6 6L18 18" />
  </IconBase>
);
