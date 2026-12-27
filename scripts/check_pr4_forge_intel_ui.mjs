/** PR 4 E2E Suite: Draft Forge 3-Col 100dvh Workbench, Matchups 1v1/2v2 -> Forge Handoff, 3-Cohort Scouting + Early Game Tabs, BYOD CSV Quarantine & Responsive Contrast Audit. */
import assert from 'node:assert/strict';
import { execFileSync, spawn } from 'node:child_process';
import { once } from 'node:events';
import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { createServer } from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { setTimeout as wait } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';
import { minimumTextContrast } from './browser_text_contrast.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const requireFrontend = createRequire(path.join(root, 'frontend/package.json'));
const { chromium, expect } = requireFrontend('@playwright/test');

const artifacts = path.join(root, '.test-artifacts', 'pr4');
await mkdir(artifacts, { recursive: true });
const reportPath = path.join(artifacts, 'pr4-ui-report.json');

const probe = createServer().listen(0, '127.0.0.1');
await once(probe, 'listening');
const { port } = probe.address();
await new Promise((resolve) => probe.close(resolve));
const base = `http://127.0.0.1:${port}`;

const tempDir = await mkdtemp(path.join(os.tmpdir(), 'kairon-pr4-ui-'));
const env = { ...process.env };
for (const key of Object.keys(env)) if (key.startsWith('RIFT_')) delete env[key];
const python =
  process.env.RIFT_PYTHON ??
  path.join(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');

env.RIFT_OPS_STATE_DIR = path.join(tempDir, 'ops');
env.RIFT_KB_DB_PATH = path.join(tempDir, 'pr4-matchups.sqlite');

execFileSync(
  python,
  [
    '-c',
    `
import os
from pathlib import Path
from tests.backend.test_pr4_intel_and_adapters import _build_matchups_kb_with_soloq
built = _build_matchups_kb_with_soloq(Path(os.environ["RIFT_KB_DB_PATH"]).parent)
assert built == Path(os.environ["RIFT_KB_DB_PATH"])
from rift_oracle.ops_runner import OpsRunner
analyzer = OpsRunner(os.environ["RIFT_OPS_STATE_DIR"]).patch_analyzer
analyzer.register_snapshot(build="27.01.1", observed_at_utc="2027-01-01T00:00:00Z", champions={})
`,
  ],
  { cwd: root, env },
);

const server = spawn(
  python,
  ['scripts/dev.py', '--port', String(port), '--data-dir', path.join(tempDir, 'pg')],
  { cwd: root, env, stdio: ['ignore', 'pipe', 'pipe'] },
);
const stopped = once(server, 'close');
let serverLog = '';
server.stderr.on('data', (chunk) => {
  serverLog = (serverLog + chunk.toString()).slice(-8192);
});
server.stdout.on('data', (chunk) => {
  serverLog = (serverLog + chunk.toString()).slice(-8192);
});

const checks = [];
const pageErrors = [];
const consoleErrors = [];
const screenshots = [];
const layoutAudit = [];
let browser;

async function waitServerReady() {
  for (let i = 0; i < 200 && !serverLog.includes(`Uvicorn running on ${base}`); i += 1) {
    if (server.exitCode !== null) break;
    await wait(100);
  }
  assert.ok(serverLog.includes(`Uvicorn running on ${base}`), `Server failed to start:\n${serverLog}`);
}

async function setTheme(page, theme) {
  const toggle = page.getByRole('button', { name: 'Dark theme', exact: true });
  const isDark = (await toggle.getAttribute('aria-pressed')) === 'true';
  if (isDark !== (theme === 'dark')) {
    await toggle.click();
  }
  await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
}

async function snap(page, filename) {
  const target = path.join(artifacts, filename);
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: target, fullPage: false });
  screenshots.push(`.test-artifacts/pr4/${filename}`);
}

