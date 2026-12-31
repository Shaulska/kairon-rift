// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { RoleMark } from "./RoleMark";
import { ChampionPortrait, useCatalogPortraits } from "./Champion";
import { useEffect, useId, useRef, useState, type ComponentPropsWithoutRef, type FormEvent } from "react";
import type {
  AuthStatusResponse,
  EmailRegisterRequest,
  HostedRedeemTicketRequest,
  ManualSeriesSetup,
  PracticeSeriesItem,
  RosterPlayer,
  ScoutingTeamsResponse,
} from "../../contracts/generated/http";
import { ApiError, api, authApi, type DemoUnlockPayload } from "./api";
import { Icon } from "./Icons";
import { KaironIcon } from "./components/icons";
import { Button } from "./WorkspaceUi";

function PasswordField({ label, ...props }: ComponentPropsWithoutRef<"input"> & { label: string }) {
  const id = useId();
  const field = useRef<HTMLInputElement>(null);
  const [visible, setVisible] = useState(false);
  const [length, setLength] = useState(0);
  const shown = visible && !props.disabled;
  const action = shown ? "Hide password" : "Show password";

  useEffect(() => {
    const form = field.current?.form;
    const hide = () => setVisible(false);
    const handleKey = (event: KeyboardEvent) => { if (event.key === "Escape") hide(); };
    form?.addEventListener("submit", hide, true);
    window.addEventListener("keydown", handleKey);
    window.addEventListener("pagehide", hide);
    window.addEventListener("blur", hide);
    document.addEventListener("visibilitychange", hide);
    return () => {
      form?.removeEventListener("submit", hide, true);
      window.removeEventListener("keydown", handleKey);
      window.removeEventListener("pagehide", hide);
      window.removeEventListener("blur", hide);
      document.removeEventListener("visibilitychange", hide);
    };
  }, []);

  return (
    <div className="planning-field">
      <label htmlFor={id}>{label}</label>
      <div className="kr-password-wrap">
        <input {...props} ref={field} id={id} type={shown ? "text" : "password"}
          autoCapitalize="none" autoCorrect="off" spellCheck={false}
          onInput={e => setLength(e.currentTarget.value.length)} />
        <button type="button" title={action} aria-label={action} aria-controls={id}
          disabled={props.disabled} onMouseDown={e => e.preventDefault()}
          onClick={() => {
            setLength(field.current?.value.length ?? 0);
            setVisible(!shown);
          }}>
          <Icon name={shown ? "eye-off" : "eye"} size={20} />
        </button>
      </div>
      {shown && <small className="kr-password-length">{length} {length === 1 ? "character" : "characters"}</small>}
    </div>
  );
}

export type SignIn =
  | string
  | { action: "register"; body: EmailRegisterRequest }
  | { action: "login"; body: EmailRegisterRequest }
  | { action: "accept"; body: HostedRedeemTicketRequest }
  | { action: "reset"; body: HostedRedeemTicketRequest };

type Role = RosterPlayer["role"];
const ROLES: Role[] = ["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT"];

type RosterRow = {
  role: Role;
  player_id: string;
  display_name: string;
  champions: string;
};

export const MANUAL_SIX_PLAYER_PRESET: RosterRow[] = [
  { role: "TOP", player_id: "P01", display_name: "Kira", champions: "Aatrox, Camille, Gnar, Gwen" },
  { role: "JUNGLE", player_id: "P02", display_name: "Dante", champions: "Gragas, Lillia, Maokai, Sejuani, Vi" },
  { role: "MIDDLE", player_id: "P03", display_name: "Vexen", champions: "Ahri, Azir, Orianna, Syndra, Taliyah" },
  { role: "BOTTOM", player_id: "P04", display_name: "Sora", champions: "Aphelios, Ashe, Caitlyn, Ezreal, Jinx" },
  { role: "SUPPORT", player_id: "P05", display_name: "Nilo", champions: "Alistar, Braum, Leona, Nautilus, Rakan" },
  { role: "TOP", player_id: "P06", display_name: "Bram", champions: "Aatrox, Jax, Jayce, Ornn, Renekton, Rumble" },
];

function slugifyTeamId(name: string, fallback: string): string {
  const slug = name
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 48);
  return slug ? `team-${slug}` : fallback;
}

