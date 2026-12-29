import { useLayoutEffect, useRef, type MouseEvent, type ReactNode, type SyntheticEvent } from "react";
import { Icon } from "./Icons";
import type { IconName } from "./Icons";

/** Only the native toggle owns disclosure state and keyboard activation. */
export function toggleRowDetails(event: MouseEvent<HTMLElement>) {
  if (!(event.target instanceof Element) || window.getSelection()?.toString() ||
    event.target.closest("a, button, summary, input, select, textarea, label, details, [contenteditable], [data-row-details]")) return;
  event.currentTarget.querySelector<HTMLButtonElement>("button[data-row-toggle]")?.click();
}

/** Keep focus across native dialog teardown, including a switch between brief formats. */
export function useModalDialog(close: () => void, open = true) {
  const ref = useRef<HTMLDialogElement>(null);
  const openerRef = useRef<HTMLElement | null>(null);

  useLayoutEffect(() => {
    const dialog = ref.current;
    if (!open || !dialog) return;
    const active = document.activeElement;
    openerRef.current = active instanceof HTMLElement && active !== document.body && !dialog.contains(active)
      ? active : null;
    dialog.showModal();
    return () => {
      const opener = openerRef.current;
      // On phones the Share popover closes when its action opens a dialog.
      const summary = opener?.closest("details:not([open])")?.querySelector("summary");
      dialog.close();
      summary?.focus({ preventScroll: true });
      requestAnimationFrame(() => {
        // A replacement modal owns focus until it closes.
        if (document.querySelector("dialog[open]")) return;
        const target = summary ?? opener;
        if (target?.isConnected) target.focus({ preventScroll: true });
        if (!target?.isConnected || document.activeElement === document.body || dialog.contains(document.activeElement)) {
          const fallback = document.querySelector<HTMLElement>(".kr-search-trigger") ?? document.getElementById("main-content");
          fallback?.focus({ preventScroll: true });
        }
      });
    };
  }, [open]);

  return {
    ref,
    onCancel(event: SyntheticEvent<HTMLDialogElement>) {
      event.preventDefault();
      close();
    },
    onClick(event: MouseEvent<HTMLDialogElement>) {
      if (event.target !== event.currentTarget) return;
      const { top, bottom, left, right } = event.currentTarget.getBoundingClientRect();
      if (event.clientX < left || event.clientX > right || event.clientY < top || event.clientY > bottom) close();
    },
  };
}

export function time(ms: number | null | undefined): string {
  if (ms == null) return "Not started";
  const seconds = Math.floor(ms / 1000);
  const fraction = ms % 1000;
  return `${Math.floor(seconds / 60)
    .toString()
    .padStart(2, "0")}:${(seconds % 60).toString().padStart(2, "0")}${fraction ? "." + String(fraction).padStart(3, "0") : ""}`;
}

export function words(value: string | null | undefined): string {
  if (value == null) return "Not established";
  return value
    .toLowerCase()
    .replaceAll("_", " ")
    .replace(/^\w/, (character) => character.toUpperCase());
}

export function Badge({
  children,
  tone = "neutral",
  dot = false,
}: {
  children: ReactNode;
  tone?: "neutral" | "positive" | "warning" | "muted" | "accent";
  dot?: boolean;
}) {
  return (
    <span className={`badge badge-${tone}`}>
      {dot && <span className="status-dot" />}
      {children}
    </span>
  );
}

export function Button({
  children,
  onClick,
  disabled,
  variant = "primary",
  icon,
  className = "",
  title,
  type = "button",
}: {
  children: ReactNode;
  onClick?: () => void;
  disabled?: boolean;
  variant?: "primary" | "secondary" | "ghost";
  icon?: IconName;
  className?: string;
  title?: string;
  type?: "button" | "submit";
}) {
  return (
    <button
      type={type}
      className={`button button-${variant} ${className}`}
      onClick={onClick}
      disabled={disabled}
      title={title}
    >
      {children}
      {icon && <Icon name={icon} size={16} />}
    </button>
  );
}

export function EmptyPanel({
  icon,
  title,
  children,
}: {
  icon: IconName;
  title: string;
  children: ReactNode;
}) {
  return (
    <div className="empty-panel">
      <span className="empty-icon">
        <Icon name={icon} size={25} />
      </span>
      <h3>{title}</h3>
      <p>{children}</p>
    </div>
  );
}
