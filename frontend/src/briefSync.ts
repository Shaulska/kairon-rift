// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { writeStorage } from "./storage";

export type BriefSyncEventType = "BRIEF_REVOKED" | "BRIEF_ISSUED";

export interface BriefSyncEvent {
  type: BriefSyncEventType;
  workspaceId: string;
  mapNo: number;
  briefVersion: number | null;
  ts: number;
}

const CHANNEL_NAME = "kairon-rift-brief-sync-v1";
const STORAGE_EVENT_KEY = "kairon-rift.brief-event.v1";

function isBriefSyncEvent(value: unknown): value is BriefSyncEvent {
  if (!value || typeof value !== "object") return false;
  const candidate = value as Record<string, unknown>;
  return (
    (candidate.type === "BRIEF_REVOKED" || candidate.type === "BRIEF_ISSUED") &&
    typeof candidate.workspaceId === "string" &&
    typeof candidate.mapNo === "number" &&
    (candidate.briefVersion === null || typeof candidate.briefVersion === "number") &&
    typeof candidate.ts === "number"
  );
}

export function emitBriefEvent(
  event: Omit<BriefSyncEvent, "ts"> & { ts?: number },
): void {
  const payload: BriefSyncEvent = {
    type: event.type,
    workspaceId: event.workspaceId,
    mapNo: event.mapNo,
    briefVersion: event.briefVersion,
    ts: event.ts ?? Date.now(),
  };

  try {
    if (typeof BroadcastChannel !== "undefined") {
      const channel = new BroadcastChannel(CHANNEL_NAME);
      channel.postMessage(payload);
      channel.close();
    }
  } catch {
    // Fall back to storage events when BroadcastChannel is unavailable.
  }

  // Always emit the storage event fallback with a unique timestamp so tabs in contexts
  // without BroadcastChannel still receive immediate invalidation.
  writeStorage("localStorage", STORAGE_EVENT_KEY, JSON.stringify(payload));
}

export function subscribeBriefEvents(
  handler: (event: BriefSyncEvent) => void,
): () => void {
  let lastSeenKey = "";
  const dispatch = (raw: unknown) => {
    if (!isBriefSyncEvent(raw)) return;
    const dedupeKey = `${raw.type}:${raw.workspaceId}:${raw.mapNo}:${raw.briefVersion ?? "null"}:${raw.ts}`;
    if (dedupeKey === lastSeenKey) return;
    lastSeenKey = dedupeKey;
    handler(raw);
  };

  let channel: BroadcastChannel | null = null;
  try {
    if (typeof BroadcastChannel !== "undefined") {
      channel = new BroadcastChannel(CHANNEL_NAME);
      channel.onmessage = (message: MessageEvent) => dispatch(message.data);
    }
  } catch {
    channel = null;
  }

  const onStorage = (event: StorageEvent) => {
    if (event.key !== STORAGE_EVENT_KEY || !event.newValue) return;
    try {
      dispatch(JSON.parse(event.newValue));
    } catch {
      // Ignore malformed cross-tab payloads.
    }
  };

  window.addEventListener("storage", onStorage);
  return () => {
    window.removeEventListener("storage", onStorage);
    try {
      channel?.close();
    } catch {
      // Ignore channel close failures during teardown.
    }
  };
}
