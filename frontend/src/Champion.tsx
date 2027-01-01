import { useEffect, useId, useState, type ReactNode } from "react";
import { Icon } from "./Icons";
import type { CatalogView, ChampionView, WorkspaceSnapshot } from "../../contracts/generated/http";
import "./champion.css";

// The local catalog is cosmetic. Share a single request across sibling views,
// but allow a later mount to retry a missing or unavailable edition.
type Lookup = { catalog: CatalogView | null; images: Record<string, string>; names: Record<string, string> };
const empty: Lookup = { catalog: null, images: {}, names: {} };
let catalogRequest: Promise<Lookup> | undefined;

function loadCatalog() {
  return catalogRequest ??= fetch("/v1/catalog/champions", {
    credentials: "same-origin", cache: "force-cache", redirect: "error",
  }).then(async response => {
    const catalog: CatalogView | null = response.ok ? await response.json() : null;
    if (!catalog?.champions?.length) throw new Error("Catalog unavailable");
    const images: Record<string, string> = Object.create(null);
    const names: Record<string, string> = Object.create(null);
    for (const item of catalog.champions) {
      names[item.id] = item.name;
      if (item.image_url && localPortraitPath.test(item.image_url)) images[item.id] = item.image_url;
    }
    return { catalog, images, names };
  }).catch(() => {
    catalogRequest = undefined;
    return empty;
  });
}

export function useCatalogLookup(enabled: boolean, onCatalog?: (catalog: CatalogView | null) => void) {
  const [lookup, setLookup] = useState(empty);
  useEffect(() => {
    if (!enabled) return;
    let active = true;
    loadCatalog().then(data => {
      if (!active) return;
      setLookup(data);
      onCatalog?.(data.catalog);
    });
    return () => { active = false; };
  }, [enabled, onCatalog]);
  return enabled ? lookup : empty;
}

export function useCatalogPortraits(enabled: boolean, onCatalog?: (catalog: CatalogView | null) => void) {
  return useCatalogLookup(enabled, onCatalog).images;
}

export function humanizeChampionText(text: string, pool: ChampionView[], catalogNames: Record<string, string> = {}) {
  return text.replace(/\b[A-Za-z][A-Za-z0-9]*\b/g, (id, offset) => {
    if (/^C\d+$/.test(id)) return id;
    const name = Object.hasOwn(catalogNames, id) ? catalogNames[id] : pool.find(c => c.champion_id === id)?.name;
    // Some Riot IDs are also the opening word of the complete name.
    return name && !text.startsWith(name, offset) ? name : id;
  });
}

export function useChampionDisplay(state: WorkspaceSnapshot, enabled = true) {
  const { images, names } = useCatalogLookup(enabled && !state.synthetic);
  const pool = state.draft.pool;
  const name = (id: string) => Object.hasOwn(names, id) ? names[id] : pool.find(c => c.champion_id === id)?.name ?? id;
  const text = (value: string) => humanizeChampionText(value, pool, names);
  const chip = (id: string, size: "xs" | "sm" = "xs") =>
    <ChampionChip key={id} name={name(id)} imagePath={images[id]} size={size}
      fallbackLabel={state.synthetic ? "Fictional champion" : undefined} />;
  const chips = (ids: string[]) => <span className="champ-row">{ids.map(id => chip(id))}</span>;
  return { name, text, images, chip, chips };
}

