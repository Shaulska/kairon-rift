import type React from 'react';
import { IconBase } from './IconBase';
import type { KaironIconProps } from './types';

export const WardAddIcon: React.FC<KaironIconProps> = (props) => (
  <IconBase variant="linear" {...props}>
    <path d="M2.75 11.5C4.85 7.75 8.15 5.75 12 5.75C15.85 5.75 19.15 7.75 21.25 11.5C20.5 12.8 19.6 13.85 18.55 14.7" />
    <path d="M2.75 11.5C4.85 15.25 8.15 17.25 12 17.25C12.75 17.25 13.45 17.15 14.15 17" />
    <circle cx="12" cy="11.5" r="2.85" />
    <path d="M18 14.75V20.25" />
    <path d="M15.25 17.5H20.75" />
  </IconBase>
);

export const WardRemoveIcon: React.FC<KaironIconProps> = (props) => (
  <IconBase variant="linear" {...props}>
    <path d="M2.75 11.5C4.85 7.75 8.15 5.75 12 5.75C15.85 5.75 19.15 7.75 21.25 11.5C20.5 12.8 19.6 13.85 18.55 14.7" />
    <path d="M2.75 11.5C4.85 15.25 8.15 17.25 12 17.25C12.75 17.25 13.45 17.15 14.15 17" />
    <circle cx="12" cy="11.5" r="2.85" />
    <path d="M15.25 17.5H20.75" />
  </IconBase>
);

export const CrossMapTradeIcon: React.FC<KaironIconProps> = (props) => (
  <IconBase variant="linear" {...props}>
    <path d="M18.25 13.75L10.25 5.75" />
    <path d="M10.25 10.25V5.75H14.75" />
    <path d="M5.75 10.25L13.75 18.25" />
    <path d="M13.75 13.75V18.25H9.25" />
  </IconBase>
);

export const RecallBaseIcon: React.FC<KaironIconProps> = (props) => (
  <IconBase variant="linear" {...props}>
    <path d="M12 17.5V4" />
    <path d="M8.5 7.5L12 4L15.5 7.5" />
    <path d="M9.25 10.15C6.8 10.55 5.25 11.45 5.25 12.5C5.25 13.9 8.25 15 12 15C15.75 15 18.75 13.9 18.75 12.5C18.75 11.45 17.2 10.55 14.75 10.15" />
    <path d="M9 14.75C5.5 15.2 3.25 16.4 3.25 17.85C3.25 19.7 7.15 21 12 21C16.85 21 20.75 19.7 20.75 17.85C20.75 16.4 18.5 15.2 15 14.75" />
  </IconBase>
);

export const RotationIcon: React.FC<KaironIconProps> = (props) => (
  <IconBase variant="linear" {...props}>
    <circle cx="6.25" cy="18.25" r="2.25" />
    <path d="M8.5 18.25C11.75 18.25 12 15.5 12 12C12 8.5 12.25 5.75 15.5 5.75H19.75" />
    <path d="M16.75 3L19.75 5.75L16.75 8.5" />
  </IconBase>
);
