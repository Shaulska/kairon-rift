// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import type {
  SoloqSignalsResponse, ScrimListResponse, ScrimImportRequest, ScrimCsvImportRequest, ScrimCsvImportResponse, ScrimDeleteResponse, ScrimMetadata,
  DraftForgeEvaluateRequest, DraftForgeEvaluateResponse, RosterComfortOverrideRequest,
  RosterComfortOverrides, RosterComfortOverrideView,
  ChampionKitResponse, CatalogPatchDiffResponse, TacticalRulesetResponse,
  BriefProjectionRequest, BriefProjectionResponse, ClashPoolEvaluateRequest, CopilotClashContext, CopilotChatRequest, CopilotChatResponse, CopilotStatusResponse, CopilotTestRequest,
  CopilotTestResponse, CopilotTranscribeRequest, CopilotTranscribeResponse,
  CatalogView, KbStatusResponse, KbChampionsResponse, KbChampionRelationsResponse, KbMatchupsResponse,
  BlueprintListResponse, PlaybookBlueprintView, SendToWorkspaceResponse, EmailRegisterRequest,
  H06PacketsResponse, H06Submission, H06ValidationResponse, OpsHealthResponse,
  ResearchComparison, ResearchPrefixRequest, ResearchWorkspaceRequest,
  AuthStatusResponse, PatchRegimesResponse, ResearchRunsResponse, WorkspaceExportRequest, WorkspaceExportResponse,
  HostedEndSessionRequest, HostedOkResponse, HostedRecoverRequest, HostedRedeemTicketRequest, HostedSessionsResponse,
  StartTimedReplay, ControlTimedReplay, TimedReplayView, PatchLookup,
  ScoutingTeamsResponse, ScoutingProfileResponse, DraftRangeResponse,
  PlanMonitorResponse, MonitorWindowDetailResponse,
  AgentAskRequest, AgentAnswerResponse,
  ManualSeriesSetup, DualBriefExportResponse,
  PatchMapLineupRequest, MapNoteRequest, RoleTaskRequest, RecordMapResultRequest,
} from "../../contracts/generated/http";
import type { WorkspaceSnapshot } from "./types";

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly code: string,
    public readonly status: number,
    public readonly recoveryHint: string | null = null,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

// A read may succeed on the server after another session has advanced the replay.
// Treat the mismatch like a rejected command before using any part of the response.
export function requireCurrentContext(expected: string, received: string) {
  if (received !== expected) {
    throw new ApiError("The server returned a different workspace revision.", "SNAPSHOT_MISMATCH", 409);
  }
}

export function isWorkspaceError(error: unknown): error is ApiError {
  return error instanceof ApiError && (
    error.status === 401 || error.status === 409 ||
    (error.status === 403 && error.code === "FORBIDDEN_TEAM")
  );
}

// Keep a reference only while the current Clash evaluation is mounted.
// The panel aborts its signal when the roster changes or the view unmounts.
let clashEvaluation: { body: ClashPoolEvaluateRequest; signal: AbortSignal } | undefined;

export function currentClashPool(): CopilotClashContext | undefined {
  if (!clashEvaluation || clashEvaluation.signal.aborted) return;
  const { format, roster, planned_bans, enemy_target_bans } = clashEvaluation.body;
  if (!format || !roster.some(row => row.champions.length)) return;
  const roles = roster.map(({ role, champions }) => ({
    role, champions: champions.map(({ champion_id, tier }) => ({ champion_id, tier })),
  })) as CopilotClashContext["roles"];
  return { format, roles, planned_bans, enemy_target_bans };
}

function isLoopbackHost() {
  return ["localhost", "127.0.0.1", "[::1]", "::1"].includes(window.location.hostname);
}