async function auditViewportAndContrast(page, label, selector, { width, height = 900, theme, zoom = 100 }) {
  await page.setViewportSize({ width, height });
  await setTheme(page, theme);
  await page.evaluate((z) => {
    document.documentElement.style.zoom = z === 100 ? '' : `${z}%`;
    window.scrollTo(0, 0);
  }, zoom);
  await page.evaluate(() => document.fonts.ready);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  const contrastSample = await page.evaluate(minimumTextContrast, selector);
  const minContrast = contrastSample[0];
  layoutAudit.push({ label, width, height, theme, zoom, overflow, minContrast });
  assert.ok(overflow <= 1, `${label} (${width}px ${theme} ${zoom}%): overflow=${overflow}px`);
  assert.ok(
    minContrast >= 4.5,
    `${label} (${width}px ${theme} ${zoom}%): minContrast=${minContrast.toFixed(2)} ${JSON.stringify(contrastSample)}`,
  );
  if (zoom !== 100) {
    await page.evaluate(() => {
      document.documentElement.style.zoom = '';
    });
  }
}

try {
  await waitServerReady();
  browser = await chromium.launch({
    headless: true,
    ...(process.env.RIFT_BROWSER_EXECUTABLE ? { executablePath: process.env.RIFT_BROWSER_EXECUTABLE } : {}),
  });

  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  page.setDefaultTimeout(10000);
  page.on('pageerror', (err) => pageErrors.push(err.message));
  page.on('console', (msg) => {
    if (msg.type() === 'error') consoleErrors.push(msg.text());
  });
  await page.route('**/*', (route) =>
    new URL(route.request().url()).origin === base ? route.continue() : route.abort(),
  );
  await page.emulateMedia({ reducedMotion: 'reduce' });

  await page.goto(base, { waitUntil: 'networkidle' });
  await page.getByRole('button', { name: 'Create synthetic series', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Fill legal fixture draft', exact: true })).toBeVisible();

  // =========================================================================
  // 1. Draft Forge 3-Column 100dvh Workbench + Keep-Alive + 4 Drawer Tabs
  // =========================================================================
  await page.getByRole('button', { name: 'Draft & Playbooks', exact: true }).click();
  const forge = page.getByRole('region', { name: 'Draft Forge workbench' });
  await expect(forge).toBeVisible();
  await expect(forge.locator('.kr-canvas-dotgrid')).toBeVisible();

  // Verify 3-column layout and zero outer page scrollbars at 1440x900 and 1280x720.
  for (const [w, h] of [
    [1440, 900],
    [1280, 720],
  ]) {
    await page.setViewportSize({ width: w, height: h });
    const metrics = await forge.evaluate((rootEl) => {
      const grid = rootEl.querySelector('.forge-grid');
      const cols = new Set([...grid.children].map((c) => Math.round(c.getBoundingClientRect().left))).size;
      const outerOverflowY = document.documentElement.scrollHeight - window.innerHeight;
      const outerOverflowX = document.documentElement.scrollWidth - window.innerWidth;
      return { cols, outerOverflowY, outerOverflowX };
    });
    assert.equal(metrics.cols, 3, `Expected 3 columns at ${w}x${h}, got ${metrics.cols}`);
    assert.ok(metrics.outerOverflowY <= 1, `Expected zero outer Y scrollbar at ${w}x${h}, got ${metrics.outerOverflowY}`);
    assert.ok(metrics.outerOverflowX <= 1, `Expected zero outer X scrollbar at ${w}x${h}, got ${metrics.outerOverflowX}`);
  }
  await page.setViewportSize({ width: 1440, height: 900 });

  await page.setViewportSize({width:1222, height:666});
  await page.evaluate(() => document.fonts.ready);
  const railItem = forge.locator('.forge-rail-item').first();
  await expect(railItem.locator('.forge-slot-btn')).toBeEnabled();
  await expect(railItem).toBeInViewport({ratio: 1});
  await page.setViewportSize({width:1440, height:900});
  const filters = forge.locator('.forge-filters summary');
  await expect(filters).toContainText('All Tier 1');
  await expect(filters).toContainText('Latest');
  const filter = forge.getByRole("group", {name:"Role filter"});
  for (const [label, lane] of [["Top","TOP"],["Jungle","JUNGLE"],["Middle","MIDDLE"],["Bottom","BOTTOM"],["Support","SUPPORT"]]) {
    const icon = filter.getByRole("button", {name:label,exact:true});
    await expect(icon.locator("[data-lane]")).toHaveAttribute("data-lane", lane);
  }
  await filter.getByRole("button",{name:"Jungle"}).press("Space");
  await expect(filters).toContainText('Target: Jungle');
  await filters.press('Enter');
  await expect(forge.getByRole("combobox",{name:"Target role",exact:true})).toHaveValue("JUNGLE");
  await filters.press('Enter');
  await filter.getByRole("button",{name:"Top",exact:true}).press("Space");
  await filter.getByRole("button",{name:"All",exact:true}).press("Space");

  // Pin champion C01 and add to Top; verify pin & tree persist across contour switch (Keep-Alive).
  const pinC01 = forge.getByRole('button', { name: 'Pin C01', exact: true });
  await pinC01.click();
  await expect(forge.getByRole('button', { name: 'Unpin C01', exact: true })).toBeVisible();
  await forge.getByRole('button', { name: 'Slot pinned C01', exact: true }).click();
  await expect(forge.getByRole('button', { name: 'Remove C01', exact: true })).toBeVisible();

  // Exercise all 4 Forge contextual drawer tabs.
  await forge.getByRole('tab', { name: 'Patch Delta', exact: true }).click();
  await expect(forge.locator('#forge-panel-patch')).toBeVisible();
  await expect(forge.locator('#forge-panel-patch')).toContainText('27.01');

  await forge.getByRole('tab', { name: 'Opponent & SoloQ', exact: true }).click();
  await expect(forge.locator('#forge-panel-opponent')).toBeVisible();
  await forge.getByRole('combobox', { name: 'Opponent', exact: true }).selectOption('WORKSPACE_SCOUTING');
  const scoutingTeamSelect = forge.getByRole('combobox', { name: 'Scouting opponent team', exact: true });
  await expect(scoutingTeamSelect).toBeVisible();
  await scoutingTeamSelect.selectOption('team-ember');
  await expect(forge.locator('#forge-panel-opponent')).toContainText('PRO_PLAYER_SOLOQ');
  await expect(forge.locator('#forge-panel-opponent')).toContainText('PRIVATE_CLUB_SCRIM');

  await forge.getByRole('tab', { name: 'Playbooks', exact: true }).click();
  await expect(forge.locator('#forge-panel-playbooks')).toBeVisible();
  await expect(forge.getByRole('button', { name: 'Save comfort', exact: true })).toBeVisible();

  await forge.getByRole('tab', { name: 'Ask Kairon', exact: true }).click();
  await expect(forge.locator('#forge-panel-ask')).toBeVisible();
  await expect(forge.locator('#forge-panel-ask')).toContainText('Ask Kairon');

  await forge.getByRole('tab', { name: 'Opponent & SoloQ', exact: true }).click();
  await setTheme(page, 'dark');
  await snap(page, 'forge-3col-1440-dark.png');
  await setTheme(page, 'light');
  await snap(page, 'forge-3col-1440-light.png');

  // Switch contour and back: verify Keep-Alive preserved C01 in tree & C01 pin!
  await page.getByRole('button', { name: 'Meta & Intel', exact: true }).click();
  await page.getByRole('button', { name: 'Draft & Playbooks', exact: true }).click();
  await expect(forge.getByRole('button', { name: 'Remove C01', exact: true })).toBeVisible();
  await expect(forge.getByRole('button', { name: 'Unpin C01', exact: true })).toBeVisible();
  checks.push('Draft Forge 3-col 100dvh workbench, dot-grid, pin persistence, Keep-Alive & 4 drawer tabs');

  // =========================================================================
  // 2. Matchups 1v1 & 2v2 Explorer + Test in Draft Forge -> Handoff
  // =========================================================================
  await page.getByRole('button', { name: 'Meta & Intel', exact: true }).click();
  await page.getByRole('button', { name: 'Matchups 1v1 & 2v2', exact: true }).click();
  const matchups = page.getByRole('region', { name: 'Matchups 1v1 and 2v2 explorer' });
  await expect(matchups).toBeVisible();
  const lanes = matchups.getByRole("group",{name:"Lane selector"});
  await expect(lanes.getByRole("button")).toHaveCount(5);
  await expect(lanes.getByRole("button",{name:"Top",exact:true})).toHaveAttribute("aria-pressed","true");
  await matchups.getByText("Source and calculation",{exact:true}).press("Enter");
  await expect(matchups.locator(".matchups-provenance .matchups-mono-line")).toBeVisible();
  await expect(matchups).toContainText('the weight of 10 games');
  await expect(matchups).toContainText('PRO_STAGE');
  await expect(matchups).toContainText('TIER1_MAJOR_ONLY');
  await matchups.getByText("Source and calculation",{exact:true}).press("Enter");
  await expect(matchups).toContainText('C1');
  await expect(matchups).toContainText('C6');

  async function checkChampionLayout(row, count) {
    await expect(row.locator('.matchups-champ-chip strong')).toHaveCount(count);
    const layout = await row.locator('.matchups-pair-cell').evaluate(pair => {
      const center = el => {
        const r = el.getBoundingClientRect();
        return r.x + r.width / 2;
      };
      const portraits = [...pair.querySelectorAll('.champ-portrait')];
      const middle = center(pair.querySelector('.matchups-vs-tag'));
      return {
        sizes: portraits.map(el => [el.offsetWidth, el.offsetHeight]),
        weights: [...pair.querySelectorAll('strong')].map(el => Number(getComputedStyle(el).fontWeight)),
        offset: Math.abs(middle - center(pair)),
        symmetry: Math.abs(middle - (center(portraits[0]) + center(portraits[portraits.length / 2])) / 2),
      };
    });
    assert.ok(layout.sizes.every(([w, h]) => w === 60 && h === 60));
    assert.ok(layout.weights.every(weight => weight >= 700));
    assert.ok(layout.offset <= 1 && layout.symmetry <= 1, JSON.stringify(layout));
    await expect(row).not.toContainText(/\b[mn]\s*=/);
  }
  await checkChampionLayout(matchups.locator('tbody tr').first(), 2);
  // Expand 1v1 row and inspect sample matches + honest unavailable flags + separate PRO_PLAYER_SOLOQ.
  await matchups.locator('.matchups-detail-btn').first().click();
  await expect(matchups).toContainText('Sample Tier-1 Pro Matches');
  await expect(matchups).toContainText('NOT_AVAILABLE_IN_KB');
  await expect(matchups).toContainText('PRO_PLAYER_SOLOQ');
  await expect(matchups).toContainText('3078');

  await setTheme(page, 'dark');
  await snap(page, 'matchups-1440-dark.png');
  async function checkMobileResults(width, count) {
    await page.setViewportSize({width, height:844});
    const region = matchups.locator('.matchups-table-scroll');
    const row = region.locator('tbody tr').first();
    await expect(row.locator('.matchups-champ-chip')).toHaveCount(count);
    await expect(row.locator('.matchups-stat-label')).toHaveCount(4);
    await checkChampionLayout(row, count);
    const rates = region.locator('tbody tr:not(.matchups-detail-row) .matchups-rate');
    await expect(rates).toHaveText(['60.0%', '53.3%', '40.0%', '46.7%']);
    const bands = await rates.evaluateAll(nodes => nodes.map(node => node.dataset.band));
    assert.deepEqual(bands, ['high', 'above', 'low', 'below']);
    assert.equal(await rates.evaluateAll(nodes => new Set(nodes.map(node => getComputedStyle(node).color)).size), 4);
    await expect(row.locator('.matchups-gold')).toHaveAttribute('data-sign', '1');
    await expect(region.locator('tbody tr:not(.matchups-detail-row)').last().locator('.matchups-gold')).toHaveCount(0);
    await row.evaluate(el => el.scrollIntoView({block:'start'}));
    await expect(row.locator('.matchups-forge-btn')).toBeInViewport({ratio:1});
    await expect(row.locator('.matchups-detail-btn')).toBeInViewport({ratio:1});
    assert.ok(await region.evaluate(el => el.scrollWidth <= el.clientWidth + 1),
      'Matchup details or row actions overflow the results pane at ' + width);
  }
  await checkMobileResults(390,2);
  await matchups.locator('.matchups-detail-btn').first().press('Enter');
  await expect(matchups.locator('.matchups-detail-row')).toHaveCount(0);

  // Switch to 2v2 Duo mode and click "Test in Draft Forge ->".
  await matchups.getByRole('button', { name: '2v2 Duo', exact: true }).click();
  await expect(lanes.getByRole("button",{name:"Bot + Sup (2v2)",exact:true}).locator("[data-lane]")).toHaveCount(2);
  await expect(matchups).toContainText('C4');
  await expect(matchups).toContainText('C5');
  await matchups.locator('.matchups-detail-btn').first().press('Enter');
  await expect(matchups.locator('.matchups-detail-row')).toBeVisible();
  await checkMobileResults(360,4);
  await checkMobileResults(320,4);
  await matchups.locator('.matchups-forge-btn').first().press('Enter');
  await page.setViewportSize({width:1440, height:900});

  await expect(forge).toBeVisible();
  // C4/C5 are historical KB IDs, distinct from synthetic series IDs C04/C05.
  await expect(forge.getByTestId('forge-blocked')).toContainText('C4 (outside this series pool)');
  await expect(forge.getByTestId('forge-blocked')).toContainText('C5 (outside this series pool)');
  await expect(forge.getByRole('button', { name: 'Remove C4', exact: true })).toHaveCount(0);
  await expect(forge.getByRole('button', { name: 'Remove C5', exact: true })).toHaveCount(0);
  checks.push('Matchups 1v1 & 2v2 explorer, inline row expansion, SoloQ separation & Test in Draft Forge handoff');

  // =========================================================================
  // 3. Unified BYOD CSV Import (1 valid + 1 malformed -> preview -> commit -> draft_id=NULL badge)
  // =========================================================================
  await page.getByRole('button', { name: 'Meta & Intel', exact: true }).click();
  await page.getByRole('button', { name: 'Pro SoloQ & Scrims', exact: true }).click();
  await page.getByRole('button', { name: 'Private Club Scrims', exact: true }).click();
  const signals = page.locator('.signals');
  await expect(signals).toBeVisible();

  await signals.getByRole('combobox', { name: 'Source format', exact: true }).selectOption('ORACLES_ELIXIR_CSV');
  const sampleCsv = [
    'gameid,patch,date,side,position,champion,teamname,result,gamelength',
    'BYOD_UI_1,27.01,2027-01-14T18:00:00Z,Blue,top,Ahri,Club Alpha,1,1750',
    'BYOD_UI_1,27.01,2027-01-14T18:00:00Z,Red,top,Gnar,Scrim Rival,0,1750',
    'BYOD_UI_BAD,badpatch,2027-01-14T19:00:00Z,Blue,top,Lux,Club Alpha,1,1500',
    'BYOD_UI_BAD,badpatch,2027-01-14T19:00:00Z,Red,top,Zed,Scrim Rival,0,1500',
  ].join('\n');
  await signals.getByLabel('Ally team name').fill('Club Alpha');
  await signals.getByLabel("Oracle's Elixir CSV").fill(sampleCsv);
  await signals.getByRole('button', { name: 'Preview CSV mapping', exact: true }).click();

  const previewBox = signals.getByRole('region', { name: 'CSV mapping preview' });
  await expect(previewBox).toBeVisible();
  await expect(previewBox).toContainText('1 valid');
  await expect(previewBox).toContainText('1 quarantined');
  await expect(previewBox).toContainText('BYOD_UI_BAD');

  await signals.getByRole('button', { name: 'Import valid games', exact: true }).click();
  await expect(signals).toContainText('Scrim Rival · 27.01 · BLUE · WIN');
  await expect(signals).toContainText('Pool only · pick order unknown');
  await expect(signals).toContainText('Ahri');
  await expect(signals).toContainText('1 win / 1 game');

  await setTheme(page, 'light');
  await snap(page, 'byod-csv-1440-light.png');
  checks.push('Unified BYOD CSV import preview, bad-row quarantine, commit, draft_id=NULL badge & champion_summary update');

  // =========================================================================
  // 4. Opponent Scouting: 3-Cohort Pool Comparison + Early Game Sub-Tabs
  // =========================================================================
  await page.getByRole('button', { name: 'Opponent scouting', exact: true }).click();
  const scouting = page.getByRole('region', { name: 'Opponent scouting' });
  await expect(scouting).toBeVisible();

  const cohorts = scouting.getByRole('region', { name: '3-Cohort Pool Comparison' });
  await expect(cohorts).toBeVisible();
  await expect(cohorts).toContainText('Official Stage');
  await expect(cohorts).toContainText('PRO_STAGE');
  await expect(cohorts).toContainText('Team Scrims');
  await expect(cohorts).toContainText('PRIVATE_CLUB_SCRIM');
  const scrimRate = cohorts.locator('[aria-label="Team Scrims cohort"] .matchups-rate').first();
  await expect(scrimRate).toHaveText('100.0%');
  await expect(scrimRate).toHaveAttribute('data-band', 'high');
  await expect(cohorts).toContainText('Pro SoloQ');
  await expect(cohorts).toContainText('PRO_PLAYER_SOLOQ');

  // Verify 3 distinct columns at 1440px.
  const cohortCols = await cohorts.evaluate((el) => {
    const grid = el.querySelector('.scouting-cohorts-grid');
    return new Set([...grid.children].map((c) => Math.round(c.getBoundingClientRect().left))).size;
  });
  assert.equal(cohortCols, 3, `Expected 3 distinct cohort columns, got ${cohortCols}`);

  // Sub-tab: Early Game: Lvl 1 & Wards + to_blue_perspective toggle.
  await scouting.getByRole('tab', { name: 'Early Game: Lvl 1 & Wards', exact: true }).click();
  await expect(scouting).toContainText('COORDINATE_FEED_NOT_PROVISIONED');
  await expect(scouting).toContainText('OBSERVER_SPATIAL_PROXY');
  await expect(scouting).toContainText('TEAM_VISION_UNKNOWN');
  const mirrorBtn = scouting.getByRole('button', { name: /Mirror red-side to Blue perspective/i });
  await expect(mirrorBtn).toHaveAttribute('aria-pressed', 'true');
  await mirrorBtn.click();
  await expect(mirrorBtn).toHaveAttribute('aria-pressed', 'false');
  await mirrorBtn.click();
  await expect(mirrorBtn).toHaveAttribute('aria-pressed', 'true');

  await setTheme(page, 'dark');
  await snap(page, 'scouting-early-1440-dark.png');

  // Sub-tab: Early Game: Jungle Clear + slider movement (01:30 - 04:00).
  await scouting.getByRole('tab', { name: 'Early Game: Jungle Clear', exact: true }).click();
  await expect(scouting).toContainText('COORDINATE_FEED_NOT_PROVISIONED');
  const slider = scouting.getByLabel('Early game time slice (01:30–04:00)');
  await slider.fill('120');
  await expect(scouting).toContainText('02:00');
  await expect(scouting).toContainText('01:30–02:15');
  await slider.fill('240');
  await expect(scouting).toContainText('04:00');

  // Sub-tab: Early Game: Support Flow (0-7 / 7-15 / 15+ Plays vs Vision).
  await scouting.getByRole('tab', { name: 'Early Game: Support Flow', exact: true }).click();
  await expect(scouting).toContainText('0–7 min');
  await expect(scouting).toContainText('7–15 min');
  await expect(scouting).toContainText('15+ min');
  await expect(scouting).toContainText('Plays / Objective Setup');
  await expect(scouting).toContainText('Vision / River Presence');
  await expect(scouting).toContainText('COORDINATE_FEED_NOT_PROVISIONED');
  checks.push('Opponent Scouting 3-cohort separated pools & Early Game Lvl 1/Wards, Jungle Clear slider, Support Flow');

  // =========================================================================
  // 5. Responsive Overflow (0 px) & Contrast (>= 4.5:1) Matrix Across Viewports + 200% Zoom
  // =========================================================================
  await page.getByRole('button', { name: 'Draft & Playbooks', exact: true }).click();
  await expect(forge).toBeVisible();
  for (const width of [1440, 1280, 1024, 768, 720, 390, 360]) {
    await auditViewportAndContrast(page, `forge-${width}`, '.forge, .forge *', {
      width,
      height: width === 1280 ? 720 : 900,
      theme: width % 80 === 0 ? 'dark' : 'light',
    });
  }
  await auditViewportAndContrast(page, 'forge-zoom200-dark', '.forge, .forge *', {
    width: 1440,
    height: 900,
    theme: 'dark',
    zoom: 200,
  });
  await auditViewportAndContrast(page, 'forge-zoom200-light', '.forge, .forge *', {
    width: 1440,
    height: 900,
    theme: 'light',
    zoom: 200,
  });

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.getByRole('button', { name: 'Meta & Intel', exact: true }).click();
  await page.getByRole('button', { name: 'Matchups 1v1 & 2v2', exact: true }).click();
  await expect(matchups).toBeVisible();
  await auditViewportAndContrast(page, 'matchups-1440-dark', '.matchups-panel, .matchups-panel *', {
    width: 1440,
    theme: 'dark',
  });
  await auditViewportAndContrast(page, 'matchups-390-light', '.matchups-panel, .matchups-panel *', {
    width: 390,
    theme: 'light',
  });

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.getByRole('button', { name: 'Opponent scouting', exact: true }).click();
  await expect(scouting).toBeVisible();
  await auditViewportAndContrast(page, 'scouting-1440-dark', '.scouting-panel, .scouting-panel *', {
    width: 1440,
    theme: 'dark',
  });
  await auditViewportAndContrast(page, 'scouting-360-light', '.scouting-panel, .scouting-panel *', {
    width: 360,
    theme: 'light',
  });

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.getByRole('button', { name: 'Pro SoloQ & Scrims', exact: true }).click();
  await page.getByRole('button', { name: 'Private Club Scrims', exact: true }).click();
  await auditViewportAndContrast(page, 'byod-1440-light', '.signals, .signals *', {
    width: 1440,
    theme: 'light',
  });
  await auditViewportAndContrast(page, 'byod-390-dark', '.signals, .signals *', {
    width: 390,
    theme: 'dark',
  });

  assert.deepEqual(pageErrors, [], `Unexpected page errors: ${pageErrors.join('; ')}`);
  assert.deepEqual(consoleErrors, [], `Unexpected console errors: ${consoleErrors.join('; ')}`);

  await writeFile(
    reportPath,
    JSON.stringify(
      {
        status: 'PASS',
        chromium: browser.version(),
        checks,
        screenshots,
        layoutAudit,
        pageErrors,
        consoleErrors,
      },
      null,
      2,
    ) + '\n',
  );
  console.log(`PASS PR4 Forge & Intel E2E (${checks.length} flows, ${layoutAudit.length} viewport/contrast audits, ${screenshots.length} screenshots)`);
} finally {
  await browser?.close();
  server.kill('SIGINT');
  await stopped;
  await rm(tempDir, { recursive: true, force: true });
}
