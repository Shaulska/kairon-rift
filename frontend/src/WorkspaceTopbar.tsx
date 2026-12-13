import type { AuthStatusResponse } from "../../contracts/generated/http";
import { Icon } from "./Icons";
import { ThemeToggle } from "./Design";
import type { WorkspaceSnapshot } from "./types";
import { Badge } from "./WorkspaceUi";

export function WorkspaceTopbar({
  auth, authBusy, busy, state, needsSignIn, canRefresh, refresh, handleSignOut, onExport,
}: {
  auth: AuthStatusResponse | null;
  authBusy: boolean;
  busy: string | null;
  state: WorkspaceSnapshot | null;
  needsSignIn: boolean;
  canRefresh: boolean;
  refresh: () => void;
  handleSignOut: () => void;
  onExport: () => void;
}) {
  const isSharedMode = auth?.auth_mode === "SHARED_STAFF";
  return (
    <header className="topbar">
      <div className="breadcrumb">
        Workspace <Icon name="chevron" size={13} />
        <span>{needsSignIn ? "Staff sign-in" : state ? "Synthetic series" : "Getting started"}</span>
      </div>
      <div className="topbar-tools">
        {isSharedMode && auth?.authenticated && auth.principal && (
          <>
            <span className="staff-pill" data-testid="staff-identity">
              <strong>{auth.principal.display_name}</strong>
              <span>{auth.principal.role}</span>
              {auth.principal.team_id && <span>{auth.principal.team_id}</span>}
            </span>
            <button
              type="button"
              className="staff-signout"
              onClick={() => void handleSignOut()}
              disabled={authBusy || Boolean(busy)}
            >
              Sign out
            </button>
          </>
        )}
        {state && !needsSignIn && (
          <button className="context-button export-trigger" type="button" onClick={onExport}
            aria-label="Export brief" title="Export brief">
            <Icon name="external" size={16} /> <span>Export brief</span>
          </button>
        )}
        <ThemeToggle />
        <Badge tone="warning" dot>
          Synthetic fixture
        </Badge>
        <span className="topbar-divider" />
        <button
          className="icon-button"
          onClick={refresh}
          disabled={
            Boolean(busy) ||
            needsSignIn ||
            !canRefresh
          }
          aria-label="Refresh workspace"
          title="Refresh confirmed server state"
        >
          <Icon
            name="refresh"
            className={busy === "Refreshing workspace" ? "spin" : ""}
          />
        </button>
      </div>
    </header>
  );
}