export async function requestData(
  path: string,
  body?: Record<string, unknown>,
  signal?: AbortSignal,
  headers?: Record<string, string>,
  method = body ? "POST" : "GET",
) {
  const controller = new AbortController();
  const copilot = path.startsWith("/v1/copilot/");
  const timeout = window.setTimeout(() => controller.abort(), copilot ? 30000 : 20000);
  try {
    const response = await fetch(path, {
      method,
      headers: { "Content-Type": "application/json", ...headers },
      body: body ? JSON.stringify(body) : undefined,
      credentials: "same-origin",
      redirect: copilot ? "error" : "follow",
      signal: signal
        ? AbortSignal.any([signal, controller.signal])
        : controller.signal,
      cache: "no-store",
    });
    const data = await response.json().catch(() => null);
    if (!response.ok) {
      if (path === "/v1/copilot/test" && !data?.error && data?.ok === false && data.failure_code) {
        throw new ApiError(data.detail, data.failure_code, response.status);
      }
      throw new ApiError(
        data?.error?.message ??
          `The server could not complete this request (${response.status}).`,
        data?.error?.code ?? "HTTP_ERROR",
        response.status,
        data?.error?.recovery_hint ?? null,
      );
    }
    if (path === "/v1/clash/pool-evaluate" && body && signal && !signal.aborted) {
      clashEvaluation = { body: body as unknown as ClashPoolEvaluateRequest, signal };
      signal.addEventListener("abort", () => {
        if (clashEvaluation?.signal === signal) clashEvaluation = undefined;
      }, { once: true });
    }
    return data;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError(
      isLoopbackHost()
        ? "The local backend is unavailable. Start the API, then refresh this workspace."
        : "Unable to reach Kairon Rift right now. Check your connection and try again.",
      "CONNECTION_FAILED",
      0,
    );
  } finally {
    window.clearTimeout(timeout);
  }
}

async function request(
  path: string,
  body?: Record<string, unknown>,
  signal?: AbortSignal,
  method?: string,
): Promise<WorkspaceSnapshot> {
  const data = await requestData(path, body, signal, undefined, method);
  if (
    !data ||
    typeof data.synthetic !== "boolean" ||
    typeof data.workspace_id !== "string" ||
    !data.context_ref
  ) {
    throw new ApiError(
      "The server returned an incompatible workspace. Refresh after checking the backend version.",
      "INVALID_RESPONSE",
      0,
    );
  }
  return data as WorkspaceSnapshot;
}

function commandBody(
  state: WorkspaceSnapshot,
  fields: Record<string, unknown>,
) {
  return {
    schema_version: "1.0",
    workspace_id: state.workspace_id,
    context_ref: state.context_ref,
    expected_state_version: state.context.state_version,
    idempotency_key: crypto.randomUUID(),
    ...fields,
  };
}

export type DemoGateStatus = {
  demo_auth_enabled: boolean;
  unlocked: boolean;
  read_only_demo: boolean;
  rate_limit_enabled: boolean;
};

export type DemoUnlockPayload =
  | { token: string }
  | { username: string; password: string };

export const demoApi = {
  status: (signal?: AbortSignal): Promise<DemoGateStatus> =>
    requestData("/v1/demo/status", undefined, signal),
  unlock: (body: DemoUnlockPayload): Promise<DemoGateStatus> =>
    requestData("/v1/demo/unlock", body),
  lock: (): Promise<DemoGateStatus> =>
    requestData("/v1/demo/lock", {}),
};

export const authApi = {
  me: (signal?: AbortSignal): Promise<AuthStatusResponse> =>
    requestData("/v1/auth/me", undefined, signal),
  signIn: (token: string): Promise<AuthStatusResponse> =>
    requestData("/v1/auth/session", { token }),
  email: (action: "login" | "register", body: EmailRegisterRequest): Promise<AuthStatusResponse> =>
    requestData("/v1/auth/" + action, { ...body }),
  acceptInvite: (body: HostedRedeemTicketRequest): Promise<AuthStatusResponse> =>
    requestData("/v1/auth/accept", { ...body }),
  requestRecover: (body: HostedRecoverRequest): Promise<HostedOkResponse> =>
    requestData("/v1/auth/recover", { ...body }),
  resetPassword: (body: HostedRedeemTicketRequest): Promise<AuthStatusResponse> =>
    requestData("/v1/auth/reset", { ...body }),
  listSessions: (signal?: AbortSignal): Promise<HostedSessionsResponse> =>
    requestData("/v1/auth/sessions", undefined, signal),
  endSession: (body: HostedEndSessionRequest): Promise<HostedOkResponse> =>
    requestData("/v1/auth/end", { ...body }),
  switchTeam: (team_id: string | null): Promise<AuthStatusResponse> =>
    requestData("/v1/auth/team-switch", { team_id }),
  signOut: (): Promise<AuthStatusResponse> =>
    requestData("/v1/auth/logout", {}),
};