export function DemoAccessGate({
  busy,
  error,
  onUnlock,
}: {
  busy: boolean;
  error: string | null;
  onUnlock: (payload: DemoUnlockPayload) => Promise<void>;
}) {
  const [mode, setMode] = useState<"token" | "credentials">("token");
  const [token, setToken] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");

  async function submitToken(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleaned = token.trim();
    if (!cleaned || busy) return;
    setToken("");
    await onUnlock({ token: cleaned });
  }

  async function submitCredentials(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleanUser = username.trim();
    if (!cleanUser || !password || busy) return;
    const secret = password;
    setPassword("");
    await onUnlock({ username: cleanUser, password: secret });
  }

  return (
    <section className="panel auth-panel" aria-label="Demo access gate">
      <div className="section-kicker">PUBLIC DEMO ACCESS</div>
      <h2>Unlock Kairon Rift demo</h2>
      <p className="body-muted">
        Enter the judge access token or username and password for this demo
        instance. Access is kept in an HttpOnly server cookie.
      </p>
      <div className="auth-tabs" role="tablist" aria-label="Demo unlock methods">
        {(
          [
            ["token", "Access token"],
            ["credentials", "Username & password"],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={mode === key}
            className={`auth-tab ${mode === key ? "is-active" : ""}`}
            onClick={() => setMode(key)}
            disabled={busy}
          >
            {label}
          </button>
        ))}
      </div>
      {error && (
        <div className="notice" role="alert">
          <Icon name="info" size={20} />
          <div>
            <strong>Access denied</strong>
            <p>{error}</p>
          </div>
        </div>
      )}
      {mode === "token" ? (
        <form
          key="demo-token-form"
          className="auth-form"
          onSubmit={(event) => void submitToken(event)}
        >
          <label className="planning-field">
            Judge access token
            <input
              name="demo_token"
              type="password"
              autoComplete="off"
              spellCheck={false}
              minLength={12}
              maxLength={256}
              required
              placeholder="Paste the judge access token"
              value={token}
              onChange={(event) => setToken(event.target.value)}
              disabled={busy}
            />
          </label>
          <div className="recommendation-actions">
            <Button type="submit" disabled={busy || !token.trim()} icon="lock">
              {busy ? "Verifying…" : "Unlock demo"}
            </Button>
          </div>
        </form>
      ) : (
        <form
          key="demo-credentials-form"
          className="auth-form"
          onSubmit={(event) => void submitCredentials(event)}
        >
          <label className="planning-field">
            Username
            <input
              name="demo_username"
              type="text"
              autoComplete="username"
              maxLength={128}
              required
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              disabled={busy}
            />
          </label>
          <PasswordField label="Password" name="demo_password"
            autoComplete="current-password"
            minLength={12}
            maxLength={256}
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            disabled={busy}
          />
          <div className="recommendation-actions">
            <Button
              type="submit"
              disabled={busy || !username.trim() || !password}
              icon="lock"
            >
              {busy ? "Verifying…" : "Unlock demo"}
            </Button>
          </div>
        </form>
      )}
    </section>
  );
}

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
  const [hostedTab, setHostedTab] = useState<"signin" | "accept" | "recover">("signin");
  const [recoverBusy, setRecoverBusy] = useState(false);
  const [recoverStatus, setRecoverStatus] = useState<string | null>(null);
  const [recoverError, setRecoverError] = useState<string | null>(null);

  if (auth?.auth_mode === "HOSTED_TEAM") {
    return (
      <section className="panel auth-panel" aria-label="Hosted team sign-in">
        <div className="section-kicker">HOSTED TEAM WORKSPACE</div>
        <h2>
          {hostedTab === "signin"
            ? "Sign in to Kairon Rift"
            : hostedTab === "accept"
              ? "Accept team invite"
              : "Recover and reset password"}
        </h2>
        <p className="body-muted">
          Prepare your next draft, review opponent picks and carry decisions between maps.
        </p>
        {requestedWorkspace && (
          <p className="microcopy">
            After signing in, you will open workspace <code>{requestedWorkspace}</code> if authorized for your team.
          </p>
        )}
        <div className="auth-tabs" role="tablist" aria-label="Hosted authentication options">
          {(
            [
              ["signin", "Sign in"],
              ["accept", "Accept invite"],
              ["recover", "Recover & Reset"],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={hostedTab === key}
              className={`auth-tab ${hostedTab === key ? "is-active" : ""}`}
              onClick={() => {
                setHostedTab(key);
                setRecoverStatus(null);
                setRecoverError(null);
              }}
              disabled={busy || recoverBusy}
            >
              {label}
            </button>
          ))}
        </div>

        {(error || recoverError) && (
          <div className="notice" role="alert">
            <Icon name="info" size={20} />
            <div>
              <strong>Authentication failed</strong>
              <p>{recoverError ?? error}</p>
            </div>
          </div>
        )}
        {recoverStatus && (
          <p className="copy-feedback" role="status" aria-live="polite">
            {recoverStatus}
          </p>
        )}

        {hostedTab === "signin" && (
          <form
            key="hosted-signin"
            className="auth-form"
            onSubmit={(event) => {
              event.preventDefault();
              const form = new FormData(event.currentTarget);
              void onSignIn({
                action: "login",
                body: {
                  email: String(form.get("email") ?? ""),
                  password: String(form.get("password") ?? ""),
                },
              });
            }}
          >
            <label className="planning-field">
              Email
              <input name="email" type="email" autoComplete="email" maxLength={254} required disabled={busy} />
            </label>
            <PasswordField label="Password" name="password"
              minLength={12}
              maxLength={128}
              required
              autoComplete="current-password"
              disabled={busy}
            />
            <Button type="submit" disabled={busy} icon="lock">
              {busy ? "Signing in…" : "Sign in"}
            </Button>
          </form>
        )}

        {hostedTab === "accept" && (
          <form
            key="hosted-accept"
            className="auth-form"
            onSubmit={(event) => {
              event.preventDefault();
              const form = new FormData(event.currentTarget);
              const display_name = String(form.get("display_name") ?? "").trim();
              void onSignIn({
                action: "accept",
                body: {
                  ticket: String(form.get("ticket") ?? "").trim(),
                  password: String(form.get("password") ?? ""),
                  ...(display_name ? { display_name } : {}),
                },
              });
            }}
          >
            <label className="planning-field">
              Invite ticket
              <input
                name="ticket"
                type="password"
                autoComplete="off"
                spellCheck={false}
                minLength={16}
                maxLength={256}
                required
                placeholder="Paste your single-use team invite ticket"
                disabled={busy}
              />
            </label>
            <label className="planning-field">
              Display name (optional)
              <input name="display_name" maxLength={120} autoComplete="nickname" disabled={busy} />
            </label>
            <PasswordField label="New password" name="password"
              minLength={12}
              maxLength={128}
              required
              autoComplete="new-password"
              aria-describedby="hosted-accept-pw"
              disabled={busy}
            />
            <small id="hosted-accept-pw">Use 12–128 characters.</small>
            <Button type="submit" disabled={busy} icon="lock">
              {busy ? "Activating…" : "Accept invite & sign in"}
            </Button>
          </form>
        )}

        {hostedTab === "recover" && (
          <div className="auth-form">
            <form
              key="hosted-recover-request"
              className="auth-form"
              onSubmit={async (event) => {
                event.preventDefault();
                setRecoverBusy(true);
                setRecoverError(null);
                setRecoverStatus(null);
                const form = new FormData(event.currentTarget);
                try {
                  await authApi.requestRecover({ email: String(form.get("email") ?? "").trim() });
                  setRecoverStatus(
                    "If an active team account matches that email, a single-use recovery ticket has been delivered to the configured operator inbox.",
                  );
                } catch (err) {
                  setRecoverError(err instanceof ApiError ? err.message : "Could not request password recovery.");
                } finally {
                  setRecoverBusy(false);
                }
              }}
            >
              <label className="planning-field">
                Account email
                <input name="email" type="email" autoComplete="email" maxLength={254} required disabled={busy || recoverBusy} />
              </label>
              <Button type="submit" variant="secondary" disabled={busy || recoverBusy}>
                {recoverBusy ? "Requesting…" : "Request recovery ticket"}
              </Button>
            </form>

            <form
              key="hosted-recover-reset"
              className="auth-form"
              onSubmit={(event) => {
                event.preventDefault();
                const form = new FormData(event.currentTarget);
                void onSignIn({
                  action: "reset",
                  body: {
                    ticket: String(form.get("ticket") ?? "").trim(),
                    password: String(form.get("password") ?? ""),
                  },
                });
              }}
            >
              <label className="planning-field">
                Recovery ticket
                <input
                  name="ticket"
                  type="password"
                  autoComplete="off"
                  spellCheck={false}
                  minLength={16}
                  maxLength={256}
                  required
                  placeholder="Paste your single-use recovery ticket"
                  disabled={busy}
                />
              </label>
              <PasswordField label="New password" name="password"
                minLength={12}
                maxLength={128}
                required
                autoComplete="new-password"
                aria-describedby="hosted-reset-pw"
                disabled={busy}
              />
              <small id="hosted-reset-pw">Use 12–128 characters. Resetting ends all prior sessions.</small>
              <Button type="submit" disabled={busy} icon="lock">
                {busy ? "Resetting…" : "Reset password & sign in"}
              </Button>
            </form>
          </div>
        )}
      </section>
    );
  }

  if (auth?.auth_mode === "ACCOUNTS_OIDC_EMAIL") {
    const action = register ? "register" : "login";
    const returnTo = encodeURIComponent(window.location.pathname + window.location.search);
    return (
      <section className="panel auth-panel" aria-label="Account sign-in">
        <h2>{register ? "Create your account" : "Sign in to Kairon Rift"}</h2>
        <p>Prepare private blueprints and collaborate with your team.</p>
        {error && <p role="alert">{error}</p>}
        <form
          key={action}
          className="auth-form"
          onSubmit={(event) => {
            event.preventDefault();
            const form = new FormData(event.currentTarget);
            const display_name = String(form.get("display_name") ?? "").trim();
            void onSignIn({
              action,
              body: {
                email: String(form.get("email")),
                password: String(form.get("password")),
                ...(display_name ? { display_name } : {}),
              },
            });
          }}
        >
          {register && (
            <label className="planning-field">
              Display name
              <input name="display_name" maxLength={120} autoComplete="nickname" />
            </label>
          )}
          <label className="planning-field">
            Email
            <input name="email" type="email" autoComplete="email" maxLength={254} required />
          </label>
          <PasswordField key={action} label="Password" name="password"
            minLength={12}
            maxLength={128}
            required
            autoComplete={register ? "new-password" : "current-password"}
            aria-describedby="password-length"
          />
          <small id="password-length">Use 12–128 characters.</small>
          <Button type="submit" disabled={busy}>
            {register ? "Create account" : "Sign in"}
          </Button>
        </form>
        {auth.google_oidc_enabled && (
          <Button
            disabled={busy}
            variant="secondary"
            onClick={() =>
              window.location.assign(
                "/v1/auth/oidc/google/start?redirect=true&return_to=" + returnTo,
              )
            }
          >
            Continue with Google
          </Button>
        )}
        {auth.email_registration_enabled && (
          <Button disabled={busy} variant="ghost" onClick={() => setRegister(!register)}>
            {register ? "Back to sign in" : "Register"}
          </Button>
        )}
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

// Native select handles keyboard, touch and accessible value. Its closed label can span lines.
function TeamSelect({ choices, ...props }: ComponentPropsWithoutRef<"select"> & {
  choices: { value: string; label: string }[];
}) {
  return (
    <span className="kr-team-select">
      <select {...props}>
        {choices.map(choice => <option key={choice.value} value={choice.value}>{choice.label}</option>)}
      </select>
      <span aria-hidden="true">{choices.find(choice => choice.value === props.value)?.label}</span>
    </span>
  );
}

function practiceStamp(item: PracticeSeriesItem) {
  return item.saved_at.slice(0, 16).replace("T", " ") + " UTC · " + item.workspace_id.slice(-6);
}

type OpenPractice = (id: string, revision: number) => Promise<void>;

function SavedPractices({ busy, onOpen }: { busy: boolean; onOpen: OpenPractice }) {
  const [entries, setEntries] = useState<PracticeSeriesItem[] | null>(null);
  const [selected, setSelected] = useState("");
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    api.practiceSeries(controller.signal).then(result => {
      if (!controller.signal.aborted) setEntries(result.entries);
    }).catch(() => {
      if (!controller.signal.aborted) setError("Saved practices unavailable.");
    });
    return () => controller.abort();
  }, [attempt]);

  if (error) return <div className="kr-actions" role="alert">
    {error}
    <Button variant="secondary" disabled={busy} onClick={() => {
      setEntries(null);
      setSelected("");
      setError("");
      setAttempt(n => n + 1);
    }}>Reload practices</Button>
  </div>;
  if (!entries) return <small role="status">Checking saved practices…</small>;
  if (!entries.length) return null;
  const practice = entries.find(row => row.workspace_id === selected);
  return <div className="kr-saved-practices">
    <label className="planning-field">Saved practices
      <select aria-label="Saved practice series" disabled={busy} value={selected}
        onChange={event => setSelected(event.target.value)}>
        <option value="">Choose a practice</option>
        {entries.map(item => <option key={item.workspace_id} value={item.workspace_id}>
          Game {item.game_no} · {item.stage} · {item.score} · Patch {item.patch_id ?? "unknown"} · rev {item.state_version} · {practiceStamp(item)}
        </option>)}
      </select>
    </label>
    <Button variant="secondary" disabled={busy || !practice} onClick={() => {
      if (practice) void onOpen(practice.workspace_id, practice.state_version)
        .catch(() => setError("Practice changed or unavailable. Check the latest list."));
    }}>Open saved practice</Button>
    {practice && <small role="status">{practice.label} · {practiceStamp(practice)}</small>}
  </div>;
}

