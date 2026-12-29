// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { useEffect, useState, type FormEvent } from "react";
import type {
  AuthStatusResponse, RiotClashLinkView as Link, RiotClashLinkSyncRequest as SyncRequest,
  RiotClashSyncStatusResponse, RiotClashLinksResponse,
} from "../../contracts/generated/http";
import { actorHeaders, ApiError, requestData } from "./api";
import { lanes, roleOrder } from "./RoleMark";
import { Button } from "./WorkspaceUi";

const platforms: Link["platform"][] = [
  "euw1", "eun1", "na1", "br1", "la1", "la2", "tr1", "ru", "kr", "jp1", "oc1", "ph2", "sg2", "th2", "tw2", "vn2",
];
const path = "/v1/clash/riot-links";
const date = (value: string | number) => new Date(value).toLocaleString();

export function RiotClashSync({ auth, sample, links, setLinks, onAuthError }: {
  auth: AuthStatusResponse | null;
  sample: boolean;
  links: Link[];
  setLinks: (rows: Link[]) => void;
  onAuthError: (error: unknown) => void;
}) {
  const [status, setStatus] = useState<RiotClashSyncStatusResponse>();
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  const [confirmed, setConfirmed] = useState(false);
  const [message, setMessage] = useState("");
  const member = auth?.authenticated && auth.principal &&
    (auth.auth_mode === "LOCAL_LOOPBACK" || auth.principal.team_id) ? auth : null;
  const canEdit = member?.principal?.role === "COACH" || member?.principal?.role === "ANALYST";
  const actor = member?.principal?.actor_id;
  const team = member?.principal?.team_id;

  function fail(err: unknown) {
    if (err instanceof ApiError && err.status === 401) {
      setLinks([]);
      onAuthError(err);
    }
    setError(err instanceof ApiError && err.status ? err.message : "Riot sync unavailable. Manual preparation still works.");
  }
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    async function load() {
      setBusy(true);
      setMessage("");
      setError("");
      try {
        const capability = await requestData("/v1/clash/riot-sync/status", undefined, signal);
        if (!signal.aborted) setStatus(capability);
        // Unlink remains available even when an operator disables refresh.
        if (member) {
          const data: RiotClashLinksResponse = await requestData(path, undefined, signal, actorHeaders(member));
          if (!signal.aborted) setLinks(data.links);
        }
      } catch (err) {
        if (!signal.aborted) fail(err);
      } finally {
        if (!signal.aborted) setBusy(false);
      }
    }
    void load();
    return () => controller.abort();
  }, [actor, team, retry]);
  useEffect(() => {
    if (!links.length) return;
    const delay = Math.min(...links.map(l => Date.parse(l.expires_at_utc))) - Date.now();
    // A 30-day TTL exceeds the browser's maximum single timeout.
    const timer = window.setTimeout(() => setLinks(links.filter(l => Date.parse(l.expires_at_utc) > Date.now())),
      Math.max(0, Math.min(delay, 86400000)));
    return () => clearTimeout(timer);
  }, [links, setLinks]);

  async function change(body?: SyncRequest, id?: string) {
    if (busy || !member || !canEdit) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      if (body) {
        const link: Link = await requestData(path + "/sync", { ...body }, undefined, actorHeaders(member));
        setLinks([...links.filter(row => row.link_id !== link.link_id && Date.parse(row.expires_at_utc) > Date.now()), link]);
        setMessage(lanes[link.role].name + " pool synced. Manual picks take priority.");
      } else {
        await requestData(id ? path + "/" + id : path, undefined, undefined, actorHeaders(member), "DELETE");
        setLinks(id ? links.filter(row => row.link_id !== id) : []);
        setMessage("Linked Riot data deleted. Your manual picks are unchanged.");
      }
    } catch (err) {
      fail(err);
    } finally {
      setBusy(false);
      setConfirmed(false);
    }
  }
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!confirmed || busy) return;
    const form = event.currentTarget;
    const data = new FormData(form);
    const [game_name, tag_line] = String(data.get("riotId")).trim().split("#");
    void change({
      role: data.get("lane") as Link["role"], platform: data.get("platform") as Link["platform"],
      game_name, tag_line, consent_confirmed: true, consent_scope: "OWN_TEAM_PREP",
    });
    form.reset();
  }
  const active = status?.status === "ACTIVE";
  return <section className="clash-sync" aria-label="Own-team Riot sync">
    {status && !active && <p><strong>Opt-in Own-Team Riot Sync</strong> requires Riot Production API Key &amp; RSO approval.
      You can enter picks and rehearse bans manually.</p>}
    <p>Only sync consenting teammates for pre-game Clash or amateur preparation.</p>
    {active && !member && <p>Sign in with your team to view consenting players’ Riot pools.</p>}
    {active && member && !canEdit && <p>Own-team Riot pools · Read only</p>}
    {active && canEdit && !sample && <details>
      <summary>Link Own-Team Riot ID</summary>
      <form onSubmit={submit} autoComplete="off" className="clash-link-form">
        <div className="clash-toolbar" onChange={() => setConfirmed(false)}>
          <label>Role<select name="lane" disabled={busy}>{roleOrder.map(r =>
            <option key={r} value={r}>{lanes[r].name}</option>)}</select></label>
          <label>Riot ID<input required name="riotId" placeholder="GameName#TagLine" maxLength={22}
            pattern="[^#]{1,16}#[^#]{1,5}" disabled={busy} /></label>
          <label>Platform<select name="platform" disabled={busy}>{platforms.map(p =>
            <option key={p} value={p}>{p.toUpperCase()}</option>)}</select></label>
        </div>
        <p>Shared with this team for 30 days. Refresh after ten minutes with the same ID and role.
          Unlink before changing players. Riot Sign On is pending.</p>
        <label className="clash-consent"><input type="checkbox" checked={confirmed} required disabled={busy}
          onChange={e => setConfirmed(e.target.checked)} />
          I confirm this player explicitly consented to link their Riot ID for our team's pre-game Clash/amateur preparation.</label>
        <Button type="submit" disabled={busy || !confirmed}>Sync Own-Team Pool</Button>
      </form>
    </details>}
    <details>
      <summary>Data and permissions</summary>
      <p>Riot sources · Account-V1 · Mastery-V4 · Match-V5 · Clash-V1</p>
      <p>Availability · <code>/v1/clash/riot-sync/status</code> · Team links · <code>{path}</code></p>
    </details>
    {sample && (canEdit && active || links.length > 0) && <p>Reset the sample to use your team’s Riot pools.</p>}
    {links.map(link => {
      const { active_clash_team: clash, tournaments, matches_sampled, unresolved_champions } = link.summary;
      const next = tournaments.find(t => t.start_time_ms > Date.now());
      return <div key={link.link_id} className="clash-row">
        <strong>{lanes[link.role].name} · {link.riot_id_display} · {link.platform.toUpperCase()}</strong>
        <span>{matches_sampled} games sampled · Synced {date(link.synced_at_utc)} · Expires {date(link.expires_at_utc)}</span>
        {!!unresolved_champions && <span>{unresolved_champions} missing from the catalog</span>}
        {clash && <span>{clash.name} · Tier {clash.tier} · {clash.position} · {clash.member_count} members</span>}
        {next && <strong className="clash-tag">{next.theme} · {date(next.start_time_ms)}</strong>}
        {canEdit && <Button variant="secondary" disabled={busy} onClick={() => change(undefined, link.link_id)}>
          Unlink &amp; Delete Riot Data</Button>}
      </div>;
    })}
    {!!links.length && <details>
      <summary>How Riot picks enter your pool</summary>
      <p>Up to 20 Solo/Duo, Flex and Clash games across all roles in the 30 days before sync.
        Signature needs five games, or three with mastery level seven or higher. Comfort needs two games,
        or one with top-five mastery. Other picks are practicing. Check role fit with the player.
        Each role keeps manual picks first, then observed tiers up to 12 total.
        Removing a Riot pick hides it for this session. Unlink to delete the player’s data.</p>
    </details>}
    {canEdit && !!links.length && <Button disabled={busy} variant="ghost" onClick={() => change()}>Delete all linked Riot data</Button>}
    {(busy || message) && <p role="status">{busy ? "Checking Riot data…" : message}</p>}
    {error && <div role="alert">{error} <Button variant="secondary" disabled={busy} onClick={() => setRetry(n => n + 1)}>
      Reload Riot status</Button></div>}
  </section>;
}
