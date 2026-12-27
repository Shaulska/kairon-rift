/** PR 3 E2E Suite: Manual BO3 2-1, Roster/Sub, Dual Brief Canary, Two-Tab Revocation, 100dvh AppShell, Contrast & Viewports. */
import { setTheme } from './browser_theme.mjs';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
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

const artifacts = path.join(root, '.test-artifacts', 'pr3');
await mkdir(artifacts, { recursive: true });
const reportPath = path.join(artifacts, 'pr3-ui-report.json');

const probe = createServer().listen(0, '127.0.0.1');
await once(probe, 'listening');
const { port } = probe.address();
await new Promise((resolve) => probe.close(resolve));
const base = `http://127.0.0.1:${port}`;

const tempDir = await mkdtemp(path.join(os.tmpdir(), 'kairon-pr3-ui-'));
const env = { ...process.env };
for (const key of Object.keys(env)) if (key.startsWith('RIFT_')) delete env[key];
const python =
  process.env.RIFT_PYTHON ??
  path.join(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');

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
let browser;

async function waitServerReady() {
  for (let i = 0; i < 200 && !serverLog.includes(`Uvicorn running on ${base}`); i += 1) {
    if (server.exitCode !== null) break;
    await wait(100);
  }
  assert.ok(serverLog.includes(`Uvicorn running on ${base}`), `Server failed to start:\n${serverLog}`);
}

// Use the preview as a deterministic test script. Commit every turn on the original
// workspace via the coach UI so the series, brief and revocation assertions stay linked.
async function playManualDraft(page) {
  const search = page.getByRole('searchbox', {name:'Search draft champions'});
  const preview = page.waitForResponse(r => r.url().endsWith('/preview-practice'));
  await page.getByRole('button', {name:'Preview practice draft'}).click();
  const { actions, pool } = await (await preview).json();
  await page.getByRole('button', {name:'Discard preview'}).click();
  assert.equal(actions.length, 20);
  for (const action of actions) {
    const name = pool.find(c => c.champion_id === action.champion_id).name;
    await search.fill(name);
    await page.getByRole('button', {name:'Preview '+name+', Available', exact:true}).click();
    await page.getByRole('button', {name:'Confirm '+action.kind.toLowerCase(),exact:true}).click();
    await expect(search).toHaveValue('');
  }
}

async function snap(page, filename) {
  const target = path.join(artifacts, filename);
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: target, fullPage: false });
  screenshots.push(`.test-artifacts/pr3/${filename}`);
}

// Inspect the actual download and the text submitted to the image encoder.
// A binary substring check alone cannot prove absence of rendered staff text.
async function checkBriefDownloads(page, staff) {
  const modal = page.getByTestId('dual-brief-modal');
  for (const [format, ext] of [['PNG', 'png'], ['JPEG', 'jpg'], ['DOC', 'doc']]) {
    await page.evaluate(() => {
      window.briefText = [];
      const prototype = CanvasRenderingContext2D.prototype;
      const original = prototype.fillText;
      prototype.fillText = function (text, ...args) {
        if (this.canvas.width === 2400) window.briefText.push(text);
        return original.call(this, text, ...args);
      };
      window.restoreText = () => { prototype.fillText = original; };
    });
    try {
      const [file] = await Promise.all([
        page.waitForEvent('download'),
        modal.getByRole('button', { name: 'Download ' + format, exact: true }).click(),
      ]);
      assert.ok(file.suggestedFilename().endsWith('.' + ext));
      const bytes = await readFile(await file.path());
      let text;
      if (format === 'DOC') {
        text = bytes.toString('utf8');
        assert.ok(text.startsWith('<!doctype html>'));
        assert.match(text, /urn:schemas-microsoft-com:office:word/);
        assert.match(text, /<table>/);
      } else {
        const signature = format === 'PNG' ? '89504e470d0a1a0a' : 'ffd8ff';
        assert.equal(bytes.subarray(0, signature.length / 2).toString('hex'), signature);
        text = await page.evaluate(() => window.briefText.join(' '));
      }
      assert.ok(text.includes('Crash wave three'), format + ' missing shared task');
      assert.equal(text.includes('STAFF_CANARY_PR3'), staff, format + ' audience mismatch');
    } finally {
      await page.evaluate(() => window.restoreText());
    }
  }
}

