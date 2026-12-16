import type React from "react";
import type { KaironIconProps } from "./types";

interface IconBaseProps extends KaironIconProps {
  /** linear = 1.75px monoline stroke; solid = currentColor fill; hairline = 0.6px contour/duotone stroke (default). */
  variant?: "linear" | "solid" | "hairline";
  children: React.ReactNode;
}

export const IconBase: React.FC<IconBaseProps> = ({
  size = 24,
  strokeWidth,
  title,
  variant = "hairline",
  className,
  style,
  children,
  ...rest
}) => {
  const isSolid = variant === "solid";
  const resolvedStrokeWidth = isSolid
    ? undefined
    : (strokeWidth ?? (variant === "linear" ? 1.75 : 0.6));

  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill={isSolid ? "currentColor" : "none"}
      stroke={isSolid ? "none" : "currentColor"}
      strokeWidth={resolvedStrokeWidth}
      strokeLinecap={isSolid ? undefined : "round"}
      strokeLinejoin={isSolid ? undefined : "round"}
      role={title ? "img" : undefined}
      aria-label={title || undefined}
      aria-hidden={title ? undefined : true}
      className={className}
      style={{ display: "inline-block", flexShrink: 0, ...style }}
      {...rest}
    >
      {title ? <title>{title}</title> : null}
      {children}
    </svg>
  );
};
