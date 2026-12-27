// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import type { CatalogChampion } from "../../contracts/generated/http";
import { kbApi } from "./api";
import { ChampionPortrait } from "./Champion";

const Catalog = createContext<ReadonlyMap<string, CatalogChampion>>(new Map());
const key = (value: string) => value.normalize("NFKD").toLowerCase().replace(/[^a-z0-9]/g, "");

// Archive rows carry display names. Practice imports can carry Riot IDs instead.
export function ScoutingCatalog({ children }: { children: ReactNode }) {
  const [art, setArt] = useState(() => new Map<string, CatalogChampion>());
  useEffect(() => {
    const controller = new AbortController();
    kbApi.catalog(controller.signal).then(data => {
      if (controller.signal.aborted) return;
      const index = new Map<string, CatalogChampion>();
      for (const item of data.champions) {
        for (const alias of [item.id, item.name, String(item.key)]) index.set(key(alias), item);
      }
      setArt(index);
    }).catch(() => { /* Keep the original names when the local catalog is unavailable. */ });
    return () => controller.abort();
  }, []);
  return <Catalog.Provider value={art}>{children}</Catalog.Provider>;
}

export function ScoutingPortrait({ champion, inSummary = false }: { champion: string; inSummary?: boolean }) {
  const item = useContext(Catalog).get(key(champion));
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  useEffect(() => {
    if (!anchor) return;
    const hide = () => setAnchor(null);
    const dismiss = (event: KeyboardEvent) => { if (event.key === "Escape") hide(); };
    const outside = (event: Event) => { if (!anchor.contains(event.target as Node)) hide(); };
    document.addEventListener("keydown", dismiss);
    document.addEventListener("pointerdown", outside, true);
    document.addEventListener("pointerover", outside, true);
    document.addEventListener("scroll", hide, true);
    window.addEventListener("resize", hide);
    return () => {
      document.removeEventListener("keydown", dismiss);
      document.removeEventListener("pointerdown", outside, true);
      document.removeEventListener("pointerover", outside, true);
      document.removeEventListener("scroll", hide, true);
      window.removeEventListener("resize", hide);
    };
  }, [anchor]);

  if (!item?.image_url) return <span className="scout-fallback">{champion}</span>;
  const place = (tip: HTMLSpanElement | null) => {
    if (!tip || !anchor) return;
    const box = anchor.getBoundingClientRect();
    const half = tip.offsetWidth / 2;
    const center = Math.min(window.innerWidth - half - 6, Math.max(half + 6, box.left + box.width / 2));
    tip.style.left = center + "px";
    tip.style.top = (box.top > tip.offsetHeight + 10 ? box.top - tip.offsetHeight - 6 : box.bottom + 6) + "px";
  };
  return <span className="scout-portrait" role="img" aria-label={item.name} tabIndex={inSummary ? undefined : 0}
    onPointerEnter={e => setAnchor(e.currentTarget)}
    onPointerLeave={e => { if (e.pointerType !== "touch") setAnchor(null); }}
    onFocus={e => setAnchor(e.currentTarget)} onBlur={() => setAnchor(null)}>
    <span aria-hidden="true">
      <ChampionPortrait compact name={item.name} imagePath={item.image_url} fallbackLabel={item.name} />
      <span className="scout-fallback">{item.name}</span>
    </span>
    {anchor && createPortal(
      <span ref={place} role="tooltip" className="scout-tooltip">{item.name}</span>, document.body)}
  </span>;
}