function attachTraps(label, page) {
  page.on('pageerror', (err) => pageErrors.push(`${label}: ${err.message}`));
  page.on('console', (msg) => {
    if (msg.type() === 'error') consoleErrors.push(`${label}: ${msg.text()}`);
  });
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
  attachTraps('main', page);
  await page.route('**/*', (route) =>
    new URL(route.request().url()).origin === base ? route.continue() : route.abort(),
  );

  // =========================================================================
  // 1. Manual BO3 2-1 End-to-End Flow + Roster/Sub + Dual Brief + Audited Correction
  // =========================================================================
  await page.goto(base, { waitUntil: 'networkidle' });
  const manualCard = page.getByRole('region', { name: 'Manual series setup' });
  await expect(manualCard).toBeVisible();

  // The usable width changes with the navigation rail, even at the same viewport.
  await page.setViewportSize({ width: 1024, height: 768 });
  const setupTeam = manualCard.getByRole('combobox', {name:'Your team', exact:true});
  const setupFormat = manualCard.getByRole('combobox', {name:'Format', exact:true});
  await setupFormat.selectOption('BO5');
  await expect(setupFormat).toHaveValue('BO5');
  assert.ok((await setupTeam.boundingBox()).width > 160);
  assert.ok((await setupFormat.boundingBox()).width >= 150);
  assert.ok((await page.getByRole('region', {name:'Synthetic rehearsal'}).boundingBox()).y >=
    (await manualCard.boundingBox()).y + (await manualCard.boundingBox()).height);
  const longTeam = 'Long Example Team for Local Layout Testing';
  await manualCard.getByLabel('Home team name').fill(longTeam);
  await page.setViewportSize({width:320, height:760});
  const selectedSide = manualCard.locator('.kr-form-row-3 .kr-team-select > span');
  await expect(selectedSide).toHaveText('Home (' + longTeam + ')');
  assert.ok(await selectedSide.evaluate(el => el.scrollWidth <= el.clientWidth && el.scrollHeight <= el.clientHeight));
  await setupTeam.selectOption('away');
  await expect(selectedSide).toHaveText('Away (Ember)');
  await setupTeam.selectOption('home');
  await page.setViewportSize({width:1440, height:900});

  await manualCard.getByLabel('Home team name').fill('Pine');
  await manualCard.getByLabel('Away team name').fill('Ember');
  await manualCard.getByLabel('Format').selectOption('BO3');
  await manualCard.getByLabel('Patch').fill('27.01');
  await manualCard.locator('details summary').click();
  await manualCard.getByRole('button', { name: 'Load 6-player roster preset', exact: true }).click();
  await manualCard.getByRole('button', { name: 'Create manual series', exact: true }).click();

  await expect(page).toHaveURL(/\?workspace=ws-/);
  const bo3WorkspaceId = new URL(page.url()).searchParams.get('workspace');
  assert.ok(bo3WorkspaceId);

  // Truthful Manual BO3 badge — zero "Synthetic fixture" anywhere on screen.
  await expect(page.locator('.topbar')).toContainText('Manual BO3 · Patch 27.01');
  await expect(page.locator('body')).not.toContainText('Synthetic fixture');
  checks.push('Manual BO3 created with 6-player roster preset and truthful Manual BO3 badge (no Synthetic fixture text)');

  // Capture desktop 1440 & 1280 and mobile 360 comparison screenshots + contrast + 100dvh outer scroll checks.
  for (const theme of ['dark', 'light']) {
    await setTheme(page, theme);
    for (const [w, h] of [
      [1440, 900],
      [1280, 720],
    ]) {
      await page.setViewportSize({ width: w, height: h });
      await page.evaluate(() => document.fonts.ready);
      const desktopMetrics = await page.evaluate(() => ({
        innerHeight: window.innerHeight,
        scrollHeight: document.documentElement.scrollHeight,
        innerWidth: window.innerWidth,
        scrollWidth: document.documentElement.scrollWidth,
        topbarHeight: document.querySelector('.topbar.kr-global-bar')?.getBoundingClientRect().height ?? 0,
      }));
      assert.ok(
        desktopMetrics.scrollHeight <= desktopMetrics.innerHeight + 2,
        `Desktop 100dvh violation (${theme} ${w}x${h}): scrollHeight=${desktopMetrics.scrollHeight} > innerHeight=${desktopMetrics.innerHeight}`,
      );
      assert.ok(
        desktopMetrics.scrollWidth <= desktopMetrics.innerWidth + 1,
        `Desktop horizontal overflow (${theme} ${w}x${h}): scrollWidth=${desktopMetrics.scrollWidth} > innerWidth=${desktopMetrics.innerWidth}`,
      );
      assert.ok(
        desktopMetrics.topbarHeight <= 58,
        `GlobalContextBar wrapped onto multiple rows (${theme} ${w}x${h}): height=${desktopMetrics.topbarHeight}px`,
      );
      await expect(page.locator('.dw-pool')).not.toContainText('Fictional');
      await snap(page, `match-series-${w}-${theme}.png`);
    }

    await page.setViewportSize({ width: 1440, height: 900 });
    const minContrast = await page.evaluate(
      minimumTextContrast,
      'main *, .topbar *, .sidebar *, .kr-series-header *',
    );
    assert.ok(
      minContrast[0] >= 4.5,
      `WCAG text contrast < 4.5 in ${theme}: ${JSON.stringify(minContrast)}`,
    );

    for (const width of [1024, 768, 720, 390, 360]) {
      await page.setViewportSize({ width, height: width <= 390 ? 800 : 900 });
      await page.evaluate(() => document.fonts.ready);
      const ov = await page.evaluate(() => ({
        scrollWidth: document.documentElement.scrollWidth,
        innerWidth: window.innerWidth,
      }));
      assert.ok(
        ov.scrollWidth <= ov.innerWidth + 1,
        `Overflow (${theme} @ ${width}px): ${JSON.stringify(ov)}`,
      );
      if (width === 360) await snap(page, `match-series-360-${theme}.png`);
    }

    // 200% zoom reflow check
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.evaluate(() => {
      document.documentElement.style.zoom = '200%';
    });
    const zoomOv = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    assert.ok(zoomOv <= 1, `200% zoom overflow in ${theme}: ${zoomOv}px`);
    await page.evaluate(() => {
      document.documentElement.style.zoom = '';
    });
  }
  await setTheme(page, 'light');
  await page.setViewportSize({ width: 1440, height: 900 });
  checks.push('Dark & Light contrast >= 4.5:1, desktop 100dvh outer scroll locked at 1440x900 & 1280x720, 0px overflow across 7 viewports + 200% zoom');

  // Map 1: complete draft -> Lock draft -> Z3 modal -> Confirm & Activate Plan -> Step 3 Quick Map Log
  await playManualDraft(page);
  await expect(page.getByRole('button', { name: 'Lock draft', exact: true })).toBeVisible({ timeout: 20000 });
  await page.getByRole('button', { name: 'Lock draft', exact: true }).click();
  await expect(page.getByTestId('lock-confirm-modal')).toBeVisible();
  await page.getByRole('button', { name: 'Confirm & Activate Plan', exact: true }).click();
  await expect(page.getByTestId('manual-map-log-panel')).toBeVisible();
  await expect(page.getByTestId('manual-map-log-panel')).toContainText('No automated replay telemetry');
  checks.push('Map 1 draft lock -> Z3 modal Confirm & Activate Plan -> Step 3 Quick Map Log (zero fabricated telemetry)');

  // Step 2: add STAFF_ONLY (with canary) + PLAYER_VISIBLE task -> Issue & Export Brief -> verify canary isolation across md/html/chat
  await page.getByRole('button', { name: '2. Active Plan', exact: true }).click();
  await page.getByLabel('Task role').selectOption('JUNGLE');
  await page.getByLabel('Task phase').fill('03:30-05:30 · First Grubs');
  await page.getByLabel('Task trigger').fill('STAFF_CANARY_PR3 vertical invade check');
  await page.getByLabel('Task fallback').fill('Concede Grubs and cover top');
  await page.getByRole('button', { name: 'Save role task', exact: true }).click();
  await expect(page.getByTestId('role-tasks-list')).toContainText('STAFF_CANARY_PR3');

  await page.getByLabel('Task role').selectOption('TOP');
  await page.getByLabel('Task phase').fill('05:00-06:00 · First Grubs');
  await page.getByLabel('Task trigger').fill('Crash wave three before stepping to river');
  await page.getByLabel('Task fallback').fill('Soak top plates safely');
  await page.getByLabel('Share with players').check();
  await page.getByRole('button', { name: 'Save role task', exact: true }).click();
  await expect(page.getByTestId('role-tasks-list')).toContainText('Player visible');

  await page.getByRole('button', { name: 'Issue & Export Brief', exact: true }).click();
  const dualModal = page.getByTestId('dual-brief-modal');
  await expect(dualModal).toBeVisible();
  await expect(dualModal.getByTestId('dual-brief-markdown')).toContainText('STAFF_CANARY_PR3');
  await snap(page, 'dual-brief-modal-light.png');
  await checkBriefDownloads(page, true);

  // Switch to Players tab and verify STAFF_CANARY_PR3 is ABSENT across md, html srcDoc, and chat!
  await dualModal.getByRole('tab', { name: 'Players', exact: true }).click();
  await expect(dualModal.getByTestId('dual-brief-markdown')).toContainText('Crash wave three');
  await expect(dualModal.getByTestId('dual-brief-markdown')).not.toContainText('STAFF_CANARY_PR3');

  await dualModal.getByRole('tab', { name: 'Print HTML', exact: true }).click();
  const playerFrame = dualModal.locator('iframe');
  await expect(playerFrame).toHaveAttribute('sandbox', 'allow-same-origin allow-modals');
  const htmlSrcDoc = await playerFrame.getAttribute('srcdoc');
  assert.ok(htmlSrcDoc && htmlSrcDoc.includes('Crash wave three'), 'Player Print HTML missing player task');
  assert.ok(!htmlSrcDoc.includes('STAFF_CANARY_PR3'), 'STAFF_CANARY_PR3 leaked into Player Print HTML!');

  await dualModal.getByRole('tab', { name: 'Chat snippet', exact: true }).click();
  await expect(dualModal.getByTestId('dual-brief-chat')).toContainText('Crash wave three');
  await expect(dualModal.getByTestId('dual-brief-chat')).not.toContainText('STAFF_CANARY_PR3');
  await checkBriefDownloads(page, false);
  checks.push('Staff Markdown and Player Chat downloads carry only authorized text in Word HTML and PNG/JPEG canvas calls');
  await dualModal.getByRole('button', { name: 'Close', exact: true }).click();
  await expect(dualModal).toBeHidden();
  checks.push('Dual Brief canary isolation verified: STAFF_CANARY_PR3 present in Staff and absent across Player md/html/chat');

  // Step 3: add manual note -> We Won (1-0) -> Step 4 Review & Carry -> Start Map 2 with Ember Blue & First Pick
  await page.getByRole('button', { name: '3. Map log & result', exact: true }).click();
  await page.getByLabel('Map note clock').fill('07:45');
  await page.getByLabel('Map note text').fill('Map 1 mid wave timing held cleanly');
  await page.getByRole('button', { name: 'Save note', exact: true }).click();
  await expect(page.getByTestId('manual-map-log-panel')).toContainText('Map 1 mid wave timing held cleanly');

  await page.getByRole('button', { name: 'We Won', exact: true }).click();
  await expect(page.getByTestId('review-result-card')).toContainText('Pine won');
  await expect(page.getByTestId('review-result-card')).toContainText('1–0');

  await page.getByLabel('Next map blue side').selectOption('team-ember');
  await page.getByLabel('Next map first pick').selectOption('team-ember');
  await page.getByRole('button', { name: 'Start Map 2 →', exact: true }).click();
  await expect(page.locator('.topbar')).toContainText('10 excluded');
  await expect(page.getByRole('region', { name: 'Blue rail' })).toContainText('Ember');
  await expect(page.getByRole('region', { name: 'Blue rail' })).toContainText('First pick');
  checks.push('Map 1 We Won (1-0) -> Start Map 2 with custom Ember Blue/First Pick and 10 Fearless exclusions');

  // Map 2: confirm starting five -> draft -> lock -> Review full plan first -> Step 3 -> We Won (2-0 COMPLETE) -> Audited Result Correction to 1-1 REVIEW!
  await page.getByRole('button', { name: 'Roster / Sub', exact: true }).click();
  const map2Roster = page.getByTestId('roster-sub-popover');
  await expect(map2Roster).toBeVisible();
  await map2Roster.getByRole('button', { name: 'Confirm five for Map 2', exact: true }).click();
  await expect(map2Roster.getByTestId('map-lineup-2')).toContainText('TOP P01');
  await map2Roster.getByRole('button', { name: 'Close', exact: true }).click();
  await playManualDraft(page);
  await expect(page.getByRole('button', { name: 'Lock draft', exact: true })).toBeVisible({ timeout: 20000 });
  await page.getByRole('button', { name: 'Lock draft', exact: true }).click();
  await page.getByRole('button', { name: 'Review full plan first', exact: true }).click();
  await page.getByRole('button', { name: '3. Map log & result', exact: true }).click();
  await page.getByLabel('Map note text').fill('PRE_FINAL_FLAG_PR3');
  await page.getByLabel('Carry to next map').check();
  await page.getByRole('button', { name: 'Save note', exact: true }).click();
  await expect(page.getByTestId('manual-map-log-panel')).toContainText('PRE_FINAL_FLAG_PR3');
  await page.getByRole('button', { name: 'We Won', exact: true }).click();
  await expect(page.getByTestId('review-result-card')).toContainText('2–0');
  await expect(page.getByTestId('review-result-card')).toContainText('Stage: COMPLETE');

  const mapNotes = page.getByTestId('review-notes-card');
  await expect(mapNotes).toContainText('New notes stay with Map 2 only');
  await expect(mapNotes.getByRole('checkbox')).toHaveCount(0);
  await page.getByTitle('Open Fearless pool and carried notes drawer').click();
  const notesDrawer = page.getByRole('complementary', {name:'Contextual peek drawer'});
  await expect(notesDrawer).toContainText('PRE_FINAL_FLAG_PR3');
  await expect(notesDrawer).not.toContainText('Carries next');
  await notesDrawer.getByRole('button', {name:'Close', exact:true}).click();
  await mapNotes.getByLabel('Post-map note').fill('FINAL_MAP_ONLY_PR3');
  await mapNotes.getByRole('button', {name:'Save review note'}).click();
  await expect(mapNotes).toContainText('FINAL_MAP_ONLY_PR3');
  await expect(mapNotes.getByRole('checkbox')).toHaveCount(0);

  // Audited Result Correction: empty reason blocked -> submit reason -> 1-1 & stage reopens to REVIEW!
  await page.getByRole('button', { name: 'Edit result', exact: true }).click();
  await page.getByRole('button', { name: 'Save corrected result', exact: true }).click();
  await expect(page.getByTestId('correction-reason-error')).toBeVisible();
  await page.getByLabel('Correction reason').fill('Official match sheet confirmed Ember took Map 2');
  await page.getByRole('button', { name: 'Save corrected result', exact: true }).click();
  await expect(page.getByTestId('review-result-card')).toContainText('Ember won');
  await expect(page.getByTestId('review-result-card')).toContainText('1–1');
  await expect(page.getByTestId('review-result-card')).toContainText('Stage: REVIEW');
  await expect(page.getByTestId('result-corrections-list')).toContainText(
    'Official match sheet confirmed Ember took Map 2',
  );
  checks.push('Audited Result Correction blocks empty reason, records audit entry, flips 2-0 COMPLETE -> 1-1 REVIEW');

  const finalNote = mapNotes.getByRole('listitem').filter({hasText:'FINAL_MAP_ONLY_PR3'});
  await expect(finalNote.getByRole('checkbox')).not.toBeChecked();
  await expect(mapNotes.getByRole('listitem').filter({hasText:'PRE_FINAL_FLAG_PR3'}).getByRole('checkbox')).toBeChecked();
  await expect(mapNotes.locator('form').getByRole('checkbox')).toBeChecked();

  // Add Map 2 review note with Carry to next map checked (CARRY_CANARY_PR3) -> Start Map 3
  await page.getByLabel('Post-map note').fill('CARRY_CANARY_PR3 ban Ember engage duo');
  await page.getByRole('button', { name: 'Save review note', exact: true }).click();
  await expect(page.getByTestId('review-notes-card')).toContainText('CARRY_CANARY_PR3');
  await page.getByRole('button', { name: 'Start Map 3 →', exact: true }).click();

  // Map 3: 20 exclusions + CARRY_CANARY_PR3 in carried banner & Peek Drawer + Roster/Sub TOP P01 -> P06!
  await expect(page.locator('.topbar')).toContainText('20 excluded');
  await expect(page.getByTestId('carried-notes-banner')).toContainText('CARRY_CANARY_PR3');
  await expect(page.getByTestId('carried-notes-banner')).toContainText('PRE_FINAL_FLAG_PR3');
  await expect(page.getByTestId('carried-notes-banner')).not.toContainText('FINAL_MAP_ONLY_PR3');
  checks.push('Closed-series notes stay on Map 2 while a correction restores the original carry flag');
  await page.getByRole('button', { name: 'Inspect all notes', exact: true }).click();
  await expect(page.getByRole('complementary', { name: 'Contextual peek drawer' })).toContainText('CARRY_CANARY_PR3');
  await page.getByRole('complementary', { name: 'Contextual peek drawer' }).getByRole('button', { name: 'Close', exact: true }).click();

  await page.getByRole('button', { name: 'Roster / Sub', exact: true }).click();
  const rosterPop = page.getByTestId('roster-sub-popover');
  await expect(rosterPop).toBeVisible();
  await rosterPop.getByLabel('TOP starter').selectOption('P06');
  await rosterPop.getByRole('button', { name: 'Apply substitution for Map 3', exact: true }).click();
  await expect(rosterPop.getByTestId('map-lineup-1')).toContainText('TOP P01');
  await expect(rosterPop.getByTestId('map-lineup-2')).toContainText('TOP P01');
  await expect(rosterPop.getByTestId('map-lineup-3')).toContainText('TOP P06');
  await rosterPop.getByRole('button', { name: 'Close', exact: true }).click();
  checks.push('Map 3 verified 20 Fearless exclusions, CARRY_CANARY_PR3 carryover, and TOP P01->P06 substitution preserving Map 1 & 2 history');

  // Complete Map 3 draft -> Lock -> Activate -> We Won (2-1 COMPLETE)
  await playManualDraft(page);
  await expect(page.getByRole('button', { name: 'Lock draft', exact: true })).toBeVisible({ timeout: 20000 });
  await page.getByRole('button', { name: 'Lock draft', exact: true }).click();
  await page.getByRole('button', { name: 'Confirm & Activate Plan', exact: true }).click();
  await page.getByRole('button', { name: 'We Won', exact: true }).click();
  await expect(page.getByTestId('review-result-card')).toContainText('2–1');
  await expect(page.getByTestId('review-result-card')).toContainText('Stage: COMPLETE');
  checks.push('Map 3 completed Manual BO3 with final 2-1 COMPLETE score');

  // =========================================================================
  // 2. Two-Tab Revocation Check (BroadcastChannel + HTTP 409)
  // =========================================================================
  await page.getByRole('navigation', { name: 'Primary contours' }).getByRole('button', { name: 'New / Switch series', exact: true }).click();
  await page.getByRole('button', { name: 'Create manual series', exact: true }).click();
  await expect(page).not.toHaveURL(new RegExp(bo3WorkspaceId));
  await expect(page).toHaveURL(/\?workspace=ws-/);
  const syncUrl = page.url();
  const syncWsId = new URL(syncUrl).searchParams.get('workspace');
  assert.notEqual(syncWsId, bo3WorkspaceId);

  await playManualDraft(page);
  await expect(page.getByRole('button', { name: 'Lock draft', exact: true })).toBeVisible({ timeout: 20000 });
  await page.getByRole('button', { name: 'Lock draft', exact: true }).click();
  await page.getByRole('button', { name: 'Confirm & Activate Plan', exact: true }).click();
  await page.getByRole('button', { name: '2. Active Plan', exact: true }).click();

  await page.getByLabel('Task role').selectOption('MIDDLE');
  await page.getByLabel('Task phase').fill('06:00 · Dragon setup');
  await page.getByLabel('Task trigger').fill('Hold flash for river skirmish');
  await page.getByLabel('Task fallback').fill('Trade mid plates if outnumbered');
  await page.getByLabel('Share with players').check();
  await page.getByRole('button', { name: 'Save role task', exact: true }).click();
  await page.getByRole('button', { name: 'Issue & Export Brief', exact: true }).click();
  await expect(page.getByTestId('dual-brief-modal')).toBeVisible();
  await page.getByTestId('dual-brief-modal').getByRole('button', { name: 'Close', exact: true }).click();

  // Open Tab B in same context on same workspace -> open Dual Brief v1
  const tabB = await context.newPage();
  tabB.setDefaultTimeout(10000);
  attachTraps('tabB', tabB);
  await tabB.goto(syncUrl, { waitUntil: 'networkidle' });
  await tabB.getByRole('button', { name: '2. Active Plan', exact: true }).click();
  await tabB.getByRole('button', { name: 'Open Brief Export', exact: true }).click();
  await expect(tabB.getByTestId('dual-brief-markdown')).toContainText('Hold flash for river skirmish');

  // Hold the encoder callback across revocation and verify a late result cannot download.
  const revokedDownloads = [];
  tabB.on('download', file => revokedDownloads.push(file.suggestedFilename()));
  await tabB.evaluate(() => {
    const original = HTMLCanvasElement.prototype.toBlob;
    HTMLCanvasElement.prototype.toBlob = function (callback, ...args) {
      HTMLCanvasElement.prototype.toBlob = original;
      return original.call(this, blob => { window.finishPng = () => callback(blob); }, ...args);
    };
  });
  await tabB.getByRole('button', { name: 'Download PNG', exact: true }).click();
  await tabB.waitForFunction(() => !!window.finishPng);

  // Tab A clicks Revoke brief -> Tab B clears preview automatically & shows role="alert" WITHOUT reload!
  await page.getByRole('button', { name: 'Revoke brief', exact: true }).click();
  await expect(tabB.getByTestId('brief-revoked-alert')).toBeVisible();
  await expect(tabB.getByTestId('dual-brief-markdown')).toHaveCount(0);

  await expect(tabB.locator('.kr-brief-output')).toHaveCount(0);
  await tabB.evaluate(() => window.finishPng());

  // Confirm backend 409 BRIEF_STALE_OR_REVOKED fail-closed on stale export retry.
  const staleRes = await tabB.request.get(
    `${base}/v1/workspaces/${encodeURIComponent(syncWsId)}/maps/1/brief/export?audience=player&format=md&brief_version=1`,
  );
  assert.equal(staleRes.status(), 409);
  assert.equal((await staleRes.json()).error.code, 'BRIEF_STALE_OR_REVOKED');

  assert.deepEqual(revokedDownloads, []);

  // Re-issue brief v2 -> Tab B refreshes & opens v2 -> Tab A downgrades PLAYER_VISIBLE task to STAFF_ONLY -> Tab B auto-invalidates!
  await page.getByRole('button', { name: 'Issue & Export Brief', exact: true }).click();
  await expect(page.getByTestId('dual-brief-modal')).toContainText('(v2)');
  // Capture dark theme Dual Brief modal screenshot too
  await page.getByTestId('dual-brief-modal').getByRole('button', { name: 'Close', exact: true }).click();
  await setTheme(page, 'dark');
  await page.getByRole('button', { name: 'Open Brief Export', exact: true }).click();
  await expect(page.getByTestId('dual-brief-markdown')).toContainText('Hold flash for river skirmish');
  await snap(page, 'dual-brief-modal-dark.png');
  await page.getByTestId('dual-brief-modal').getByRole('button', { name: 'Close', exact: true }).click();
  await setTheme(page, 'light');

  await tabB.getByTestId('dual-brief-modal').getByRole('button', { name: 'Close', exact: true }).click();
  // Opening an older version during refresh must not race the version check in the modal.
  let releaseSnapshot;
  const heldSnapshot = new Promise(resolve => { releaseSnapshot = resolve; });
  await tabB.route('**/snapshot', async route => {
    await heldSnapshot;
    await route.continue();
  }, {times:1});
  await tabB.getByRole('button', { name: 'Refresh workspace', exact: true }).click();
  try {
    await expect(tabB.getByRole('button', { name: 'Open Brief Export', exact: true })).toBeDisabled();
  } finally {
    releaseSnapshot();
  }
  await tabB.getByRole('button', { name: 'Open Brief Export', exact: true }).click();
  await expect(tabB.getByTestId('dual-brief-modal')).toContainText('(v2)');
  await expect(tabB.getByTestId('dual-brief-markdown')).toContainText('Hold flash for river skirmish');

  await page.getByTestId('role-tasks-list').getByRole('button', { name: 'Edit', exact: true }).click();
  await page.getByLabel('Share with players').uncheck();
  await page.getByRole('button', { name: 'Update role task', exact: true }).click();
  await expect(tabB.getByTestId('brief-revoked-alert')).toBeVisible();
  await expect(tabB.getByTestId('dual-brief-markdown')).toHaveCount(0);
  await tabB.close();
  checks.push('Two-tab BroadcastChannel revocation verified for explicit Revoke brief (plus HTTP 409) and PLAYER_VISIBLE -> STAFF_ONLY downgrade');

  // =========================================================================
  // 3. App Shell: Rail Collapse, Cmd/Ctrl+K Palette, Draft Forge Keep-Alive, Density & Peek Drawer
  // =========================================================================
  // Left Rail collapse & expand (216px <-> 64px)
  const sidebar = page.locator('.sidebar.kr-rail');
  assert.equal(Math.round((await sidebar.boundingBox()).width), 216);
  await page.getByRole('button', { name: 'Collapse sidebar', exact: true }).click();
  assert.equal(Math.round((await sidebar.boundingBox()).width), 64);
  await page.getByRole('button', { name: 'Expand sidebar', exact: true }).click();
  assert.equal(Math.round((await sidebar.boundingBox()).width), 216);

  // Command Palette via keyboard (Ctrl+K), filter -> Enter -> navigate, reopen -> Esc close
  await page.locator('main').click({ position: { x: 10, y: 10 } });
  await page.keyboard.press('Control+k');
  const palette = page.getByRole('dialog', { name: 'Command palette' });
  await expect(palette).toBeVisible();
  await palette.getByLabel('Filter views and actions').fill('Draft Forge');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('heading', { name: 'Draft Forge', exact: true })).toBeVisible();

  await page.keyboard.press('Control+k');
  await expect(palette).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(palette).toBeHidden();

  // Keep-Alive check for Draft Forge across contour switch -> Match Series -> Draft Forge
  const forge = page.getByRole('region', { name: 'Draft Forge workbench' });
  const filters = forge.locator('.forge-filters summary');
  await filters.press('Enter');
  await forge.getByRole('combobox', { name: 'League cohort', exact: true }).selectOption('LCK');
  await forge.getByRole('combobox', { name: 'Target role', exact: true }).selectOption('MIDDLE');
  await expect(forge.getByRole('combobox', { name: 'Target role', exact: true })).toHaveValue('MIDDLE');
  await page.getByRole('button', { name: 'Match Series', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Draft workspace', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Draft & Playbooks', exact: true }).click();
  await expect(filters).toContainText('LCK');
  await expect(filters).toContainText('Target: Middle');
  await filters.press('Enter');
  await expect(forge.getByRole('combobox', { name: 'League cohort', exact: true })).toHaveValue('LCK');
  await expect(forge.getByRole('combobox', { name: 'Target role', exact: true })).toHaveValue('MIDDLE');

  // Density toggle (Coach -> Analyst) & Level-3 Evidence & Provenance Peek Drawer
  await page.getByRole('button', { name: 'Match Series', exact: true }).click();
  const densityGroup = page.getByRole('group', { name: 'Density mode' });
  await densityGroup.getByRole('button', { name: 'Analyst', exact: true }).click();
  await expect(page.locator('.app-shell')).toHaveAttribute('data-density', 'analyst');
  assert.equal(new URL(page.url()).searchParams.get('mode'), 'analyst');

  await page.getByRole('button', { name: 'Evidence', exact: true }).click();
  const drawer = page.getByRole('complementary', { name: 'Contextual peek drawer' });
  await expect(drawer).toBeVisible();
  await expect(drawer.getByTestId('evidence-context-hash')).toBeVisible();
  await snap(page, 'peek-drawer-light.png');
  await page.keyboard.press('Escape');
  await expect(drawer).toBeHidden();
  await setTheme(page, 'dark');
  await page.getByRole('button', { name: 'Evidence', exact: true }).click();
  await expect(drawer).toBeVisible();
  await snap(page, 'peek-drawer-dark.png');
  await page.keyboard.press('Escape');
  await expect(drawer).toBeHidden();
  checks.push('Rail collapse (216<->64px), Ctrl+K Command Palette, Draft Forge Keep-Alive, Analyst density mode, and Level-3 Evidence drawer verified');

  assert.deepEqual(pageErrors, [], `Page errors: ${pageErrors.join('; ')}`);
  assert.deepEqual(consoleErrors, [], `Console errors: ${consoleErrors.join('; ')}`);

  const report = {
    status: 'PASS',
    browser: browser.version(),
    workspace_ids: [bo3WorkspaceId, syncWsId],
    checks,
    screenshots,
    page_errors: pageErrors.length,
    console_errors: consoleErrors.length,
  };
  await writeFile(reportPath, JSON.stringify(report, null, 2) + '\n', 'utf8');
  console.log(JSON.stringify(report, null, 2));
} catch (error) {
  console.error('PR 3 UI check FAILED:', error);
  console.error('Server log tail:\n', serverLog);
  process.exitCode = 1;
} finally {
  await browser?.close();
  server.kill('SIGINT');
  await stopped;
  await rm(tempDir, { recursive: true, force: true });
}
