/** Exercise the connected coaching workflow against a real local API and database. */
import assert from 'node:assert/strict';
import { runDraftChecks } from './check_draft_ui.mjs';
import { checkVisualWorkspace } from './check_visual_workspace.mjs';
import { checkSeriesPlanning } from './check_series_planning.mjs';
import { checkScoutingUi } from './check_scouting_ui.mjs';
import { checkDraftRangeUi } from './check_draft_range_ui.mjs';
import { execFile, spawn } from 'node:child_process';
import { createWriteStream } from 'node:fs';
import { mkdir, mkdtemp, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { createServer } from 'node:net';
import { promisify } from 'node:util';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const requireFrontend = createRequire(path.join(root, 'frontend/package.json'));
const artifacts = path.join(root, '.test-artifacts', process.argv.includes('--wf043-evidence')
  ? (process.argv.includes('--source-coaching') ? 'visual-first-source' : 'visual-first-default') : '');
await mkdir(artifacts, { recursive: true });
const reportPath = path.join(artifacts, 'browser-check.json');
const checks = [];
const sourceCoaching = process.argv.includes("--source-coaching");
const stage01 = process.argv.includes("--stage01");
// Replace an earlier PASS before any setup operation that might fail.
await writeFile(reportPath, JSON.stringify({ status: 'RUNNING', checks }, null, 2) + '\n');
const python = process.env.RIFT_PYTHON ?? path.join(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
let databaseDirectory;
let port;
let base;
let log;
let server;
let serverError;
let serverClosed = false;
let serverClosedPromise;
let ownedServerBound = false;
let browser;
let failure;
let report;

async function selectPort() {
  const configured = process.env.RIFT_BROWSER_PORT;
  const requested = configured === undefined ? 0 : Number(configured);
  if (configured !== undefined && (!/^[0-9]+$/.test(configured) || !Number.isInteger(requested) || requested < 1 || requested > 65535)) {
    throw new Error('RIFT_BROWSER_PORT must be an integer between 1 and 65535. Omit it to select an unused ephemeral port.');
  }
  const probe = createServer();
  return new Promise((resolve, reject) => {
    probe.once('error', error => reject(new Error(
      configured === undefined ? `Cannot select a local browser-check port: ${error.message}`
        : `Configured browser-check port ${requested} is unavailable: ${error.message}`,
    )));
    probe.listen({ host: '127.0.0.1', port: requested, exclusive: true }, () => {
      const address = probe.address();
      const selected = address.port;
      probe.close(error => error ? reject(error) : resolve(selected));
    });
  });
}

function serverIsRunning() {
  return server && !serverError && !serverClosed && server.exitCode === null && server.signalCode === null;
}

async function waitForServerClose(timeoutMs) {
  if (!server || serverClosed) return true;
  let timer;
  try {
    return await Promise.race([
      serverClosedPromise.then(() => true),
      new Promise(resolve => { timer = setTimeout(() => resolve(false), timeoutMs); }),
    ]);
  } finally {
    clearTimeout(timer);
  }
}

async function stopServer() {
  if (!server) return;
  let escalated = false;
  for (const [signal, timeoutMs] of [['SIGINT', 25000], ['SIGTERM', 5000], ['SIGKILL', 5000]]) {
    if (serverClosed) break;
    if (serverIsRunning()) {
      if (signal !== 'SIGINT') escalated = true;
      server.kill(signal);
    }
    if (await waitForServerClose(timeoutMs)) break;
  }
  if (!serverClosed) {
    throw new Error('The owned browser-check API process did not exit after bounded SIGINT, SIGTERM and SIGKILL attempts.');
  }
  if (escalated && databaseDirectory) {
    // A forced Python exit may bypass ExitStack. Stop only this run's isolated
    // PostgreSQL directory; never inspect or stop an external database service.
    const cleanup = [
      'from pathlib import Path',
      'import sys',
      'from scripts.local_postgres import LocalPostgres',
      'database = LocalPostgres(Path(sys.argv[1]))',
      'if (database.data / "PG_VERSION").is_file():',
      '    status = database._run("pg_ctl", "-D", str(database.data), "status", check=False)',
      '    if status.returncode == 0:',
      '        database._run("pg_ctl", "-D", str(database.data), "-m", "fast", "-w", "-t", "20", "stop")',
    ].join('\n');
    await promisify(execFile)(python, ['-c', cleanup, databaseDirectory], { cwd: root, timeout: 25000 });
    throw new Error('The browser-check API required forced shutdown; its isolated PostgreSQL process was checked and stopped.');
  }
}

async function ready() {
  const deadline = Date.now() + (sourceCoaching ? 90000 : 20000);
  while (Date.now() < deadline) {
    if (serverError) throw serverError;
    if (!serverIsRunning()) throw new Error(`Owned application exited before startup. See .test-artifacts/browser-server.log (exit ${server.exitCode}, signal ${server.signalCode}).`);
    // The message comes from this child's stderr only and is emitted after
    // Uvicorn binds successfully. An unrelated /health response is insufficient.
    if (ownedServerBound) {
      try {
        const response = await fetch(`${base}/health`, { signal: AbortSignal.timeout(Math.max(1, Math.min(1000, deadline - Date.now()))) });
        if (response.ok && (await response.json()).database === 'postgresql' && serverIsRunning()) return;
      } catch { /* The owned server has not completed its health check yet. */ }
    }
    await new Promise(resolve => setTimeout(resolve, 100));
  }
  throw new Error('The owned local PostgreSQL/API startup did not complete within 20 seconds.');
}

function recordFailure(error) {
  const detail = error instanceof Error ? error.message : String(error);
  if (!failure) failure = error;
  report = { status: 'FAIL', checks, error: failure instanceof Error ? failure.message : String(failure),
    ...(detail !== (failure instanceof Error ? failure.message : String(failure)) ? { cleanup_error: detail } : {}) };
}

try {
  const { chromium, expect } = requireFrontend('@playwright/test');
  port = await selectPort();
  base = `http://127.0.0.1:${port}`;
  databaseDirectory = await mkdtemp(path.join(artifacts, 'browser-postgres-'));
  log = createWriteStream(path.join(artifacts, 'browser-server.log'));
  const serverEnv = { ...process.env, RIFT_DATABASE_URL: '' };
  delete serverEnv.RIFT_GRID_OPEN_ACCESS_KEY;
  server = spawn(python, ['scripts/dev.py', '--port', String(port), '--data-dir', databaseDirectory,
    ...(sourceCoaching ? ['--source-coaching'] : []), ...(stage01 ? ['--stage01'] : [])], {
    cwd: root, stdio: ['ignore', 'pipe', 'pipe'], env: serverEnv,
  });
  serverClosedPromise = new Promise(resolve => server.once('close', () => { serverClosed = true; resolve(); }));
  server.on('error', error => { serverError = error; });
  let startupOutput = '';
  server.stderr.on('data', chunk => {
    startupOutput = (startupOutput + chunk.toString()).slice(-8192);
    if (startupOutput.includes(`Uvicorn running on ${base}`)) ownedServerBound = true;
  });
  server.stdout.pipe(log, { end: false });
  server.stderr.pipe(log, { end: false });
  await ready();
  browser = await chromium.launch({
    headless: true,
    ...(process.env.RIFT_BROWSER_EXECUTABLE ? { executablePath: process.env.RIFT_BROWSER_EXECUTABLE } : {}),
    ...(process.env.RIFT_BROWSER_ARGS ? { args: JSON.parse(process.env.RIFT_BROWSER_ARGS) } : {}),
  });
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  await checkSeriesPlanning({ browser, base, expect, artifacts, checks });
  await checkScoutingUi({ browser, base, expect, artifacts, checks });
  await checkDraftRangeUi({ browser, base, expect, artifacts, checks });
  const page = await context.newPage();
  async function capture(filename, fullPage = true, fromTop = true) {
    if (fromTop) await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({ path: path.join(artifacts, filename), fullPage });
  }
  const scriptErrors = [];
  page.on('pageerror', error => scriptErrors.push(error.message));
  await page.goto(base, { waitUntil: 'networkidle' });
  await expect(page.getByRole('button', { name: 'Create synthetic series', exact: true })).toBeVisible();
  await capture('welcome-desktop.png');
  await page.getByRole('button', { name: 'Create synthetic series', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Fill legal fixture draft', exact: true })).toBeVisible();
  const workspaceId = await page.evaluate(() => localStorage.getItem('rift-oracle.workspace.v1'));
  assert.ok(workspaceId);
  async function snapshot() {
    const response = await fetch(`${base}/v1/workspaces/${workspaceId}/snapshot`);
    assert.equal(response.status, 200);
    return response.json();
  }
  const denied = await browser.newContext();
  try {
    await denied.addInitScript(() => {
      for (const name of ['localStorage', 'sessionStorage']) {
        Object.defineProperty(window, name, { get() { throw new DOMException('Storage disabled', 'SecurityError'); } });
      }
    });
    const tab = await denied.newPage();
    await tab.goto(base);
    await tab.getByRole('button', { name: 'Create synthetic series' }).click();
    await tab.getByRole('group', { name: 'Draft champions' }).getByRole('button').first().click();
    await tab.getByRole('button', { name: 'Confirm ban', exact: true }).click();
    const rail = tab.getByRole('region', { name: 'Blue rail' });
    await expect(rail).toContainText('Champion 01');
    await tab.getByRole('button', { name: 'Refresh workspace' }).click();
    await expect(rail).toContainText('Champion 01');
    await expect(tab.getByRole('alert')).toHaveCount(0);
    checks.push('Storage denied: created, confirmed and refreshed the in-memory workspace');
  } finally {
    await denied.close();
  }
  const first = await snapshot();
  assert.equal(first.draft.draft_version, 0);
  assert.equal(first.model_result.estimate, null);
  checks.push('Workspace creation and explicit unavailable forecast');
  const draftChecks = { page, expect, assert, snapshot, capture, checks, base };
  await runDraftChecks(draftChecks);
  await checkVisualWorkspace({ ...draftChecks, verifyCached: process.argv.includes('--verify-cached-catalog') });

  await page.getByRole('button', { name: 'Fill legal fixture draft', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Lock draft', exact: true })).toBeVisible({ timeout: 20000 });
  assert.equal((await snapshot()).draft.actions.length, 20);
  await page.getByRole('button', { name: 'Lock draft', exact: true }).click();
  await page.getByRole('button', { name: 'Review full plan first', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Activate plan', exact: true })).toBeVisible();
  assert.equal((await snapshot()).plan.lifecycle, 'PROPOSED');
  assert.equal((await snapshot()).context.plan_id, null);
  await page.getByRole('button', { name: 'Activate plan', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Next checkpoint', exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Acknowledge check', exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Accept option', exact: true })).toHaveCount(0);
  checks.push('Twenty legal actions, explicit lock and human plan activation');

  await page.getByRole('button', { name: 'Seek to 09:00', exact: true }).click();
  // connected-two-map-v1 has no confirmed lineup or TEAM timer, so ACTION_OPTION is withheld (CHECK only).
  await expect(page.getByRole('button', { name: 'Accept option', exact: true })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Acknowledge check', exact: true })).toBeVisible();
  const responseCommand = page.waitForRequest(req => req.method() === 'POST' && new URL(req.url()).pathname.endsWith('/responses'));
  await page.getByRole('button', { name: 'Acknowledge check', exact: true }).click();
  assert.equal((await responseCommand).postDataJSON().expected_response_id, null);
  await expect(page.getByRole('button', { name: 'Acknowledge check', exact: true })).toHaveCount(0);
  let state = await snapshot();
  const checkRec = state.recommendations.find(item => item.kind === 'CHECK' && item.lifecycle === 'ACTIVE');
  assert.equal(checkRec.coach_response, 'ACKNOWLEDGED');
  assert.equal(checkRec.execution_status, 'UNKNOWN');
  const decision = page.getByRole('region', {name:'Current plan decision'});
  await expect(decision.getByRole('region', {name:'Lineup readiness'})).toBeVisible();
  await expect(page.getByRole('region', {name:'Lineup readiness'})).toHaveCount(1);
  await capture('replay-desktop.png');
  await page.getByRole('button', { name: 'Seek to 11:00', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Acknowledge check', exact: true })).toBeVisible();
  state = await snapshot();
  assert.equal(state.recommendations.find(item => item.recommendation_id === checkRec.recommendation_id).lifecycle, 'SUPERSEDED');
  checks.push('Hidden team timer withholds ACTION_OPTION; coach check acknowledgement preserves unknown execution and supersedes on condition change');

  await page.getByRole('button', { name: 'Seek to 20:00', exact: true }).click();
  await expect.poll(async () => (await snapshot()).replay.cursor_game_ms).toBe(1200000);
  await expect(page.getByRole('button', { name: 'Confirm result & review', exact: true })).toHaveCount(0);
  assert.equal((await snapshot()).replay.outcome_available, false);
  await page.getByRole('button', { name: 'Seek to 20:01', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Confirm result & review', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Confirm result & review', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Prepare map 2', exact: true })).toBeVisible();
  state = await snapshot();
  assert.equal(state.review.accepted_options, 0);
  assert.equal(state.review.observed_executions, null);
  const previousPicks = new Set(Object.values(state.draft.picks).flat());
  const previousBans = new Set(state.draft.bans);
  await capture('review-desktop.png');
  await page.getByRole('button', { name: 'Prepare map 2', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Fill legal fixture draft', exact: true })).toBeVisible();
  state = await snapshot();
  assert.equal(state.series.game_no, 2);
  assert.equal(state.plan.lifecycle, 'PROPOSED');
  assert.equal(state.context.plan_id, null);
  assert.equal(state.draft.pool.filter(item => item.available).length, 38);
  assert.ok(state.draft.pool.filter(item => previousPicks.has(item.champion_id)).every(item => !item.available));
  assert.ok(state.draft.pool.filter(item => previousBans.has(item.champion_id)).every(item => item.available));
  checks.push('Availability-delayed result confirmation and next-map Fearless pool with inactive proposed plan');

  await page.reload({ waitUntil: 'networkidle' });
  await expect(page.getByRole('button', { name: 'Fill legal fixture draft', exact: true })).toBeVisible();
  assert.equal(await page.evaluate(() => localStorage.getItem('rift-oracle.workspace.v1')), workspaceId);
  const routeFailure = route => route.abort('failed');
  await page.route('**/v1/**', routeFailure);
  await page.getByRole('button', { name: 'Refresh workspace', exact: true }).click();
  await expect(page.getByRole('alert')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Fill legal fixture draft', exact: true })).toBeDisabled();
  await page.unroute('**/v1/**', routeFailure);
  await page.getByRole('button', { name: 'Refresh workspace', exact: true }).click();
  await expect(page.getByRole('alert')).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Fill legal fixture draft', exact: true })).toBeEnabled();
  checks.push('Reload restores persisted workspace; connection loss pauses commands until refresh');

  await page.getByRole('button', { name: 'Fill legal fixture draft', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Lock draft', exact: true })).toBeVisible({ timeout: 20000 });
  await page.getByRole('button', { name: 'Lock draft', exact: true }).click();
  await page.getByRole('button', { name: 'Review full plan first', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Activate plan', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Activate plan', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Seek to 09:00', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Seek to 09:00', exact: true }).click();
  await expect.poll(async () => (await snapshot()).replay.cursor_game_ms).toBe(540000);
  const beforeRewind = await snapshot();
  await page.getByRole('button', { name: 'Rewind', exact: true }).click();
  await expect.poll(async () => (await snapshot()).replay.cursor_game_ms).toBe(0);
  state = await snapshot();
  assert.equal(state.context.branch_id, beforeRewind.context.branch_id);
  assert.notEqual(state.context.generation_id, beforeRewind.context.generation_id);
  assert.ok(state.recommendations.every(item => item.kind !== 'ACTION_OPTION'));
  assert.ok(state.replay.revealed_events.every(item => item.game_ms === 0));
  checks.push('Rewind changes execution generation and excludes future advice from the current prefix');
  await page.getByRole('button', { name: 'Seek to 20:01', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Confirm result & review', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Confirm result & review', exact: true }).click();
  await expect(page.getByRole('button', { name: 'New synthetic series', exact: true })).toBeVisible();
  state = await snapshot();
  assert.equal(state.stage, 'COMPLETE');
  assert.deepEqual(state.series.teams.map(team => team.score), [2, 0]);
  await expect(page.getByTestId('review-notes-card').getByRole('checkbox')).toHaveCount(0);
  await page.getByRole('button', { name: '3. Monitor & Replay', exact: true }).click();
  const replayNotes = page.locator('details[aria-label="Replay map notes"]');
  await replayNotes.locator('summary').press('Enter');
  await expect(replayNotes).toContainText('New notes stay with Map 2 only');
  await expect(replayNotes.getByRole('checkbox')).toHaveCount(0);
  await page.getByRole('button', { name: '4. Review & Carry', exact: true }).click();
  await expect(page.getByTestId('review-notes-card')).toBeVisible();
  checks.push('Second map completes the connected series. Review and replay notes are map-only.');

  for (const viewport of [{ width: 1024, height: 768 }, { width: 390, height: 844 }]) {
    await page.setViewportSize(viewport);
    await capture(`review-${viewport.width}.png`);
    const overflow = await page.evaluate(() => [...document.querySelectorAll('body *')].filter(element => {
      const rectangle = element.getBoundingClientRect();
      return rectangle.width > 0 && rectangle.right > window.innerWidth + 1;
    }).slice(0, 15).map(element => ({ tag: element.tagName, className: element.className, width: element.getBoundingClientRect().width })));
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1), false, `Horizontal overflow at ${viewport.width}px: ${JSON.stringify(overflow)}`);
  }
  assert.deepEqual(scriptErrors, []);
  checks.push('Tablet/mobile widths have no document overflow and no browser script errors');
  const playback = await browser.newContext({ viewport: { width: 1440, height: 900 }, serviceWorkers: 'block' });
  try {
    const attemptedExternal = [];
    await playback.route('**/*', route => {
      if (new URL(route.request().url()).origin === base) return route.continue();
      attemptedExternal.push(true);
      return route.abort();
    });
    const replay = await playback.newPage();
    replay.on('pageerror', err => scriptErrors.push(err.message));
    await replay.goto(base);
    await replay.getByRole('button', { name: 'Lab & Verification', exact: true }).click();
    await replay.getByRole('link', { name: 'Timed replay', exact: true }).click();
    const open = replay.getByRole('button', { name: 'Open replay', exact: true });
    const source = replay.getByLabel('Replay source', { exact: true });
    if (!sourceCoaching && !stage01) {
      await source.selectOption('HISTORICAL');
      await open.click();
      await expect(replay.getByRole('alert')).toContainText('source-coaching');
      await source.selectOption('SYNTHETIC');
    }
    await open.focus();
    await open.press('Enter');
    const cursor = replay.locator('[data-replay-cursor]');
    const play = replay.getByRole('button', { name: 'Play', exact: true });
    const speed = replay.getByLabel('Speed', { exact: true });
    await expect(cursor).toHaveText('File cursor 0');
    await expect(replay.locator('.observer-mode')).toHaveText('REPLAY SYNTHETIC');
    await play.focus();
    await play.press('Space');
    await expect(cursor).toHaveText('File cursor 2');
    await replay.getByRole('button', { name: 'Pause', exact: true }).press('Enter');
    await expect(play).toBeEnabled();
    await expect(replay.locator('[data-draft-action]')).toHaveCount(1);
    await expect(replay.getByText('Flint', { exact: true })).toHaveCount(0);
    await expect(replay.locator('.observer-result')).toHaveCount(0);
    await speed.focus();
    await speed.selectOption('2');
    await expect(speed).toHaveValue('2');
    await replay.screenshot({ path: path.join(artifacts, 'timed-replay-light.png'), fullPage: true });
    await replay.setViewportSize({ width: 720, height: 900 });
    await replay.evaluate(() => { document.body.style.zoom = '200%'; });
    assert.ok(await replay.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await replay.evaluate(() => { document.body.style.zoom = ''; });
    await replay.setViewportSize({ width: 360, height: 800 });
    await replay.getByRole('button', { name: 'Dark theme' }).click();
    await expect(cursor).toHaveText('File cursor 2');
    assert.ok(await replay.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await replay.screenshot({ path: path.join(artifacts, 'timed-replay-dark-mobile.png'), fullPage: true });
    await play.press('Enter');
    await expect(replay.getByRole('heading', { name: 'End of file' })).toBeVisible({ timeout: 10000 });
    await expect(cursor).toHaveText('File cursor 7');
    await expect(play).toBeDisabled();
    await expect(replay.locator('.observer-result')).toContainText('Harbor');
    await replay.getByRole('button', { name: 'New replay' }).press('Enter');
    await expect(cursor).toHaveText('File cursor 0');
    await expect(replay.locator('[data-draft-action], .observer-result')).toHaveCount(0);
    if (stage01) {
      await source.selectOption('HISTORICAL');
      await replay.getByRole('button', { name: 'New replay' }).click();
      const earlier = replay.getByRole('button', { name: 'Earlier cutoff' });
      const later = replay.getByRole('button', { name: 'Later cutoff' });
      const before = replay.getByText('Cloud9 dragon capture unconfirmed at this cutoff.', { exact: true });
      const after = replay.getByText('Cloud9 dragon capture confirmed at this cutoff.', { exact: true });
      await earlier.press('Enter');
      await expect(before).toBeVisible();
      await expect(after).toHaveCount(0);
      await expect(replay.locator('.observer-disclosure')).toContainText('team visibility are unverified');
      await expect(replay.locator('.observer-result')).toHaveCount(0);
      for (const width of [1440, 1280, 1024, 768, 360]) {
        await replay.setViewportSize({ width, height: 900 });
        await later.press('Enter');
        await expect(after).toBeVisible();
        assert.ok(await replay.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
        await earlier.press('Enter');
        await expect(before).toBeVisible();
        await expect(after).toHaveCount(0);
      }
      await replay.setViewportSize({ width: 768, height: 900 });
      await replay.evaluate(() => { document.body.style.zoom = '200%'; });
      assert.ok(await replay.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      await replay.evaluate(() => { document.body.style.zoom = ''; });
      const theme = replay.getByRole('button', { name: 'Dark theme' });
      await theme.click();
      await expect(theme).toHaveAttribute('aria-pressed', 'false');
      await later.press('Enter');
      await expect(after).toBeVisible();
      checks.push('Registered GRID objective review preserves earlier evidence and uses keyboard cutoffs across supported sizes and themes');
    } else if (sourceCoaching) {
      await source.selectOption('HISTORICAL');
      await replay.getByRole('button', { name: 'New replay' }).click();
      await expect(replay.locator('.observer-cutoff')).toContainText('RETROSPECTIVE_OBSERVER · VIRTUAL_FILE_ORDER');
      await play.click();
      await expect(replay.locator('[data-draft-action]').first()).toBeVisible();
      await expect(replay.locator('.observer-result')).toHaveCount(0);
    }
    assert.equal(attemptedExternal.length, 0);
    assert.deepEqual(scriptErrors, []);
    checks.push('Timed replay uses only loopback, holds a whole draft prefix while paused, changes speed, reaches EOF and resets with keyboard controls');
  } finally {
    await playback.close();
  }
  // Observe local UI structure only. No screenshots, traces or source strings in reports.
  let observerStep = "open session";
  try {
    // Install before navigation. Block external requests even if a regression adds one.
    let externalRequests = 0;
    let catalogRequests = 0;
    let unexpectedWrites = 0;
    await context.route('**/*', async route => {
      const request = route.request();
      const url = new URL(request.url());
      if (url.origin !== base) {
        externalRequests++;
        await route.abort();
        return;
      }
      if (url.pathname.startsWith('/v1/catalog/')) catalogRequests++;
      if (request.method() !== 'GET' && request.method() !== 'HEAD') {
        const createsSession = url.pathname === '/v1/retrospective/sessions';
        const movesCursor = /^\/v1\/retrospective\/sessions\/[a-z0-9]+$/.test(url.pathname)
          && ['seek', 'reset'].includes(request.postDataJSON()?.command);
        if (request.method() !== 'POST' || (!createsSession && !movesCursor)) {
          unexpectedWrites++;
          await route.abort();
          return;
        }
      }
      await route.continue();
    });
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.getByRole('button', { name: 'Lab & Verification', exact: true }).click();
    await page.getByRole('link', { name: 'Source-backed review' }).click();
    await page.getByRole('button', { name: 'Open local retrospective' }).click();
    if (sourceCoaching) {
      const cutoff = page.getByLabel('Replay cutoff', { exact: true });
      const observer = page.locator('.review-observer');
      const actions = observer.locator('[data-draft-action]');
      const result = observer.locator('.observer-result');
      const comparison = observer.getByRole('table', { name: 'Draft comparison by observed action order' });
      const generation = () => observer.locator('[data-generation]').getAttribute('data-generation').then(Number);
      const assertHistoricalFallback = async () => {
        assert.equal(await observer.locator('[data-draft-action] img, tbody img').count(), 0);
        assert.equal(await observer.locator('[data-draft-action] button, tbody button').count(), 0);
        assert.equal(await actions.getByRole('img', { name: /historical portrait unavailable/i }).count(), await actions.count());
        assert.equal(await observer.getByRole('button', { name: /confirm (?:pick|ban)|lock draft|activate plan/i }).count(), 0);
        await expect(observer.getByText('Read-only observer', { exact: true })).toBeVisible();
      };
      observerStep = "opening disclosure";
      await expect(actions).toHaveCount(1);
      await expect(result).toHaveCount(0);
      await assertHistoricalFallback();
      observerStep = "completed draft";
      await cutoff.selectOption('1');
      await expect(actions).toHaveCount(20);
      for (const side of ['blue', 'red']) {
        await expect(observer.locator(`[data-team-side="${side}"]`).getByText(`${side} side`, { exact: false })).toHaveCount(1);
        for (const kind of ['pick', 'ban']) {
          const group = observer.locator(`[data-draft-action][data-side="${side}"][data-kind="${kind}"]`);
          await expect(group).toHaveCount(5);
          assert.equal(await group.evaluateAll((elements, expectedKind) =>
            elements.every(element => element.textContent.toLowerCase().includes(expectedKind)), kind), true);
        }
      }
      observerStep = "map review";
      await cutoff.selectOption('3');
      await expect(result).toHaveCount(1);
      const initialGeneration = await generation();
      observerStep = "rewind";
      await cutoff.selectOption('2');
      await expect(result).toHaveCount(0);
      assert.equal(await generation(), initialGeneration + 1);
      observerStep = "opening comparison";
      await cutoff.selectOption('4');
      await expect(actions).toHaveCount(1);
      await expect(result).toHaveCount(0);
      await expect(comparison.locator('tbody tr')).toHaveCount(20);
      await expect(comparison.getByRole('cell', { name: 'Not yet observed', exact: true })).toHaveCount(19);
      await assertHistoricalFallback();
      // Compare inside the browser and return only a boolean to the test process.
      const priorCells = comparison.locator('tbody tr td:first-of-type');
      await priorCells.evaluateAll(cells => {
        window.__priorComparison = cells.map(cell => cell.textContent);
      });
      observerStep = "comparison after seek";
      await cutoff.selectOption('7');
      await expect(result).toHaveCount(1);
      await expect(actions).toHaveCount(20);
      assert.equal(await priorCells.evaluateAll(cells => {
        const same = cells.length === window.__priorComparison.length
          && cells.every((cell, i) => cell.textContent === window.__priorComparison[i]);
        delete window.__priorComparison;
        return same;
      }), true);
      await expect(observer.getByRole('button', { name: 'Next checkpoint' })).toBeDisabled();
      observerStep = "responsive review";
      for (const width of [1440, 1280, 1024, 768, 390, 360]) {
        await page.setViewportSize({ width, height: 900 });
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false);
      }
      observerStep = "reset";
      await observer.getByRole('button', { name: 'Reset replay' }).click();
      await expect(cutoff).toHaveValue('0');
      await expect(actions).toHaveCount(1);
      await expect(result).toHaveCount(0);
      await expect(comparison).toHaveCount(0);
      assert.equal(await generation(), initialGeneration + 2);
      observerStep = "restore";
      await page.reload();
      await expect(cutoff).toHaveValue('0');
      await expect(actions).toHaveCount(1);
      assert.equal(await generation(), initialGeneration + 2);
      observerStep = "cutoff and admission recovery";
      const commandPath = '**/v1/retrospective/sessions/*';
      for (const [code, message, recovery] of [
        ['STALE_CONTEXT', 'The replay cutoff changed.', 'Refresh session'],
        ['SOURCE_CHANGED', 'The admitted scenario changed.', 'Start new observer session'],
      ]) {
        await page.route(commandPath, route => route.fulfill({ status: 409, json: { error: { code } } }), { times: 1 });
        await observer.getByRole('button', { name: 'Next checkpoint' }).click();
        const alert = page.getByRole('alert');
        await expect(alert).toContainText(message);
        await expect(cutoff).toBeDisabled();
        await alert.getByRole('button', { name: recovery, exact: true }).click();
        await expect(alert).toHaveCount(0);
        await expect(cutoff).toBeEnabled();
        await expect(cutoff).toHaveValue('0');
      }
      checks.push('Distinct cutoff refresh and changed-admission recovery, both return to a confirmed observer session');
      checks.push('Read-only local observer shows observed picks, bans and prior turns; historical placeholders, rewind, reset and restore preserve disclosure');
    } else {
      await page.getByRole('alert').waitFor();
      checks.push('Disabled retrospective gives a local admission notice');
    }
    // Only counts may enter the regression error. Never log observed game data.
    observerStep = "request boundary (external=" + externalRequests + ", catalog=" + catalogRequests +
      ", writes=" + unexpectedWrites + ", script errors=" + scriptErrors.length + ")";
    assert.equal(externalRequests, 0);
    assert.equal(catalogRequests, 0);
    assert.equal(unexpectedWrites, 0);
    assert.equal(scriptErrors.length, 0);
  } catch {
    throw new Error(`Local retrospective browser regression failed at ${observerStep}; match contents withheld.`);
  }
  await page.getByRole('link', { name: 'Delayed series', exact: true }).click();
  await expect(page.getByRole('status')).toContainText('Start the local server with a GRID series ID');
  const delayed = {
    schema_version: '1.0', mode: 'DELAYED_ANALYSIS', status: 'ready', series_id: '42',
    declared_source_delay_seconds: 300, revision: 1, last_successful_fetch_at: '2026-12-02T12:00:00Z',
    last_successful_fetch_age_seconds: 0, failure: null,
    snapshot: { started: true, finished: false, games_observed: 1, teams: [
      { team_id: 'a', name: 'Aurora', score: 0, kills: 0 },
      { team_id: 'b', name: 'Ember', score: null, kills: null },
    ] },
  };
  let nextDelayed = delayed;
  await page.route('**/v1/delayed-analysis/series', route => route.fulfill({ json: nextDelayed }));
  await page.setViewportSize({ width: 360, height: 844 });
  await page.reload();
  await expect(page.getByRole('heading', { name: 'In progress', exact: true })).toBeVisible();
  await expect(page.getByText('Provider delay · 5 minutes')).toBeVisible();
  await expect(page.getByText('Last successful fetch · 0 s ago')).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Aurora', exact: true })).toBeVisible();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false);
  const teamCard = await page.locator('.observed-team').first().boundingBox();
  assert.ok(teamCard && teamCard.width >= 260);
  const sourceEvidence = page.getByText('Evidence and disclosure', { exact: true });
  await sourceEvidence.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByText('GRID series ID', { exact: true })).toBeVisible();
  await page.keyboard.press('Enter');
  await expect(page.getByText('GRID series ID', { exact: true })).not.toBeVisible();
  const theme = page.getByRole('button', { name: 'Dark theme' });
  const startingTheme = await theme.getAttribute('aria-pressed');
  await theme.click();
  await expect(theme).toHaveAttribute('aria-pressed', startingTheme === 'true' ? 'false' : 'true');
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false);
  await theme.click();
  await capture('fictional-delayed-series-360.png', false);
  nextDelayed = { ...delayed, status: 'stale', failure: 'TRANSPORT_UNAVAILABLE', last_successful_fetch_age_seconds: 15 };
  await expect(page.getByRole('status')).toContainText('Showing the last confirmed snapshot', { timeout: 10000 });
  await expect(page.getByText('Last successful fetch · 15 s ago')).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Aurora', exact: true })).toBeVisible();
  nextDelayed = { ...delayed, revision: 2, snapshot: { ...delayed.snapshot, finished: true } };
  await expect(page.getByRole('heading', { name: 'Complete', exact: true })).toBeVisible({ timeout: 10000 });
  await expect(page.getByRole('status')).toContainText('Receiving confirmed snapshots');
  assert.deepEqual(scriptErrors, []);
  checks.push('Delayed observer separates provider delay and fetch age, keeps stale values and recovers at 360px with both themes and keyboard evidence');
  if (!serverIsRunning()) throw new Error('The owned API server stopped during the browser workflow.');
  report = { status: 'PASS', browser: browser.version(), checks, workspace_id: workspaceId };
} catch (error) {
  recordFailure(error);
} finally {
  try {
    if (browser) await browser.close();
  } catch (error) {
    recordFailure(error);
  } finally {
    try {
      await stopServer();
    } catch (error) {
      recordFailure(error);
    } finally {
      if (log) {
        server?.stdout?.unpipe(log);
        server?.stderr?.unpipe(log);
        await new Promise(resolve => log.end(resolve));
      }
    }
  }
}
await writeFile(reportPath, JSON.stringify(report, null, 2) + '\n');
console.log(JSON.stringify(report, null, 2));
if (failure) {
  console.error(failure instanceof Error ? failure.stack : String(failure));
  process.exitCode = 1;
}
