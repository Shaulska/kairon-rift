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

async function request(
  path: string,
  body?: Record<string, unknown>,
): Promise<WorkspaceSnapshot> {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 20000);
  try {
    const response = await fetch(path, {
      method: body ? "POST" : "GET",
      headers: { "Content-Type": "application/json" },
      body: body ? JSON.stringify(body) : undefined,
      signal: controller.signal,
      cache: "no-store",
    });
    const data = await response.json().catch(() => null);
    if (!response.ok) {
      throw new ApiError(
        data?.error?.message ??
          `The server could not complete this request (${response.status}).`,
        data?.error?.code ?? "HTTP_ERROR",
        response.status,
        data?.error?.recovery_hint ?? null,
      );
    }
    if (
      !data ||
      data.synthetic !== true ||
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
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError(
      "The local backend is unavailable. Start the API, then refresh this workspace.",
      "CONNECTION_FAILED",
      0,
    );
  } finally {
    window.clearTimeout(timeout);
  }
}

export const api = {
  load: (id: string) =>
    request(`/v1/workspaces/${encodeURIComponent(id)}/snapshot`),
  create: () =>
    request("/v1/workspaces", {
      schema_version: "1.0",
      idempotency_key: crypto.randomUUID(),
    }),
  command: (
    state: WorkspaceSnapshot,
    path: string,
    fields: Record<string, unknown> = {},
  ) =>
    request(path, {
      schema_version: "1.0",
      workspace_id: state.workspace_id,
      context_ref: state.context_ref,
      expected_state_version: state.context.state_version,
      idempotency_key: crypto.randomUUID(),
      ...fields,
    }),
};
