import { useState } from "react";
import type { FormEvent } from "react";
import type { AuthStatusResponse, EmailRegisterRequest } from "../../contracts/generated/http";
import { Icon } from "./Icons";
import { Button } from "./WorkspaceUi";

export type SignIn = string | { action: "register" | "login"; body: EmailRegisterRequest };

export function StaffSignIn({
  auth,
  busy,
  error,
  requestedWorkspace,
  onSignIn,
}: {
  busy: boolean;
  error: string | null;
  requestedWorkspace: string | null;
  auth: AuthStatusResponse | null;
  onSignIn: (token: SignIn) => Promise<void>;
}) {
  const [token, setToken] = useState("");
  const [register, setRegister] = useState(false);

  if (auth?.auth_mode === "ACCOUNTS_OIDC_EMAIL") {
    const action = register ? "register" : "login";
    const returnTo = encodeURIComponent(window.location.pathname + window.location.search);
    return (
      <section className="panel auth-panel" aria-label="Account sign-in">
        <h2>{register ? "Create your account" : "Sign in to Kairon Rift"}</h2>
        <p>Prepare private blueprints and collaborate with your team.</p>
        {error && <p role="alert">{error}</p>}
        <form key={action} className="auth-form" onSubmit={event => {
          event.preventDefault();
          const form = new FormData(event.currentTarget);
          const display_name = String(form.get("display_name") ?? "").trim();
          void onSignIn({ action, body: {
            email: String(form.get("email")), password: String(form.get("password")),
            ...(display_name ? { display_name } : {}),
          } });
        }}>
          {register && <label className="planning-field">Display name
            <input name="display_name" maxLength={120} autoComplete="nickname" /></label>}
          <label className="planning-field">Email
            <input name="email" type="email" autoComplete="email" maxLength={254} required /></label>
          <label className="planning-field">Password
            <input name="password" type="password" minLength={12} maxLength={128} required
              autoComplete={register ? "new-password" : "current-password"} aria-describedby="password-length" /></label>
          <small id="password-length">Use 12–128 characters.</small>
          <Button type="submit" disabled={busy}>{register ? "Create account" : "Sign in"}</Button>
        </form>
        {auth.google_oidc_enabled && <Button disabled={busy} variant="secondary"
          onClick={() => window.location.assign("/v1/auth/oidc/google/start?redirect=true&return_to=" + returnTo)}>
          Continue with Google
        </Button>}
        {auth.email_registration_enabled && <Button disabled={busy} variant="ghost"
          onClick={() => setRegister(!register)}>{register ? "Back to sign in" : "Register"}</Button>}
      </section>
    );
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleaned = token.trim();
    if (!cleaned || busy) return;
    setToken("");
    await onSignIn(cleaned);
  }

  return (
    <section className="panel auth-panel" aria-label="Staff sign-in">
      <div className="section-kicker">SHARED STAFF WORKSPACE</div>
      <h2>Sign in to Kairon Rift</h2>
      <p className="body-muted">
        Authorized private or club deployment. Sessions use an HttpOnly server
        cookie; staff tokens are never stored in browser storage.
      </p>
      {requestedWorkspace && (
        <p className="microcopy">
          After signing in, you will open shared workspace{" "}
          <code>{requestedWorkspace}</code> if authorized for your team.
        </p>
      )}
      {error && (
        <div className="notice" role="alert">
          <Icon name="info" size={20} />
          <div>
            <strong>Sign-in failed</strong>
            <p>{error}</p>
          </div>
        </div>
      )}
      <form className="auth-form" onSubmit={(event) => void submit(event)}>
        <label className="planning-field">
          Staff access token
          <input
            name="staff_token"
            type="password"
            autoComplete="off"
            spellCheck={false}
            required
            placeholder="Paste your team staff token"
            value={token}
            onChange={(event) => setToken(event.target.value)}
            disabled={busy}
          />
        </label>
        <div className="recommendation-actions">
          <Button type="submit" disabled={busy || !token.trim()} icon="lock">
            {busy ? "Verifying…" : "Sign in"}
          </Button>
        </div>
      </form>
    </section>
  );
}

export function Welcome({
  busy,
  canCreate = true,
  onCreate,
  onReturn,
}: {
  busy: boolean;
  canCreate?: boolean;
  onCreate: (fixtureId: string) => void;
  onReturn?: () => void;
}) {
  const [fixtureId, setFixtureId] = useState("connected-two-map-v1");
  return (
    <>
      <section className="welcome-panel panel">
        <div className="welcome-copy">
          <div className="section-kicker">SYNTHETIC REHEARSAL</div>
          <h2>Aurora vs Ember</h2>
          <p>Choose a fictional series, compare draft plans and review each confirmed result.</p>
          <label className="planning-field">Rehearsal scenario
            <select value={fixtureId} onChange={event => setFixtureId(event.target.value)} disabled={busy || !canCreate}>
              <option value="connected-two-map-v1">Original two-map rehearsal</option>
              <option value="rehearsal-bo3-visible">Best of 3 · Team timer control</option>
              <optgroup label="First Selection · Best of 3">
                <option value="rehearsal-first-selection-bo3">First Selection · Red picks first</option>
                <option value="rehearsal-first-selection-unresolved">First Selection · Draft priority unknown</option>
                <option value="rehearsal-first-selection-unknown-side">First Selection · Map sides unknown</option>
              </optgroup>
              {([["bo3", 3, "abc"], ["bo5", 5, "abcdef"]] as const).map(([format, maps, variants]) =>
                <optgroup key={format} label={`Best of ${maps}`}>
                  {[...variants].map(id => <option key={id} value={`rehearsal-${format}-${id}`}>Best of {maps} · Scenario {id.toUpperCase()}</option>)}
                </optgroup>)}
            </select>
          </label>
          <div className="recommendation-actions">
            <Button
              onClick={() => onCreate(fixtureId)}
              disabled={busy || !canCreate}
              title={!canCreate ? "Coach or Analyst role required" : undefined}
              icon="arrow"
            >
              Create synthetic series
            </Button>
            {onReturn && <Button onClick={onReturn} disabled={busy} variant="ghost">Return to workspace</Button>}
          </div>
          {!canCreate && (
            <p className="role-authority-hint">
              Read-only viewer role · open a shared workspace link from your team.
            </p>
          )}
        </div>
        <div className="prepare-maps" aria-label="Rehearsal maps">
          <div><span>Map 1</span><strong>Opening draft</strong><small>Compare two legal compositions or draft turn by turn</small></div>
          <div><span>Later maps</span><strong>Carryover draft</strong><small>Confirmed picks leave both teams’ pools</small></div>
        </div>
      </section>
      <section className="panel prepare-observer">
        <Icon name="eye" size={24} />
        <div><h2>Local retrospective</h2><p>Inspect an admitted map at its recorded cutoff. Available with the source-enabled server.</p></div>
        <a className="button button-secondary" href="?workspace=retrospective">Open observer <Icon name="arrow" size={16} /></a>
      </section>
    </>
  );
}
