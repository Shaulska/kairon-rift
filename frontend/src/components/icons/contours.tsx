import type React from 'react';
import { IconBase } from './IconBase';
import type { KaironIconProps } from './types';

/** 01/18 · contour-intel — Meta & Intel — tactical radar contour */
export const ContourIntelIcon: React.FC<KaironIconProps> = ({ duotone = false, ...props }) => (
  <IconBase {...props}>
    {duotone && (
      <>
      <path d="M12 12V3a9 9 0 0 1 9 9Z" fill="currentColor" fillOpacity="0.10" stroke="none" />
      </>
    )}
    <circle cx="12" cy="12" r="9" />
    <path d="M16.5 12a4.5 4.5 0 1 1-4.5-4.5" />
    <path d="M12 12l6.36-6.36" />
    <circle cx="12" cy="12" r="1.2" fill="currentColor" stroke="none" />
  </IconBase>
);

/** 02/18 · contour-draft — Draft & Playbooks — tactical faceted draft cards */
export const ContourDraftIcon: React.FC<KaironIconProps> = ({ duotone = false, ...props }) => (
  <IconBase {...props}>
    {duotone && (
      <>
      <path d="M9.1 3.8H14.9L16.35 5.25V18.75L14.9 20.2H9.1L7.65 18.75V5.25Z" fill="currentColor" fillOpacity="0.10" stroke="none" />
      </>
    )}
    <path d="M9.1 3.8H14.9L16.35 5.25V18.75L14.9 20.2H9.1L7.65 18.75V5.25Z" />
    <path d="M7.65 5.99L3.17 7.98L2.69 9.24L7.13 19.19L8.38 19.68L8.52 19.62" />
    <path d="M16.35 5.99L20.83 7.98L21.31 9.24L16.87 19.19L15.62 19.68L15.48 19.62" />
    <path d="M12 8.6L14.3 12L12 15.4L9.7 12Z" />
  </IconBase>
);

/** 03/18 · contour-series — Match Series — tactical faceted championship cup */
export const ContourSeriesIcon: React.FC<KaironIconProps> = ({ duotone = false, ...props }) => (
  <IconBase {...props}>
    {duotone && (
      <>
      <path d="M6.75 4h10.5l-1.1 6.6L12 14.2 7.85 10.6 6.75 4Z" fill="currentColor" fillOpacity="0.10" stroke="none" />
      </>
    )}
    <path d="M6.75 4h10.5l-1.1 6.6L12 14.2 7.85 10.6 6.75 4Z" />
    <path d="M7.1 6.2H4.25l.8 3.6 2.8 1" />
    <path d="M16.9 6.2h2.85l-.8 3.6-2.8 1" />
    <path d="M12 14.2v3.3" />
    <path d="M8.25 20h7.5l-.95-2.5H9.2L8.25 20Z" />
  </IconBase>
);

/** 04/18 · contour-lab — Lab & Verification — tactical flask with verification pulse */
export const ContourLabIcon: React.FC<KaironIconProps> = ({ duotone = false, ...props }) => (
  <IconBase {...props}>
    {duotone && (
      <>
      <path d="M6.8 14.8h10.4l2.2 2.7a2.1 2.1 0 0 1-1.85 3H6.45a2.1 2.1 0 0 1-1.85-3Z" fill="currentColor" fillOpacity="0.10" stroke="none" />
      </>
    )}
    <path d="M9 3.5h6" />
    <path d="M10 3.5v4.6L4.6 17.5A2.1 2.1 0 0 0 6.45 20.5h11.1a2.1 2.1 0 0 0 1.85-3L14 8.1V3.5" />
    <path d="M7.2 14.8h2.3l1.2-2.4 2.1 4 1.3-1.6h2.7" />
  </IconBase>
);