const booksPath = "/v1/playbooks/blueprints";
export function actorHeaders(auth: AuthStatusResponse) {
  return {
    "X-Playbook-Actor": auth.principal?.actor_id ?? "",
    "X-Playbook-Team": auth.principal?.team_id ?? "",
  };
}

export const copilotStorage = "kairon.copilot.tab";

export function copilotApi(auth: AuthStatusResponse) {
  function headers(key?: string) {
    if (key && location.protocol !== "https:") {
      throw new ApiError("Open Kairon Rift over HTTPS to use a key.", "TLS_REQUIRED", 400);
    }
    return { ...actorHeaders(auth), ...(key ? { "X-Kairon-LLM-Key": key } : {}) };
  }
  return {
    status: (signal: AbortSignal): Promise<CopilotStatusResponse> =>
      requestData("/v1/copilot/status", undefined, signal, headers()),
    test: (body: CopilotTestRequest, key: string, signal: AbortSignal): Promise<CopilotTestResponse> =>
      requestData("/v1/copilot/test", { ...body }, signal, headers(key)),
    chat: (body: CopilotChatRequest, key: string, signal: AbortSignal): Promise<CopilotChatResponse> =>
      requestData("/v1/copilot/chat", { ...body }, signal, headers(key)),
    projection: (body: BriefProjectionRequest, signal?: AbortSignal): Promise<BriefProjectionResponse> =>
      requestData("/v1/copilot/brief/projection", { ...body }, signal, headers()),
    transcribe: (body: CopilotTranscribeRequest, key: string, signal: AbortSignal): Promise<CopilotTranscribeResponse> =>
      requestData("/v1/copilot/transcribe", { ...body }, signal, headers(key)),
  };
}

export const soloqApi = {
  signals: (query: string, signal: AbortSignal): Promise<SoloqSignalsResponse> =>
    requestData("/v1/soloq/signals?" + query, undefined, signal),
};

export const scrimsApi = {
  list: (auth: AuthStatusResponse, query: string, signal: AbortSignal): Promise<ScrimListResponse> =>
    requestData("/v1/scrims?" + query, undefined, signal, actorHeaders(auth)),
  import: (auth: AuthStatusResponse, body: ScrimImportRequest, signal: AbortSignal): Promise<ScrimMetadata> =>
    requestData("/v1/scrims/import", { ...body }, signal, actorHeaders(auth)),
  importCsv: (
    auth: AuthStatusResponse,
    body: ScrimCsvImportRequest,
    signal: AbortSignal,
  ): Promise<ScrimCsvImportResponse> =>
    requestData("/v1/scrims/import-csv", { ...body }, signal, actorHeaders(auth)),
  remove: (auth: AuthStatusResponse, id: string, signal: AbortSignal): Promise<ScrimDeleteResponse> =>
    requestData("/v1/scrims/" + encodeURIComponent(id), undefined, signal, actorHeaders(auth), "DELETE"),
};

export function draftForgeApi(auth: AuthStatusResponse) {
  const headers = actorHeaders(auth);
  const path = "/v1/draft-forge/roster-overrides";
  return {
    evaluate: (body: DraftForgeEvaluateRequest, signal: AbortSignal): Promise<DraftForgeEvaluateResponse> =>
      requestData("/v1/draft-forge/evaluate", { ...body }, signal, headers),
    list: (signal: AbortSignal): Promise<RosterComfortOverrides> => requestData(path, undefined, signal, headers),
    save: (body: RosterComfortOverrideRequest, signal: AbortSignal): Promise<RosterComfortOverrideView> =>
      requestData(path, { ...body }, signal, headers),
    remove: (id: string, signal: AbortSignal): Promise<RosterComfortOverrideView> =>
      requestData(path + "/" + encodeURIComponent(id), undefined, signal, headers, "DELETE"),
  };
}

export function playbookApi(auth: AuthStatusResponse, send = requestData) {
  const headers = actorHeaders(auth);
  return {
    list: (signal: AbortSignal): Promise<BlueprintListResponse> => send(booksPath, undefined, signal, headers),
    save: (path: string, body: Record<string, unknown>, signal: AbortSignal, key?: string):
      Promise<PlaybookBlueprintView | SendToWorkspaceResponse> => send(booksPath + path, body, signal,
        key ? { ...headers, "Idempotency-Key": key } : headers),
  };
}

