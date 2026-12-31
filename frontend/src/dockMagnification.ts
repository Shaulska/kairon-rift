// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import type { MouseEvent } from "react";

function dock(selector: string, vertical = false, anchor?: string) {
  return {
    onMouseMove({ currentTarget, clientX, clientY }: MouseEvent<HTMLElement>) {
      if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
      const targets = Array.from(currentTarget.querySelectorAll<HTMLElement>(selector), element => {
        const target = anchor ? element.querySelector(anchor) : element;
        const box = (target ?? element).getBoundingClientRect();
        const x = vertical ? 0 : clientX - box.left - box.width / 2;
        const y = clientY - box.top - box.height / 2;
        return { element, proximity: target?.matches(":disabled, [aria-disabled=true]") ? 0 : Math.max(0, 1 - Math.hypot(x, y) / 88) };
      });
      for (const { element, proximity } of targets) {
        element.style.setProperty("--kr-dock-proximity", proximity.toFixed(3));
      }
    },
    onMouseLeave({ currentTarget }: MouseEvent<HTMLElement>) {
      currentTarget.querySelectorAll<HTMLElement>(selector).forEach(element =>
        element.style.removeProperty("--kr-dock-proximity"));
    },
  };
}

export const sidebarDock = dock(".kr-rail-collapse, .kr-contour-btn, .kr-switch-series-btn", true);
export const roleDock = dock(":scope > button");
export const slotDock = dock(".forge-slot-header:has(.forge-slot-empty-row)", false, "button");