export function Welcome({
  busy,
  canCreate = true,
  onCreate,
  onCreateManual,
  hosted,
  canPractice,
  onOpenWorkspace,
  onReturn,
}: {
  busy: boolean;
  canCreate?: boolean;
  onCreate: (fixtureId: string) => void;
  onCreateManual?: (setup: ManualSeriesSetup, practice?: boolean) => void;
  hosted?: boolean;
  canPractice?: boolean;
  onOpenWorkspace: OpenPractice;
  onReturn?: () => void;
}) {
  const portraits = useCatalogPortraits(Boolean(canPractice && onCreateManual));
  const [fixtureId, setFixtureId] = useState("connected-two-map-v1");
  const [homeName, setHomeName] = useState("Pine");
  const [awayName, setAwayName] = useState("Ember");
  const [yourTeam, setYourTeam] = useState<"home" | "away">("home");
  const [seriesFormat, setSeriesFormat] = useState<"BO3" | "BO5">("BO3");
  const [patchId, setPatchId] = useState("27.01");
  const [blueSide, setBlueSide] = useState<"home" | "away">("home");
  const [firstPick, setFirstPick] = useState<"home" | "away">("home");
  const [rosterRows, setRosterRows] = useState<RosterRow[]>([]);
  const [formError, setFormError] = useState<string | null>(null);
  const [archiveTeams, setArchiveTeams] = useState<ScoutingTeamsResponse | null>(null);
  const [archiveTeamsLoaded, setArchiveTeamsLoaded] = useState(false);
  const [homeArchiveTeamId, setHomeArchiveTeamId] = useState("");
  const [awayArchiveTeamId, setAwayArchiveTeamId] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    api
      .scoutingTeams(new Date().toISOString(), controller.signal)
      .then((data) => {
        if (controller.signal.aborted) return;
        setArchiveTeams(data.synthetic ? null : data);
        setArchiveTeamsLoaded(true);
      })
      .catch(() => {
        if (!controller.signal.aborted) setArchiveTeamsLoaded(true);
      });
    return () => controller.abort();
  }, []);

  const homeArchiveTeam = archiveTeams?.teams.find((team) => team.team_id === homeArchiveTeamId);
  const awayArchiveTeam = archiveTeams?.teams.find((team) => team.team_id === awayArchiveTeamId);
  const homeTeamName = homeArchiveTeam?.name ?? homeName.trim();
  const awayTeamName = awayArchiveTeam?.name ?? awayName.trim();

  const teamFieldId = useId();
  const teamChoices = [
    { value: "home", label: homeTeamName ? `Home (${homeTeamName})` : "Home" },
    { value: "away", label: awayTeamName ? `Away (${awayTeamName})` : "Away" },
  ];
  const archiveChoices = archiveTeams?.teams.length ? [
    { value: "", label: "Custom / enter a name" },
    ...archiveTeams.teams.map(team => ({ value: team.team_id, label: `${team.name} · ${team.map_count} maps` })),
  ] : null;

  function updateRow(index: number, patch: Partial<RosterRow>) {
    setRosterRows((prev) =>
      prev.map((row, idx) => (idx === index ? { ...row, ...patch } : row)),
    );
  }

  function submitManual(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    if (!onCreateManual || busy || !canCreate) return;
    const cleanHome = homeTeamName;
    const cleanAway = awayTeamName;
    const cleanPatch = patchId.trim();
    if (!cleanHome || !cleanAway || !cleanPatch) {
      setFormError("Enter both team names and a patch version.");
      return;
    }
    const homeTeamId = homeArchiveTeam?.team_id ?? slugifyTeamId(cleanHome, "team-home");
    const awayTeamId = awayArchiveTeam?.team_id ?? slugifyTeamId(cleanAway, "team-away");
    if (awayTeamId.toLowerCase() === homeTeamId.toLowerCase()) {
      setFormError("Choose two distinct teams; archive identities must remain unambiguous.");
      return;
    }
    const staffTeamId = yourTeam === "home" ? homeTeamId : awayTeamId;
    const blueTeamId = blueSide === "home" ? homeTeamId : awayTeamId;
    const firstPickTeamId = firstPick === "home" ? homeTeamId : awayTeamId;

    let roster: ManualSeriesSetup["roster"];
    let starterIds: ManualSeriesSetup["starter_ids"];
    if (rosterRows.length > 0) {
      if (rosterRows.length < 5 || rosterRows.length > 15) {
        setFormError("Series roster must contain between 5 and 15 players.");
        return;
      }
      const parsed = rosterRows.map((row) => ({
        player_id: row.player_id.trim(),
        display_name: row.display_name.trim() || undefined,
        role: row.role,
        champion_ids: row.champions
          .split(/[,\s]+/)
          .map((item) => item.trim())
          .filter(Boolean) as RosterPlayer["champion_ids"],
      }));
      if (parsed.some((p) => !p.player_id || !p.champion_ids.length)) {
        setFormError("Each roster player requires an ID and at least one champion.");
        return;
      }
      const idSet = new Set(parsed.map((p) => p.player_id.toLowerCase()));
      if (idSet.size !== parsed.length) {
        setFormError("Roster player IDs must be unique.");
        return;
      }
      const starterRoles = new Set(parsed.slice(0, 5).map((p) => p.role));
      if (starterRoles.size !== 5) {
        setFormError("First five roster rows must cover all five roles (TOP–SUPPORT).");
        return;
      }
      roster = parsed as ManualSeriesSetup["roster"];
      starterIds = parsed.slice(0, 5).map((p) => p.player_id) as ManualSeriesSetup["starter_ids"];
    }

    onCreateManual({
      home_team_id: homeTeamId,
      home_team_name: cleanHome,
      away_team_id: awayTeamId,
      away_team_name: cleanAway,
      staff_team_id: staffTeamId,
      series_format: seriesFormat,
      patch_id: cleanPatch,
      ruleset_id: `fearless-${seriesFormat.toLowerCase()}-v1`,
      blue_team_id: blueTeamId,
      first_pick_team_id: firstPickTeamId,
      ...(roster ? { roster, starter_ids: starterIds } : {}),
    });
  }

  return (
    <>
      {canPractice && onCreateManual && (
        <section className="kr-opening" aria-label="Cloud9 practice">
          <div>
            <div className="kr-overline">Practice scenario · Fearless BO5 · Patch 26.17</div>
            <h2>Cloud9 <span>vs</span> FlyQuest</h2>
            <p>Cloud9 lost the opener. If Rumble goes, can you spend Jayce now and still cover top in Game 3?</p>
            <div className="kr-actions">
              {onReturn && <Button onClick={onReturn} disabled={busy}>Return to workspace</Button>}
              <Button variant={onReturn ? "secondary" : "primary"} disabled={busy || !canCreate}
                onClick={() => onCreateManual({
                  home_team_id: "team-cloud9", home_team_name: "Cloud9",
                  away_team_id: "team-flyquest", away_team_name: "FlyQuest",
                  staff_team_id: "team-cloud9", series_format: "BO5", patch_id: "26.17",
                  ruleset_id: "fearless-bo5-v1",
                }, true)}>Start Game 2 practice</Button>
            </div>
            <small>Simulated opener and note · No plan activated · Register starters before the first Game 2 turn</small>
            <SavedPractices busy={busy} onOpen={onOpenWorkspace} />
          </div>
          <div className="kr-scorecard">
            <div className="kr-overline">Game 2 · FlyQuest first pick</div>
            <div className="kr-scoreline">
              <b>C9</b> <strong><span>0</span> <span className="kr-score-dash">–</span> <span>1</span></strong> <b>FLY</b>
            </div>
            <div>10 picks out <span> / </span> 10 bans back in</div>
            <div className="kr-pair">{["Rumble", "Jayce"].map(name =>
              <div key={name}><ChampionPortrait name={name} imagePath={portraits[name]} fallbackLabel="Portrait unavailable" compact />{name}</div>)}
            </div>
          </div>
        </section>
      )}
      <div className="kr-chooser-grid">
        <section className="panel" aria-label="Manual series setup">
          <h2><KaironIcon name="contour-series" size={18} /> Manual series · BO3 or BO5</h2>
          <p className="body-muted">
            Set up Fearless with your teams, an optional 5–15 player roster,
            role tasks, carried map notes, and dual staff/player briefs. Zero synthetic fixtures.
          </p>

          <form className="kr-manual-form" onSubmit={submitManual}>
            <div className="kr-form-row">
              <div className="planning-field">
                <label htmlFor={teamFieldId + (homeArchiveTeamId ? "-home-archive" : "-home")}>Home team name</label>
                {archiveChoices && archiveTeams && (
                  <TeamSelect
                    choices={archiveChoices}
                    id={teamFieldId + "-home-archive"}
                    aria-label="Choose home team from archive"
                    value={homeArchiveTeamId}
                    disabled={busy || !canCreate}
                    onChange={(event) => {
                      const nextTeamId = event.target.value;
                      setHomeArchiveTeamId(nextTeamId);
                      setHomeName(archiveTeams.teams.find((team) => team.team_id === nextTeamId)?.name ?? "");
                      setFormError(null);
                    }}
                  />
                )}
                <input
                  id={teamFieldId + "-home"}
                  type="text"
                  required
                  maxLength={64}
                  value={homeName}
                  hidden={Boolean(homeArchiveTeamId)}
                  disabled={busy || !canCreate}
                  onChange={(e) => {
                    setHomeName(e.target.value);
                    setHomeArchiveTeamId("");
                  }}
                />
                {homeArchiveTeam && <small>Linked to archive · Choose Custom to edit</small>}
              </div>
              <div className="planning-field">
                <label htmlFor={teamFieldId + (awayArchiveTeamId ? "-away-archive" : "-away")}>Away team name</label>
                {archiveChoices && archiveTeams && (
                  <TeamSelect
                    choices={archiveChoices}
                    id={teamFieldId + "-away-archive"}
                    aria-label="Choose away team from archive"
                    value={awayArchiveTeamId}
                    disabled={busy || !canCreate}
                    onChange={(event) => {
                      const nextTeamId = event.target.value;
                      setAwayArchiveTeamId(nextTeamId);
                      setAwayName(archiveTeams.teams.find((team) => team.team_id === nextTeamId)?.name ?? "");
                      setFormError(null);
                    }}
                  />
                )}
                <input
                  id={teamFieldId + "-away"}
                  type="text"
                  required
                  maxLength={64}
                  value={awayName}
                  hidden={Boolean(awayArchiveTeamId)}
                  disabled={busy || !canCreate}
                  onChange={(e) => {
                    setAwayName(e.target.value);
                    setAwayArchiveTeamId("");
                  }}
                />
                {awayArchiveTeam && <small>Linked to archive · Choose Custom to edit</small>}
              </div>
            </div>
            {archiveTeamsLoaded && !archiveTeams && (
              <p className="body-muted" role="status">
                No verified real-draft archive is connected. Custom names remain available but cannot match archive evidence automatically.
              </p>
            )}

            <div className="kr-form-row-3">
              <label className="planning-field">
                Your team
                <TeamSelect
                  choices={teamChoices}
                  value={yourTeam}
                  disabled={busy || !canCreate}
                  onChange={(e) => setYourTeam(e.target.value as "home" | "away")}
                />
              </label>
              <label className="planning-field">
                Format
                <select
                  value={seriesFormat}
                  disabled={busy || !canCreate}
                  onChange={(e) => setSeriesFormat(e.target.value as "BO3" | "BO5")}
                >
                  <option value="BO3">BO3 (First to 2)</option>
                  <option value="BO5">BO5 (First to 3)</option>
                </select>
              </label>
              <label className="planning-field">
                Patch
                <input
                  type="text"
                  required
                  maxLength={24}
                  value={patchId}
                  disabled={busy || !canCreate}
                  onChange={(e) => setPatchId(e.target.value)}
                />
              </label>
            </div>

            <div className="kr-form-row">
              <label className="planning-field">
                Map 1 Blue Side
                <TeamSelect
                  choices={teamChoices}
                  value={blueSide}
                  disabled={busy || !canCreate}
                  onChange={(e) => setBlueSide(e.target.value as "home" | "away")}
                />
              </label>
              <label className="planning-field">
                Map 1 First Pick
                <TeamSelect
                  choices={teamChoices}
                  value={firstPick}
                  disabled={busy || !canCreate}
                  onChange={(e) => setFirstPick(e.target.value as "home" | "away")}
                />
              </label>
            </div>

            <details className="kr-roster-disclosure" open={rosterRows.length > 0}>
              <summary>
                Series Roster (5–15 players · optional{" "}
                {rosterRows.length ? `· ${rosterRows.length} loaded` : ""})
              </summary>
              <div className="kr-roster-editor">
                <div className="kr-brief-actions">
                  <Button
                    variant="secondary"
                    disabled={busy || !canCreate}
                    onClick={() =>
                      setRosterRows(MANUAL_SIX_PLAYER_PRESET.map((row) => ({ ...row })))
                    }
                  >
                    Load 6-player roster preset
                  </Button>
                  {rosterRows.length > 0 && rosterRows.length < 15 && (
                    <Button
                      variant="ghost"
                      disabled={busy || !canCreate}
                      onClick={() =>
                        setRosterRows((prev) => [
                          ...prev,
                          {
                            role: "TOP",
                            player_id: `P${String(prev.length + 1).padStart(2, "0")}`,
                            display_name: "",
                            champions: "Aatrox, Gnar",
                          },
                        ])
                      }
                    >
                      Add substitute
                    </Button>
                  )}
                  {rosterRows.length > 0 && (
                    <Button
                      variant="ghost"
                      disabled={busy || !canCreate}
                      onClick={() => setRosterRows([])}
                    >
                      Clear roster
                    </Button>
                  )}
                </div>

                {rosterRows.map((row, idx) => (
                  <div className="kr-roster-editor-row" key={idx}>
                    {idx < 5 ? (
                      <strong><RoleMark lane={row.role} /></strong>
                    ) : (
                      <select
                        aria-label={`Substitute ${idx - 4} role`}
                        value={row.role}
                        disabled={busy || !canCreate}
                        onChange={(e) => updateRow(idx, { role: e.target.value as Role })}
                      >
                        {ROLES.map((role) => (
                          <option key={role} value={role}>
                            {role}
                          </option>
                        ))}
                      </select>
                    )}
                    <input
                      aria-label={`Player ${idx + 1} ID`}
                      placeholder="P01"
                      value={row.player_id}
                      disabled={busy || !canCreate}
                      onChange={(e) => updateRow(idx, { player_id: e.target.value })}
                    />
                    <input
                      aria-label={`Player ${idx + 1} name`}
                      placeholder="Name"
                      value={row.display_name}
                      disabled={busy || !canCreate}
                      onChange={(e) => updateRow(idx, { display_name: e.target.value })}
                    />
                    <input
                      aria-label={`Player ${idx + 1} champions`}
                      placeholder="Aatrox, Gnar"
                      value={row.champions}
                      disabled={busy || !canCreate}
                      onChange={(e) => updateRow(idx, { champions: e.target.value })}
                    />
                    {idx >= 5 ? (
                      <Button
                        variant="ghost"
                        disabled={busy || !canCreate}
                        onClick={() =>
                          setRosterRows((prev) => prev.filter((_, j) => j !== idx))
                        }
                      >
                        Remove
                      </Button>
                    ) : (
                      <span className="kr-mono-meta">Starter</span>
                    )}
                  </div>
                ))}
              </div>
            </details>

            {formError && <p role="alert">{formError}</p>}

            <div className="recommendation-actions">
              <Button
                type="submit"
                disabled={busy || !canCreate || !onCreateManual}
                title={!canCreate ? "Coach or Analyst role required" : undefined}
              >
                Create manual series
              </Button>
              {onReturn && (
                <Button onClick={onReturn} disabled={busy} variant="ghost">
                  Return to workspace
                </Button>
              )}
            </div>
            {!canCreate && (
              <p className="role-authority-hint">
                Read-only viewer role · open a shared workspace link from your team.
              </p>
            )}
          </form>
        </section>

        <section className="panel" aria-label="Synthetic rehearsal">
          <div className="section-kicker">SYNTHETIC REHEARSAL · GUIDED PRACTICE</div>
          <h2>Aurora vs Ember</h2>
          <p className="body-muted">
            Choose a fictional series with controlled replay disclosure, compare draft plans,
            and review each confirmed result.
          </p>
          <div className="kr-manual-form">
            <label className="planning-field">
              Rehearsal scenario
              <select
                value={fixtureId}
                onChange={(event) => setFixtureId(event.target.value)}
                disabled={busy || !canCreate}
              >
                <option value="connected-two-map-v1">Original two-map rehearsal</option>
                <option value="rehearsal-bo3-visible">Best of 3 · Team timer control</option>
                <optgroup label="First Selection · Best of 3">
                  <option value="rehearsal-first-selection-bo3">
                    First Selection · Red picks first
                  </option>
                  <option value="rehearsal-first-selection-unresolved">
                    First Selection · Draft priority unknown
                  </option>
                  <option value="rehearsal-first-selection-unknown-side">
                    First Selection · Map sides unknown
                  </option>
                </optgroup>
                {(
                  [
                    ["bo3", 3, "abc"],
                    ["bo5", 5, "abcdef"],
                  ] as const
                ).map(([format, maps, variants]) => (
                  <optgroup key={format} label={`Best of ${maps}`}>
                    {[...variants].map((id) => (
                      <option key={id} value={`rehearsal-${format}-${id}`}>
                        Best of {maps} · Scenario {id.toUpperCase()}
                      </option>
                    ))}
                  </optgroup>
                ))}
              </select>
            </label>
            <div className="recommendation-actions">
              <Button
                onClick={() => onCreate(fixtureId)}
                disabled={busy || !canCreate}
                title={!canCreate ? "Coach or Analyst role required" : undefined}
                variant="secondary"
              >
                Create synthetic series
              </Button>
            </div>
            <div className="prepare-maps" aria-label="Rehearsal maps">
              <div>
                <span>Map 1</span>
                <strong>Opening draft</strong>
                <small>Compare two legal compositions or draft turn by turn</small>
              </div>
              <div>
                <span>Later maps</span>
                <strong>Carryover draft</strong>
                <small>Confirmed picks leave both teams’ pools</small>
              </div>
            </div>
          </div>
        </section>
      </div>

      <section className="panel prepare-observer">
        <Icon name="eye" size={24} />
        <div>
          <h2>{hosted ? "Practice replay" : "Local retrospective"}</h2>
          <p>{hosted ? "Step through a fictional archive at your own pace." : "A verified local sample requires a source-enabled server."}</p>
        </div>
        <a className="button button-secondary" href={hosted ? "?workspace=timed-replay" : "?workspace=retrospective"}>
          {hosted ? "Open practice replay" : "Open observer"}
        </a>
      </section>
    </>
  );
}