const replayPath = "/v1/retrospective/replay";
export const replayApi = {
  start: (source: StartTimedReplay["source"]): Promise<TimedReplayView> => requestData(replayPath, { source }),
  read: (id: string, signal: AbortSignal): Promise<TimedReplayView> =>
    requestData(replayPath + "/" + encodeURIComponent(id), undefined, signal),
  control: (id: string, command: ControlTimedReplay["command"]): Promise<TimedReplayView> =>
    requestData(replayPath + "/" + encodeURIComponent(id), { command }),
};

export type CreateSyntheticSeriesBody = {
  schema_version: "1.0";
  idempotency_key: string;
  fixture_id: string;
  origin?: "SYNTHETIC";
};

export type CreateManualSeriesBody = {
  schema_version: "1.0";
  idempotency_key: string;
  origin: "MANUAL";
  fixture_id?: "practice-cloud9-g2";
  manual_setup: ManualSeriesSetup;
};

export type CreateSeriesBody = CreateSyntheticSeriesBody | CreateManualSeriesBody;

type CommandBaseKeys = "schema_version" | "workspace_id" | "context_ref" | "expected_state_version" | "idempotency_key";

export const api = {
  savedSeries: ({ offset = 0, limit = 20, q = "", origin = "ALL" }: {
    offset?: number; limit?: number; q?: string; origin?: "ALL" | "MANUAL" | "PRACTICE" | "SYNTHETIC";
  }, signal: AbortSignal): Promise<import("../../contracts/generated/http").SavedSeriesListResponse> =>
    requestData("/v1/saved-series?" + new URLSearchParams({offset: String(offset), limit: String(limit), q, origin}), undefined, signal),
  practiceSeries: (signal: AbortSignal): Promise<import("../../contracts/generated/http").PracticeSeriesListResponse> =>
    requestData("/v1/practice-series", undefined, signal),
  seriesBackups: (offset: number, signal: AbortSignal): Promise<import("../../contracts/generated/http").SeriesHistory> =>
    requestData("/v1/series-backups?offset=" + offset, undefined, signal),
  patchRegimes: (signal: AbortSignal): Promise<PatchRegimesResponse> =>
    requestData("/v1/patch-regimes", undefined, signal),
  researchRuns: (signal: AbortSignal): Promise<ResearchRunsResponse> =>
    requestData("/v1/research/runs", undefined, signal),
  opsHealth: (signal: AbortSignal): Promise<OpsHealthResponse> =>
    requestData("/v1/ops/health", undefined, signal),
  compareDraft: (body: ResearchPrefixRequest | ResearchWorkspaceRequest, signal: AbortSignal): Promise<ResearchComparison> =>
    requestData("/v1/research/draft-range/compare", { ...body }, signal),
  h06Packets: (signal: AbortSignal): Promise<H06PacketsResponse> =>
    requestData("/v1/research/h06/packets", undefined, signal),
  validateBlindReview: (body: H06Submission, signal: AbortSignal): Promise<H06ValidationResponse> =>
    requestData("/v1/research/h06/validate-export", { ...body }, signal),
  exportBrief: (id: string, body: WorkspaceExportRequest, signal: AbortSignal): Promise<WorkspaceExportResponse> =>
    requestData(`/v1/workspaces/${encodeURIComponent(id)}/export`, { ...body }, signal),
  askAgent: (
    state: WorkspaceSnapshot,
    body: Omit<AgentAskRequest, "schema_version" | "expected_state_version" | "context_ref">,
    signal?: AbortSignal,
  ): Promise<AgentAnswerResponse> =>
    requestData(
      `/v1/workspaces/${encodeURIComponent(state.workspace_id)}/agent/ask`,
      {
        schema_version: "1.0",
        expected_state_version: state.context.state_version,
        context_ref: state.context_ref,
        ...body,
      },
      signal,
    ),
  planMonitor: (
    workspaceId: string,
    options: {
      asOfSeconds?: number | null;
      includeCorrection?: boolean;
      perspectiveKind?: "OBSERVER" | "TEAM";
    } = {},
    signal?: AbortSignal,
  ): Promise<PlanMonitorResponse> => {
    const params = new URLSearchParams();
    if (typeof options.asOfSeconds === "number") {
      params.set("as_of_seconds", String(options.asOfSeconds));
    }
    if (options.includeCorrection) {
      params.set("include_correction", "true");
    }
    params.set("perspective_kind", options.perspectiveKind ?? "TEAM");
    const qs = params.toString();
    return requestData(
      `/v1/workspaces/${encodeURIComponent(workspaceId)}/monitor${qs ? `?${qs}` : ""}`,
      undefined,
      signal,
    );
  },
  monitorWindowDetail: (
    workspaceId: string,
    startSeconds: number,
    endSeconds: number,
    perspectiveKind: "OBSERVER" | "TEAM" = "TEAM",
    signal?: AbortSignal,
  ): Promise<MonitorWindowDetailResponse> => {
    const params = new URLSearchParams({
      start_seconds: String(startSeconds),
      end_seconds: String(endSeconds),
    });
    params.set("perspective_kind", perspectiveKind);
    return requestData(
      `/v1/workspaces/${encodeURIComponent(workspaceId)}/monitor/window-detail?${params}`,
      undefined,
      signal,
    );
  },
  draftRange: (
    workspaceId: string,
    topK = 5,
    signal?: AbortSignal,
  ): Promise<DraftRangeResponse> => {
    const params = new URLSearchParams({ top_k: String(topK) });
    return requestData(
      `/v1/workspaces/${encodeURIComponent(workspaceId)}/draft-range?${params}`,
      undefined,
      signal,
    );
  },
  scoutingTeams: (asOf?: string, signal?: AbortSignal): Promise<ScoutingTeamsResponse> => {
    const query = asOf ? `?${new URLSearchParams({ as_of: asOf })}` : "";
    return requestData(`/v1/scouting/teams${query}`, undefined, signal);
  },
  scoutingProfile: (
    teamId: string,
    asOf: string,
    patch?: string,
    signal?: AbortSignal,
    fromPatch?: string,
  ): Promise<ScoutingProfileResponse> => {
    const params = new URLSearchParams({ team_id: teamId, as_of: asOf });
    if (patch) params.set("patch", patch);
    if (fromPatch) params.set("from_patch", fromPatch);
    return requestData(`/v1/scouting/profile?${params}`, undefined, signal);
  },
  championKit: (championId: string, signal: AbortSignal): Promise<ChampionKitResponse> =>
    requestData(`/v1/catalog/champions/${encodeURIComponent(championId)}/kit`, undefined, signal),
  catalogPatchDiff: (
    params: { champion_id?: string; from_version?: string; to_version?: string; locale?: string },
    signal: AbortSignal,
  ): Promise<CatalogPatchDiffResponse> =>
    requestData(`/v1/catalog/patch-diff?${new URLSearchParams(params)}`, undefined, signal),
  tacticalRuleset: (patch: string | undefined, signal: AbortSignal): Promise<TacticalRulesetResponse> =>
    requestData("/v1/catalog/tactical-ruleset" + (patch ? "?" + new URLSearchParams({ patch }) : ""), undefined, signal),
  publicPatchEvidence: (signal: AbortSignal): Promise<PatchLookup> => {
    const params = new URLSearchParams({
      scope: "PUBLIC_PATCH", official_label: "26.23", source_build: "16.23.1",
      mode: "SUMMONERS_RIFT", cutoff: new Date().toISOString(),
    });
    return requestData(`/v1/catalog/patch-evidence?${params}`, undefined, signal);
  },
  review: (workspace: string, map: string, signal?: AbortSignal) =>
    request(`/v1/workspaces/${encodeURIComponent(workspace)}/reviews/${encodeURIComponent(map)}`, undefined, signal),
  load: (id: string, signal?: AbortSignal) =>
    request(`/v1/workspaces/${encodeURIComponent(id)}/snapshot`, undefined, signal),
  create: (body: CreateSeriesBody) => request("/v1/workspaces", body as Record<string, unknown>),
  simulateDraft: (state: WorkspaceSnapshot): Promise<import("../../contracts/generated/http").PracticePreview> =>
    requestData(`/v1/drafts/${encodeURIComponent(state.draft.draft_id)}/preview-practice`,
      commandBody(state, { expected_draft_version: state.draft.draft_version })),
  createManual: (manualSetup: ManualSeriesSetup, idempotencyKey = crypto.randomUUID()) =>
    request("/v1/workspaces", {
      schema_version: "1.0",
      idempotency_key: idempotencyKey,
      origin: "MANUAL",
      manual_setup: manualSetup,
    }),
  command: (
    state: WorkspaceSnapshot,
    path: string,
    fields: Record<string, unknown> = {},
    method: "POST" | "PATCH" = "POST",
  ) => request(path, commandBody(state, fields), undefined, method),
  patchCommand: (
    state: WorkspaceSnapshot,
    path: string,
    fields: Record<string, unknown> = {},
  ) => request(path, commandBody(state, fields), undefined, "PATCH"),
  patchMapLineup: (
    state: WorkspaceSnapshot,
    mapNo: number,
    fields: Omit<PatchMapLineupRequest, CommandBaseKeys>,
  ) =>
    request(
      `/v1/workspaces/${encodeURIComponent(state.workspace_id)}/maps/${mapNo}/lineup`,
      commandBody(state, fields as Record<string, unknown>),
      undefined,
      "PATCH",
    ),
  upsertMapNote: (
    state: WorkspaceSnapshot,
    mapNo: number,
    fields: Omit<MapNoteRequest, CommandBaseKeys>,
  ) =>
    request(
      `/v1/workspaces/${encodeURIComponent(state.workspace_id)}/maps/${mapNo}/notes`,
      commandBody(state, fields as Record<string, unknown>),
    ),
  upsertRoleTask: (
    state: WorkspaceSnapshot,
    mapNo: number,
    fields: Omit<RoleTaskRequest, CommandBaseKeys>,
  ) =>
    request(
      `/v1/workspaces/${encodeURIComponent(state.workspace_id)}/maps/${mapNo}/tasks`,
      commandBody(state, fields as Record<string, unknown>),
    ),
  recordMapResult: (
    state: WorkspaceSnapshot,
    mapNo: number,
    fields: Omit<RecordMapResultRequest, CommandBaseKeys>,
  ) =>
    request(
      `/v1/workspaces/${encodeURIComponent(state.workspace_id)}/maps/${mapNo}/result`,
      commandBody(state, fields as Record<string, unknown>),
    ),
  issueMapBrief: (state: WorkspaceSnapshot, mapNo: number) =>
    request(
      `/v1/workspaces/${encodeURIComponent(state.workspace_id)}/maps/${mapNo}/brief/issue`,
      commandBody(state, {}),
    ),
  revokeMapBrief: (state: WorkspaceSnapshot, mapNo: number, reason?: string) =>
    request(
      `/v1/workspaces/${encodeURIComponent(state.workspace_id)}/maps/${mapNo}/brief/revoke`,
      commandBody(state, reason ? { reason } : {}),
    ),
  exportMapBrief: (
    workspaceId: string,
    mapNo: number,
    options: {
      audience: DualBriefExportResponse["audience"];
      format: DualBriefExportResponse["format"];
      briefVersion?: number | null;
    },
    signal?: AbortSignal,
  ): Promise<DualBriefExportResponse> => {
    const params = new URLSearchParams({
      audience: options.audience,
      format: options.format,
    });
    if (typeof options.briefVersion === "number") {
      params.set("brief_version", String(options.briefVersion));
    }
    return requestData(
      `/v1/workspaces/${encodeURIComponent(workspaceId)}/maps/${mapNo}/brief/export?${params}`,
      undefined,
      signal,
    );
  },
  validateDraft: async (
    state: WorkspaceSnapshot,
    championId: string,
    signal: AbortSignal,
  ) => {
    const payload = commandBody(state, {
      expected_draft_version: state.draft.draft_version,
      action: { ...state.draft.next_action, champion_id: championId },
    });
    const data = await requestData("/v1/drafts/validate", payload, signal);
    if (data?.valid !== true)
      throw new ApiError(
        "The server could not verify this candidate.",
        "INVALID_VALIDATION",
        502,
      );
  },
};

export const kbApi = {
  status: (signal: AbortSignal): Promise<KbStatusResponse> =>
    requestData("/v1/kb/status", undefined, signal),
  catalog: (signal: AbortSignal): Promise<CatalogView> =>
    requestData("/v1/catalog/champions", undefined, signal),
  champions: (signal: AbortSignal, filters: string): Promise<KbChampionsResponse> =>
    requestData(`/v1/kb/champions?${filters}`, undefined, signal),
  relations: (signal: AbortSignal, filters: string, id: string): Promise<KbChampionRelationsResponse> =>
    requestData(`/v1/kb/champions/${encodeURIComponent(id)}/relations?${filters}`, undefined, signal),
  matchups: (signal: AbortSignal, filters: string): Promise<KbMatchupsResponse> =>
    requestData(`/v1/kb/matchups?${filters}`, undefined, signal),
};
