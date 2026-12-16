import type React from 'react';
import { IconBase } from './IconBase';
import type { KaironIconProps } from './types';

export const RoleTopIcon: React.FC<KaironIconProps> = (props) => (
  <IconBase variant="solid" {...props}>
    <path d="M3 3H19L15.75 6.25H6.25V15.75L3 19V3Z" />
    <rect x="9.5" y="9.5" width="5" height="5" fillOpacity={0.3} />
    <path d="M21 21H5L8.25 17.75H17.75V8.25L21 5V21Z" fillOpacity={0.3} />
  </IconBase>
);

export const RoleJungleIcon: React.FC<KaironIconProps> = (props) => (
  <IconBase variant="solid" {...props}>
    <path d="M6.2 2.8C9.8 6.4 13.6 13.4 11.6 21.2L5.6 15.6C5.5 13.2 4.6 10.6 3.2 8.2C5.4 9.5 7.4 11.1 8.8 13.1C9.2 9.4 7.9 5.9 6.2 2.8Z" />
    <path d="M18.2 2.8C15.9 6.2 14.7 9.9 14.1 13.8C13.4 12.1 12.7 10.6 12.1 9.5C13.8 6.7 15.8 4.4 18.2 2.8Z" />
    <path d="M20.8 8.2C18.8 10.5 17.5 13.2 17.1 15.9L14.2 18.8C14.1 14.2 16.5 10.3 20.8 8.2Z" />
  </IconBase>
);

export const RoleMidIcon: React.FC<KaironIconProps> = (props) => (
  <IconBase variant="solid" {...props}>
    <path d="M3 16.5L16.5 3H21V7.5L7.5 21H3V16.5Z" />
    <path d="M3 3H13.5L10.25 6.25H6.25V10.25L3 13.5V3Z" fillOpacity={0.3} />
    <path d="M21 21H10.5L13.75 17.75H17.75V13.75L21 10.5V21Z" fillOpacity={0.3} />
  </IconBase>
);

export const RoleBotIcon: React.FC<KaironIconProps> = (props) => (
  <IconBase variant="solid" {...props}>
    <path d="M21 21H5L8.25 17.75H17.75V8.25L21 5V21Z" />
    <rect x="9.5" y="9.5" width="5" height="5" fillOpacity={0.3} />
    <path d="M3 3H19L15.75 6.25H6.25V15.75L3 19V3Z" fillOpacity={0.3} />
  </IconBase>
);

export const RoleSupportIcon: React.FC<KaironIconProps> = (props) => (
  <IconBase variant="solid" {...props}>
    <path d="M9.6 4.2H14.4C15.1 4.2 15.6 4.9 15.2 5.5L12.6 8.8C12.3 9.2 11.7 9.2 11.4 8.8L8.8 5.5C8.4 4.9 8.9 4.2 9.6 4.2Z" />
    <path d="M2.6 8.3C2.2 8.3 2 8.7 2.2 9.1C3.2 10.9 5.1 11.9 7.3 12C6.7 12.6 6 13.1 5.2 13.4C4.9 13.5 4.9 14 5.2 14.2C6.3 14.9 7.6 15.2 8.8 15.1C9.2 15 9.5 14.7 9.6 14.3L10.3 11C10.4 10.6 10.2 10.2 9.9 9.9L8.4 8.6C8.1 8.4 7.7 8.3 7.3 8.3H2.6Z" />
    <path d="M21.4 8.3C21.8 8.3 22 8.7 21.8 9.1C20.8 10.9 18.9 11.9 16.7 12C17.3 12.6 18 13.1 18.8 13.4C19.1 13.5 19.1 14 18.8 14.2C17.7 14.9 16.4 15.2 15.2 15.1C14.8 15 14.5 14.7 14.4 14.3L13.7 11C13.6 10.6 13.8 10.2 14.1 9.9L15.6 8.6C15.9 8.4 16.3 8.3 16.7 8.3H21.4Z" />
    <path d="M11.3 11.2H12.7C13 11.2 13.3 11.4 13.4 11.8L14.8 18.4C14.9 18.8 14.7 19.2 14.4 19.4L12.5 20.6C12.2 20.8 11.8 20.8 11.5 20.6L9.6 19.4C9.3 19.2 9.1 18.8 9.2 18.4L10.6 11.8C10.7 11.4 11 11.2 11.3 11.2Z" />
  </IconBase>
);
