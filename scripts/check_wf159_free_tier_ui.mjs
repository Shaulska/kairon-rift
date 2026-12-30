// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
/** Hosted guest-to-coach walkthrough on isolated loopback HTTPS and PostgreSQL. */
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { randomBytes } from "node:crypto";
import { once } from "node:events";
import { mkdir, mkdtemp, rm, writeFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { createServer } from "node:net";
import { tmpdir } from "node:os";
import path from "node:path";
import { setTimeout as wait } from "node:timers/promises";
import { fileURLToPath } from "node:url";
import { checkStartup } from "./browser_theme.mjs";
import { minimumTextContrast } from "./browser_text_contrast.mjs";

// The one-game fixture cannot populate every band. Exercise the rendered
// WinRate markup on both surface types without changing its source data.
async function checkSapphireRates(page) {
  const floors = { low: 5.8, below: 5.2, even: 5.2, above: 5.2, high: 5.5 };
  const sample = page.locator(".matchups-table .matchups-rate").first();
  await expect(sample).toBeVisible();
  await sample.evaluate((rate, bands) => {
    for (const surface of ["kr-surface-z0", "kr-card-z1"]) {
      const panel = document.createElement("div");
      panel.className = surface;
      panel.dataset.rateProbe = "";
      for (const band of bands) {
        const node = rate.cloneNode(true);
        node.dataset.band = band;
        panel.append(node);
      }
      document.body.append(panel);
    }
  }, Object.keys(floors));
  try {
    const colors = new Set();
    for (const [band, floor] of Object.entries(floors)) {
      const [ratio, , , color] = await page.evaluate(minimumTextContrast,
        `[data-rate-probe] .matchups-rate[data-band="${band}"]`);
      assert.ok(ratio >= floor, `${band} contrast ${ratio} below ${floor}`);
      colors.add(color);
    }
    assert.equal(colors.size, 5, "All five Sapphire win-rate inks must be distinct");
    const [minimum] = await page.evaluate(minimumTextContrast, ".matchups-table .matchups-rate, .matchups-gold");
    assert.ok(minimum >= 4.5, "Matchup table contrast " + minimum);
  } finally {
    await page.locator("[data-rate-probe]").evaluateAll(nodes => nodes.forEach(node => node.remove()));
  }
}

const root = fileURLToPath(new URL("../", import.meta.url));
const { chromium, expect } = createRequire(new URL("../frontend/package.json", import.meta.url))("@playwright/test");
const out = path.join(root, ".test-artifacts", "wf159");
await mkdir(out, { recursive: true });
const probe = createServer().listen(0, "127.0.0.1");
await once(probe, "listening");
const { port } = probe.address();
await new Promise(resolve => probe.close(resolve));
const base = "https://127.0.0.1:" + port;
const dir = await mkdtemp(path.join(tmpdir(), "wf159-"));
const env = Object.fromEntries(Object.entries(process.env).filter(([k]) =>
  !/^(RIFT_|KAIRON_|DEMO_|RATE_LIMIT_|READ_ONLY_DEMO)/.test(k)));
env.RIFT_PUBLIC_FREE_TIER = "1";
const password = randomBytes(24).toString("hex");
const python = process.env.RIFT_PYTHON ?? path.join(root, ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
const server = spawn(python, ["-c", `
import json, subprocess, sys
from pathlib import Path
import uvicorn
from scripts.local_postgres import LocalPostgres
from rift_oracle.adapters.riot_catalog import DEFAULT_CACHE, refresh_catalog
from rift_oracle.hosted import create_hosted_app
from rift_oracle.hosted_store import HostedSettings, migrate, provision_active_member
from rift_oracle.kb_store import build_kb
from tests.adapters.test_phase_b2_kb_adapters import Catalog, edition, rows, source
from tests.catalog.test_riot_catalog import PublicFiles

folder, port, origin = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
cert, key = folder / "cert.pem", folder / "key.pem"
subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                "-subj", "/CN=127.0.0.1", "-keyout", key, "-out", cert], check=True, capture_output=True)
ids = "Ornn Vi Ahri Jinx Rakan Gnar Sejuani Orianna Ashe Nautilus Poppy Syndra Jhin Lulu Caitlyn".split()
ids += ["C" + str(i) for i in range(16, 21)]
data_file = edition(folder, "27.1")
data = json.loads(data_file.read_text())
data["data"] = {cid: dict(row, id=cid) for cid, row in zip(ids, data["data"].values())}
data_file.write_text(json.dumps(data))
records = list(rows("friendly", "LCK", "27.01"))
for row in records:
    for field, value in row.items():
        if field.startswith(("pick", "ban")) and value.startswith("C"):
            row[field] = ids[int(value[1:])-1]
kb = folder / "fixture.sqlite"
build_kb(kb, Catalog([data_file]), [source(folder, records)], synthetic=True)
catalog = DEFAULT_CACHE
if not catalog.is_file():
    catalog = folder / "catalog.sqlite"
    files = PublicFiles()
    files.rows = {cid: (str(i+1), cid) for i, cid in enumerate(ids)}
    refresh_catalog(catalog, fetch=files)
with LocalPostgres(folder / "pg") as pg:
    cfg = HostedSettings(url=pg.get_uri(), origin=origin, inbox=folder / "inbox", environment="test", build="0.1.0")
    migrate(cfg)
    provision_active_member(cfg, team_id="glacier", team_label="Glacier", organization_id="club",
                            organization_name="Club", email="coach@example.test", password=input(),
                            display_name="Test captain", role="COACH", grants=[])
    app = create_hosted_app(cfg, serve_static_dir=Path("frontend/dist"), catalog_path=catalog, kb_db_path=kb)
    uvicorn.run(app, host="127.0.0.1", port=port, ssl_keyfile=key, ssl_certfile=cert, access_log=False)
`, dir, String(port), base], { cwd: root, env, stdio: ["pipe", "ignore", "pipe"] });
server.stdin.end(password + "\n");
let log = "";
server.stderr.on("data", chunk => { log = (log + chunk.toString()).slice(-4096); });
const stopped = once(server, "close");
let browser;
const errors = [], layouts = [], guestRequests = [];
try {
  for (let i = 0; i < 300 && !log.includes("Uvicorn running") && server.exitCode === null; ++i) await wait(100);
  assert.ok(log.includes("Uvicorn running"), log);
  browser = await chromium.launch({ executablePath: process.env.RIFT_BROWSER_EXECUTABLE });
  const page = await browser.newPage({ ignoreHTTPSErrors: true, viewport: { width: 1440, height: 900 },
    reducedMotion: "reduce", permissions: ["clipboard-read", "clipboard-write"] });
  page.setDefaultTimeout(8000);
  let guest = true;
  page.on("pageerror", e => errors.push(e.message));
  page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
  page.on("response", r => { if (r.status() >= 400) errors.push([r.status(), new URL(r.url()).pathname]); });
  page.on("request", r => {
    const url = new URL(r.url());
    if (url.origin !== base) errors.push("Off-origin request");
    if (guest && url.pathname.startsWith("/v1/")) guestRequests.push(url.pathname);
  });
  const button = name => page.getByRole("button", { name, exact: true });
  const section = name => page.getByRole("region", { name, exact: true });
  const ready = section("Squad readiness");
  const checked = url => page.waitForResponse(r => r.url().endsWith(url) && r.status() === 200);
  const heading = name => page.getByRole("heading", { name, exact: true });
  const shot = name => page.screenshot({ path: path.join(out, name + ".png"), fullPage: true });
  async function layout(theme, width, zoom) {
    await page.setViewportSize({ width, height: 900 });
    await page.evaluate(z => { document.documentElement.style.zoom = String(z); }, zoom);
    await page.evaluate(() => document.fonts.ready);
    const metrics = await page.evaluate(() => {
      const main = document.querySelector("main");
      return {
        overflow: Math.max(document.documentElement.scrollWidth - innerWidth, main.scrollWidth - main.clientWidth),
        fonts: Array.from(document.fonts).filter(f => f.status === "loaded").map(f => f.family),
      };
    });
    const contrast = await page.evaluate(minimumTextContrast, ".clash-prep *, .kr-pro, .kr-subnav-tab, .kr-global-bar button, .legal-notice, .kr-product-footer .kr-product-links a");
    layouts.push({ theme, width, zoom, overflow: metrics.overflow, contrast });
    if ([1440, 390, 360, 320].includes(width)) await shot([theme, width, zoom].join("-"));
    assert.ok(metrics.overflow <= 1, JSON.stringify(layouts.at(-1)));
    for (const font of ["Kairon Rift Heading", "Plus Jakarta Sans", "IBM Plex Mono"])
      assert.ok(metrics.fonts.some(f => f.includes(font)), JSON.stringify(metrics.fonts));
  }
  await page.goto(base);
  await checkStartup(page, "dark");
  await checkStartup(page, "stale");
  await page.evaluate(() => localStorage.setItem("rift-oracle.theme.v1", "legacy"));
  await page.reload();
  await checkStartup(page);
  await button("Command palette").click();
  await expect(page.getByRole("option").first()).toBeVisible();
  await expect(page.getByRole("option").filter({ hasText: "Switch Theme" })).toHaveCount(0);
  await page.keyboard.press("Escape");
  await expect(heading("Clash")).toBeVisible();
  await expect(page.locator(".clash-risk")).toHaveText(Array(5).fill("Not started"));
  await expect(section("Own-team Riot sync")).toContainText("Production API Key");
  await expect(page.getByLabel("Riot ID", { exact: true })).toHaveCount(0);
  assert.ok(guestRequests.includes("/v1/clash/riot-sync/status"));
  await shot("empty");
  const thinPool = page.getByRole("searchbox", { name: "Add Bottom champion", exact: true });
  await thinPool.fill("Caitlyn");
  await thinPool.press("Enter");
  await expect(section("Bottom pool").locator(".clash-risk")).toHaveText("Critical gap");
  await expect(page.locator('.clash-risk[data-risk="EMPTY"]')).toHaveCount(4);
  await button("Reset").click();
  await expect(page.locator(".clash-risk")).toHaveText(Array(5).fill("Not started"));
  await expect(page.locator(".kr-product-footer .kr-product-links a")).toHaveCount(3);
  await expect(page.locator(".kr-product-footer .legal-notice")).toHaveText("Kairon Rift isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.");
  await Promise.all([checked("/v1/clash/pool-evaluate"), button("Load sample Clash 5-stack").click()]);
  await expect(ready).toContainText("Flex collision");
  await expect(section("Bottom pool")).toContainText("Ban vulnerable");
  await expect(page.locator(".clash-pick .matchups-rate").first()).toBeVisible();
  await expect(page.locator(".clash-lane")).toHaveCount(5);
  await button("Copy 5-Role Clash Brief").click();
  await expect(ready).toContainText("5-role brief copied");
  const text = await page.evaluate(() => navigator.clipboard.readText());
  for (const s of ["Glacier Five", "Rowan", "Jinx", "Ban alert", "Draft checklist"]) assert.ok(text.includes(s));
  await page.evaluate(() => { window.print = () => { document.body.dataset.printRequested = "true"; }; });
  await button("Print Brief").click();
  await expect(page.locator("body")).toHaveAttribute("data-print-requested", "true");
  await page.emulateMedia({ media: "print" });
  await expect(page.locator(".clash-print")).toBeVisible();
  await expect(page.locator(".clash-toolbar")).toBeHidden();
  await page.emulateMedia({ media: "screen" });
  await page.reload();
  await expect(ready).toContainText("Flex collision");
  for (const theme of ["stale", "dark"]) {
    await checkStartup(page, theme);
    for (const width of [1440, 1280, 1024, 820, 768, 390, 360, 320]) await layout(theme, width, 1);
    await layout(theme, 1440, 2);
    await page.evaluate(() => document.documentElement.style.zoom = "");
  }
  await page.emulateMedia({ forcedColors: "active" });
  await expect(button("Open primary comp in Draft Forge")).toBeVisible();
  await shot("forced-colors");
  await page.emulateMedia({ forcedColors: "none" });
  await page.getByLabel("Bottom Jhin tier").selectOption("COMFORT");
  await expect(section("Bottom pool").locator(".clash-risk")).toHaveText("Ready");
  await page.getByRole("combobox", { name: "Format", exact: true }).selectOption("AMATEUR_BO3_FEARLESS");
  await expect(section("Top pool")).toContainText("3/5 ready");
  const picker = page.getByRole("searchbox", { name: "Add Bottom champion", exact: true });
  await picker.fill("Caitlyn");
  await picker.press("Enter");
  await expect(section("Bottom pool")).toContainText("4/5 ready");
  await button("Remove Caitlyn from Bottom").click();
  await expect(section("Bottom pool")).toContainText("3/5 ready");
  await page.locator(".clash-bans summary").click();
  const targetBan = page.getByRole("searchbox", { name: "Enemy target bans", exact: true });
  await targetBan.fill("Ornn");
  await targetBan.press("Enter");
  await expect(section("Top pool")).toContainText("2 left");
  await page.locator(".clash-bans").getByRole("button", { name: "Ornn" }).click();
  await expect(section("Top pool")).toContainText("1 left");
  const forgeResponse = page.waitForResponse(r => r.url().endsWith("/v1/draft-forge/evaluate") &&
    r.status() === 200 && r.request().postDataJSON().ally_slots.length === 5);
  await button("Open primary comp in Draft Forge").click();
  const forge = await (await forgeResponse).json();
  assert.deepEqual(forge.locked.map(s => s.champion_id), ["Ornn", "Vi", "Ahri", "Jinx", "Rakan"]);
  await expect(section("Draft Forge workbench")).toContainText("Sandbox mode");
  await expect(page.locator(".forge-pick-order")).toHaveCount(5);
  await expect(page.locator("#forge-tab-playbooks")).toHaveCount(0);
  await shot("forge");
  await button("Intel").click();
  await expect(section("Tier-1 Pro Knowledge Base")).toContainText("TIER1_MAJOR_ONLY");
  await button("Matchups").click();
  await expect(section("Matchup table")).toBeVisible();
  await checkStartup(page, "stale");
  await checkSapphireRates(page);
  await checkStartup(page, "dark");
  await button("2v2 Duo").click();
  await expect(section("Matchup table")).toBeVisible();
  await page.getByRole("button", { name: "Scouting Pro", exact: true }).click();
  await expect(section("Pro Team Workspaces")).toBeVisible();
  await section("Pro Team Workspaces").getByRole("button", { name: "Team sign-in" }).click();
  await expect(section("Hosted team sign-in")).toBeVisible();
  await button("Back to Free Tier").click();
  for (const label of ["Scrims", "Playbook", "Draft", "Plan", "Replay", "Review", "Research"]) {
    await button("Command palette").click();
    const command = page.getByRole("option").filter({ has: page.getByText(label, { exact: true }) });
    await expect(command.locator(".kr-palette-meta")).toHaveText("Pro");
    await command.click();
    await expect(section("Pro Team Workspaces")).toContainText(label);
  }
  for (const [view, title] of Object.entries({ meta: "Meta", matchups: "Matchups", forge: "Draft Forge", clash: "Clash" })) {
    await page.goto(base + "/?view=" + view);
    await expect(heading(title).first()).toBeVisible();
    await expect(page.locator({ meta: ".kb", matchups: ".matchups-panel", forge: ".forge", clash: ".clash-prep" }[view]).first()).toBeVisible();
  }
  await button("Team sign-in").click();
  await expect(section("Hosted team sign-in")).toBeVisible();
  await page.goto(base + "/?signin=1");
  await expect(section("Hosted team sign-in")).toBeVisible();
  for (const theme of ["stale", "dark"]) {
    await checkStartup(page, theme);
    for (const width of [360, 1440]) {
      await page.setViewportSize({ width, height: 900 });
      await shot("after-" + theme + width);
    }
  }
  assert.deepEqual(guestRequests.filter(p => !/^\/v1\/(auth\/me$|catalog\/|kb\/|patch-regimes$|clash\/pool-evaluate$|clash\/riot-sync\/status$|draft-forge\/evaluate$)/.test(p)), []);
  guest = false;
  await page.locator("input[name=email]").fill("coach@example.test");
  await page.locator("input[name=password]").fill(password);
  await button("Sign in").click();
  await expect(page.getByTestId("staff-identity")).toContainText("COACH");
  await button("Start Game 2 practice").click();
  await expect(button("Set starting five")).toBeVisible();
  await page.getByTestId("staff-identity").click();
  await button("Sign out").click();
  await expect(heading("Clash")).toBeVisible();
  await expect(ready).toContainText("Flex collision");
  assert.equal(new URL(page.url()).searchParams.has("workspace"), false);
  await button("Reset").click();
  await expect(page.locator(".clash-risk")).toHaveText(Array(5).fill("Not started"));
  // Exercise the signed-in overlay with a fictional API projection, never a live provider.
  await button("Team sign-in").click();
  await page.locator("input[name=email]").fill("coach@example.test");
  await page.locator("input[name=password]").fill(password);
  await button("Sign in").click();
  await expect(page.getByTestId("staff-identity")).toContainText("COACH");
  const linked = [];
  const deleted = [];
  await page.route("**/v1/clash/riot-sync/status", route => route.fulfill({ json: {
    sync_enabled: true, status: "ACTIVE", supported_queues: [420, 440, 700], cache_ttl_days: 30,
    own_team_consent_required: true, rso_status: "PLANNED_ON_PRODUCTION_APPROVAL",
  }}));
  await page.route("**/v1/clash/riot-links**", route => {
    const req = route.request();
    const url = new URL(req.url());
    assert.equal(req.headers()["x-playbook-team"], "glacier");
    if (req.method() === "GET") return route.fulfill({ json: { links: linked } });
    const now = new Date().toISOString();
    if (req.method() === "DELETE") {
      deleted.push(url.pathname);
      return route.fulfill({ json: { deleted_count: linked.splice(0).length, deleted_at_utc: now } });
    }
    assert.equal(url.pathname, "/v1/clash/riot-links/sync");
    assert.deepEqual(req.postDataJSON(), { role: "TOP", platform: "euw1", game_name: "Pilot", tag_line: "TES",
      consent_confirmed: true, consent_scope: "OWN_TEAM_PREP" });
    const expires = new Date(Date.now() + 30 * 86400000).toISOString();
    const link = { link_id: "test-link", role: "TOP", platform: "euw1", riot_id_display: "Pilot#TES",
      consent_recorded_at_utc: now, synced_at_utc: now, expires_at_utc: expires,
      summary: { source: "RIOT_OWN_TEAM_OPT_IN", queues_included: [420,440,700], window_days: 30,
        synced_at_utc: now, expires_at_utc: expires, predictive_model_status: "MODEL_NOT_ADMITTED",
        matches_sampled: 10, unresolved_champions: 0, catalog_version: null, active_clash_team: null,
        tournaments: [{ theme: "Pilot Cup", start_time_ms: Date.now() + 86400000 }],
        champions: ["Ornn", "Gnar"].map(champion_id => ({ champion_id, tier: "SIGNATURE", mastery_rank: 1,
          mastery_level: 9, mastery_points: 3200, last_play_time_ms: null, recent_games: 5 })) } };
    linked.push(link);
    return route.fulfill({ json: link });
  });
  await page.goto(base + "/?view=clash");
  await page.getByRole("searchbox", { name: "Add Top champion", exact: true }).fill("Ornn");
  await page.getByRole("searchbox", { name: "Add Top champion", exact: true }).press("Enter");
  await page.locator(".clash-sync summary").first().press("Enter");
  const consent = page.getByRole("checkbox", { name: /explicitly consented/ });
  const submit = button("Sync Own-Team Pool");
  async function syncPlayer() {
    await expect(consent).not.toBeChecked();
    await page.getByLabel("Riot ID", { exact: true }).fill("Pilot#TES");
    await expect(submit).toBeDisabled();
    await consent.check();
    await submit.click();
    await expect(section("Top pool")).toContainText("2/3 ready");
    await expect(section("Top pool")).toContainText("Riot 30d + Mastery");
    await expect(page.getByLabel("Top Ornn tier")).toHaveValue("COMFORT");
    await expect(section("Own-team Riot sync")).toContainText("Pilot Cup");
    const local = await page.evaluate(() => localStorage.getItem("kairon-rift.clash-prep.v1"));
    assert.ok(local.includes("Ornn") && !/Gnar|Pilot|test-link/.test(local));
  }
  await syncPlayer();
  for (const theme of ["stale", "dark"]) {
    await checkStartup(page, theme);
    for (const width of [1440, 320]) await layout("linked-" + theme, width, 1);
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  await button("Remove Gnar from Top").click();
  await expect(section("Top pool")).toContainText("1/3 ready");
  await button("Restore hidden Riot picks").click();
  await expect(section("Top pool")).toContainText("2/3 ready");
  await button("Unlink & Delete Riot Data").click();
  await expect(section("Top pool")).toContainText("1/3 ready");
  await syncPlayer();
  await button("Delete all linked Riot data").click();
  await expect(section("Top pool")).toContainText("1/3 ready");
  await expect(section("Own-team Riot sync")).not.toContainText("Pilot");
  assert.deepEqual(deleted, ["/v1/clash/riot-links/test-link", "/v1/clash/riot-links"]);
  console.log("PASS signed-in fixture consent, manual priority, private overlay, single and team deletion");
  assert.deepEqual(errors, []);
  const min = Math.min(...layouts.map(m => m.contrast[0]));
  assert.ok(min >= 4.5, JSON.stringify(layouts.find(m => m.contrast[0] === min)));
  console.log("PASS HOSTED_TEAM guest, pool stress, brief, Forge, Meta, Matchups, Pro gate, COACH practice, logout");
  console.log(JSON.stringify({ layouts: layouts.length, maxOverflow: Math.max(...layouts.map(m => m.overflow)),
    minContrast: min, errors, chromium: browser.version() }));
} finally {
  await writeFile(path.join(out, "layouts.json"), JSON.stringify({ layouts, errors }, null, 2));
  await browser?.close();
  if (server.exitCode === null) server.kill("SIGINT");
  await stopped;
  await rm(dir, { recursive: true, force: true });
}
