# Kairon Rift coach workspace

The React client operates on the backend's persisted synthetic workspace. Draft actions, plan activation, replay commands, coach responses, and map transitions are server commands. The client does not generate its own match state or model estimates.

## Development

Use the repository's documented Python/database startup first. The default API address is `http://127.0.0.1:8000`.

```bash
npm ci
npm run dev
```

Open `http://127.0.0.1:5173`. Vite proxies `/v1` and `/health` to the local API. Both services bind to loopback by default. This single-user development profile is not a shared or public deployment.

```bash
npm run typecheck
npm run build
```

The production assets are written to `dist/` for the backend to serve. Dependency versions are pinned in `package.json` and `package-lock.json`; the implementation was built with Node.js 24.22.3 and npm 11.19.1. Node.js 22.12 or later is the configured minimum.

## Shared contracts

`src/types.ts` imports the generated `WorkspaceSnapshot` type from `contracts/generated/http.ts`. Edit the Python schema source and run the repository's contract generators when the transport changes. Do not maintain a separate handwritten DTO definition in this client.

## Connected rehearsal

1. Create a synthetic series.
2. Search or filter the fictional pool, preview a champion, then confirm the server-validated pick or ban, or explicitly fill the remaining fixture draft with the first legal choices. This shortcut demonstrates rule mechanics; it does not recommend a composition.
3. Lock the draft, inspect the proposed plan, and activate it.
4. Advance replay checkpoints. Unknown prerequisites are shown as unknown. An information check can be acknowledged; an admitted action option can be accepted, deferred, or rejected.
5. Observe the option's withdrawal when conditions change. A coach response remains separate from execution evidence.
6. Confirm the disclosed map result and inspect the review.
7. Prepare the next map with its updated Fearless pool, complete the draft, and explicitly activate the proposed next plan.

Visual System v1.1 uses Zero-Black Sapphire Dark only. The canvas uses a smooth gradient and Forge uses a solid surface. Startup clears the retired theme key even under a light OS preference. A4 print and DOC keep white paper.

Evidence Inspector answers deterministic series questions. Staff can open Kairon Agent with the orb or the command palette. Press Ctrl+K or Command+K outside a text field, or use Search in the pane. At 1024 px and above, drag the separator or use its arrow keys. Narrower screens use a modal sheet. Escape closes the top dialog first. Inspect attached context before sending. Voice defaults to review. Only an explicit opt-in permits confident local read-only browser commands.

Local storage keeps the synthetic workspace ID. The observer keeps its opaque session ID in tab session storage. Reloading uses the saved ID to read the confirmed server state. When storage is denied, draft confirmation, refresh and observer controls use the current page’s in-memory state. A reload then requires opening a workspace or session again. A connection failure labels the saved view and pauses coaching actions until refresh succeeds. Conflicts require a refresh and review; the client does not silently overwrite a newer state.

The preparation catalog serves locally cached Data Dragon portraits. The read-only observer resolves historical evidence only at its admitted cutoff. See [visual implementation and catalog operation](../docs/VISUAL_FIRST_CANDIDATE.md).
