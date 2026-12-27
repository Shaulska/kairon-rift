import { useEffect, useState, type ReactNode } from "react";
import { Icon } from "./Icons";
import type { CatalogView } from "../../contracts/generated/http";

export function useCatalogPortraits(enabled: boolean, onCatalog?: (catalog: CatalogView | null) => void) {
  const [images, setImages] = useState<Record<string, string>>({});
  useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    fetch("/v1/catalog/champions", {
      credentials: "same-origin", signal: controller.signal, cache: "force-cache", redirect: "error",
    })
      .then(res => res.ok ? res.json() as Promise<CatalogView> : null)
      .then(data => {
        if (controller.signal.aborted) return;
        if (!Array.isArray(data?.champions)) {
          onCatalog?.(null);
          return;
        }
        onCatalog?.(data);
        const paths: Record<string, string> = {};
        for (const item of data.champions) {
          if (item.image_url) paths[item.id] = item.image_url;
        }
        setImages(paths);
      })
      .catch(() => { if (!controller.signal.aborted) onCatalog?.(null); });
    return () => controller.abort();
  }, [enabled, onCatalog]);
  return enabled ? images : {};
}
import "./champion.css";

interface PortraitProps {
  name: string;
  imagePath?: string | null;
  fallbackLabel: string;
  compact?: boolean;
}

// Even a malformed catalog response must not turn an observation into an external request.
const localPortraitPath =
  /^\/v1\/catalog\/images\/\d+\.\d+\.\d+\/[a-z]{2}_[A-Z]{2}\/[A-Za-z0-9]+\.png$/;

export function ChampionPortrait({
  name,
  imagePath,
  fallbackLabel,
  compact = false,
}: PortraitProps) {
  const [failedPath, setFailedPath] = useState<string | null>(null);
  const hasImage =
    imagePath && localPortraitPath.test(imagePath) && failedPath !== imagePath;
  const mark =
    /^Champion (\d+)$/.exec(name)?.[1] ??
    name
      .trim()
      .split(/\s+/)
      .slice(0, 2)
      .map((word) => word.charAt(0))
      .join("")
      .toUpperCase();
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
  selected?: boolean;
  restricted?: boolean;
  onPreview?: () => void;
}

export function ChampionCard({
  detail,
  selected,
  restricted,
  onPreview,
  ...portrait
}: ChampionCardProps) {
  const contents = (
    <>
      <ChampionPortrait {...portrait} />
      <span className="champ-card-name">{portrait.name}</span>
      {restricted && <span className="champ-card-lock"><Icon name="lock" size={15} /></span>}
      {restricted === undefined && <span className="champ-card-detail">{detail}</span>}
    </>
  );
  if (!onPreview) return <div className="champ-card">{contents}</div>;
  return (
    <button
      type="button"
      className="champ-card"
      aria-label={`Preview ${portrait.name}, ${detail}`}
      aria-pressed={Boolean(selected)}
      title={portrait.name + " · " + detail}
      data-restricted={Boolean(restricted)}
      onClick={onPreview}
    >
      {contents}
    </button>
  );
}
