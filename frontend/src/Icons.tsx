import type { CSSProperties } from "react";

export type IconName =
  | "grid"
  | "draft"
  | "plan"
  | "replay"
  | "review"
  | "arrow"
  | "check"
  | "chevron"
  | "clock"
  | "refresh"
  | "shield"
  | "info"
  | "close"
  | "pause"
  | "play"
  | "rewind"
  | "eye"
  | "spark"
  | "lock"
  | "branch"
  | "external";

const paths: Record<IconName, string> = {
  grid: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  draft: "M5 3h10l4 4v14H5z M15 3v5h4 M8 12h8 M8 16h5",
  plan: "M4 5h8 M4 12h12 M4 19h16 M16 3l4 2-4 2 M20 10v4 M20 17v4",
  replay: "M9 5l11 7-11 7z M4 5v14",
  review: "M4 3h16v18H4z M8 7h8 M8 11h8 M8 15l2 2 5-5",
  arrow: "M4 12h16 M14 6l6 6-6 6",
  check: "M5 12l4 4L19 6",
  chevron: "M9 5l7 7-7 7",
  clock: "M12 8v5l3 2 M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0",
  refresh:
    "M20 8a9 9 0 0 0-15-3L2 8 M2 3v5h5 M4 16a9 9 0 0 0 15 3l3-3 M22 21v-5h-5",
  shield: "M12 3l8 3v6c0 5-8 9-8 9s-8-4-8-9V6z M8 12l3 3 5-6",
  info: "M12 11v6 M12 7h.01 M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0",
  close: "M6 6l12 12 M18 6L6 18",
  pause: "M8 5v14 M16 5v14",
  play: "M7 4l14 8-14 8z",
  rewind: "M11 5L2 12l9 7z M22 5l-9 7 9 7z",
  eye: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12 M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0",
  spark: "M12 2l2.7 7.3L22 12l-7.3 2.7L12 22l-2.7-7.3L2 12l7.3-2.7z",
  lock: "M5 10h14v11H5z M8 10V6a4 4 0 0 1 8 0v4 M12 14v3",
  branch:
    "M6 3v12a5 5 0 0 0 10 0V9 M3 3a3 3 0 1 0 6 0 M13 6a3 3 0 1 0 6 0 M3 21h6",
  external: "M14 3h7v7 M21 3l-11 11 M10 3H3v18h18v-7",
};

export function Icon({
  name,
  size = 18,
  className,
  style,
}: {
  name: IconName;
  size?: number;
  className?: string;
  style?: CSSProperties;
}) {
  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.65"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      style={style}
    >
      <path d={paths[name]} />
    </svg>
  );
}

export function OracleMark({ size = 34 }: { size?: number }) {
  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 40 40"
      fill="none"
    >
      <path
        d="M20 2 37 20 20 38 3 20 20 2Z"
        stroke="currentColor"
        strokeWidth="1.5"
      />
      <path
        d="m20 9 10 11-10 11L10 20 20 9Z"
        stroke="currentColor"
        strokeWidth="1.5"
      />
      <path
        d="M20 2v7M37 20h-7M20 38v-7M3 20h7"
        stroke="currentColor"
        strokeWidth="1.5"
      />
      <circle cx="20" cy="20" r="3" fill="currentColor" />
    </svg>
  );
}