// A comparison can include hundreds of picks in closed evidence panels.
export function ChampionDetails({ summary, children, className }: {
  summary: string;
  children: () => ReactNode;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  return <details className={className} onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>{summary}</summary>
    {open && children()}
  </details>;
}

interface PortraitProps {
  name: string;
  imagePath?: string | null;
  fallbackLabel: string;
  compact?: boolean;
}

// Even a malformed catalog response must not turn an observation into an external request.
export const localPortraitPath =
  /^\/v1\/catalog\/images\/\d+\.\d+\.\d+\/[a-z]{2}_[A-Z]{2}\/[A-Za-z0-9]+\.png$/;

export function championMonogram(name: string) {
  return /^(?:Champion |C)(\d+)$/.exec(name)?.[1] ??
    name
      .trim()
      .split(/\s+/)
      .slice(0, 2)
      .map((word) => word.charAt(0))
      .join("")
      .toUpperCase();
}

export function ChampionPortrait({
  name,
  imagePath,
  fallbackLabel,
  compact = false,
}: PortraitProps) {
  const [failedPath, setFailedPath] = useState<string | null>(null);
  const hasImage =
    imagePath && localPortraitPath.test(imagePath) && failedPath !== imagePath;
  const mark = championMonogram(name);
  return (
    <span
      className={`champ-portrait${compact ? " champ-portrait-compact" : ""}`}
      role="img"
      aria-label={hasImage ? `${name} portrait` : `${name}. ${fallbackLabel}`}
      title={hasImage ? name : fallbackLabel}
    >
      {hasImage ? (
        <img
          src={imagePath}
          alt=""
          loading="lazy"
          decoding="async"
          onError={() => setFailedPath(imagePath)}
        />
      ) : (
        <>
          <span className="champ-monogram" aria-hidden="true">
            {mark || "?"}
          </span>
          {!compact && <small aria-hidden="true">{fallbackLabel}</small>}
        </>
      )}
    </span>
  );
}

interface ChipProps {
  name: string;
  imagePath?: string | null;
  fallbackLabel?: string;
  size?: "xs" | "sm";
  strikethrough?: boolean;
  highlighted?: boolean;
  sublabel?: ReactNode;
}

export function ChampionChip({
  name, imagePath, fallbackLabel = "Portrait unavailable", size = "xs",
  strikethrough, highlighted, sublabel,
}: ChipProps) {
  return <span className="champ-chip" data-size={size} data-highlighted={highlighted}>
    <span>{strikethrough ? <s>{name}</s> : name}{sublabel && <small> {sublabel}</small>}</span>
    <span aria-hidden="true">
      <ChampionPortrait compact name={name} imagePath={imagePath} fallbackLabel={fallbackLabel} />
    </span>
  </span>;
}

interface DraftSlotProps extends Omit<PortraitProps, "name" | "fallbackLabel"> {
  current?: boolean;
  name?: string;
  label: ReactNode;
  fallbackLabel?: string;
}

export function DraftSlot({
  current,
  name,
  label,
  imagePath,
  fallbackLabel = "Fictional champion",
  compact,
}: DraftSlotProps) {
  return (
    <span
      aria-current={current ? "step" : undefined}
      className={`champ-slot${compact ? " champ-slot-compact" : ""}${name ? "" : " champ-slot-open"}`}
    >
      {name ? (
        <ChampionPortrait
          name={name}
          imagePath={imagePath}
          fallbackLabel={fallbackLabel}
          compact
        />
      ) : (
        <span className="champ-slot-vacancy" aria-hidden="true">
          —
        </span>
      )}
      <span className="champ-slot-copy">
        <small>{label}</small>
        <strong>{name ?? "Open"}</strong>
      </span>
    </span>
  );
}

interface ChampionCardProps extends PortraitProps {
  detail: string;
  showDetail?: boolean;
  meta?: string;
  description?: string;
  selected?: boolean;
  restricted?: boolean;
  onPreview?: () => void;
}

export function ChampionCard({
  detail,
  meta,
  description,
  selected,
  restricted,
  showDetail = restricted === undefined,
  onPreview,
  ...portrait
}: ChampionCardProps) {
  const descriptionId = useId();
  const contents = (
    <>
      <ChampionPortrait {...portrait} />
      <span className="champ-card-name">{portrait.name}</span>
      {meta && <span className="champ-card-meta">{meta}</span>}
      {description && <span id={descriptionId} className="sr-only">{description}</span>}
      {restricted && <span className="champ-card-lock"><Icon name="lock" size={15} /></span>}
      {showDetail && <span className="champ-card-detail">{detail}</span>}
    </>
  );
  if (!onPreview) return <div className="champ-card">{contents}</div>;
  return (
    <button
      type="button"
      className="champ-card"
      aria-label={`Preview ${portrait.name}, ${detail}`}
      aria-describedby={description ? descriptionId : undefined}
      aria-pressed={Boolean(selected)}
      title={[portrait.name, detail, description].filter(Boolean).join(" · ")}
      data-restricted={Boolean(restricted)}
      onClick={onPreview}
    >
      {contents}
    </button>
  );
}
