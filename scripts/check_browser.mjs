/** Exercise the connected coaching workflow against a real local API and database. */
import assert from 'node:assert/strict';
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
const artifacts = path.join(root, '.test-artifacts');
await mkdir(artifacts, { recursive: true });
const reportPath = path.join(artifacts, 'browser-check.json');
const checks = [];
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
  const deadline = Date.now() + 20000;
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
  server = spawn(python, ['scripts/dev.py', '--port', String(port), '--data-dir', databaseDirectory], {
    cwd: root, stdio: ['ignore', 'pipe', 'pipe'], env: { ...process.env, RIFT_DATABASE_URL: '' },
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
  const page = await context.newPage();
  async function capture(filename) {
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({ path: path.join(artifacts, filename), fullPage: true });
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
  const first = await snapshot();
  assert.equal(first.draft.draft_version, 0);
  assert.equal(first.model_result.estimate, null);
  checks.push('Workspace creation and explicit unavailable forecast');
  await capture('draft-desktop.png');

  await page.getByRole('button', { name: 'Fill legal fixture draft', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Lock draft', exact: true })).toBeVisible({ timeout: 20000 });
  assert.equal((await snapshot()).draft.actions.length, 20);
  await page.getByRole('button', { name: 'Lock draft', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Activate plan', exact: true })).toBeVisible();
  assert.equal((await snapshot()).plan.lifecycle, 'PROPOSED');
  assert.equal((await snapshot()).context.plan_id, null);
  await page.getByRole('button', { name: 'Activate plan', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Next checkpoint', exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Acknowledge check', exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Accept option', exact: true })).toHaveCount(0);
  checks.push('Twenty legal actions, explicit lock and human plan activation');

  await page.getByRole('button', { name: 'Seek to 09:00', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Accept option', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Accept option', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Accept option', exact: true })).toHaveCount(0);
  let state = await snapshot();
  const option = state.recommendations.find(item => item.kind === 'ACTION_OPTION' && item.lifecycle === 'ACTIVE');
  assert.equal(option.coach_response, 'ACCEPTED');
  assert.equal(option.execution_status, 'UNKNOWN');
  await capture('replay-desktop.png');
  await page.getByRole('button', { name: 'Seek to 11:00', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Acknowledge check', exact: true })).toBeVisible();
  state = await snapshot();
  assert.equal(state.recommendations.find(item => item.recommendation_id === option.recommendation_id).lifecycle, 'REVOKED');
  checks.push('Known prerequisites admit an option; changed conditions withdraw it; acceptance preserves unknown execution');

  await page.getByRole('button', { name: 'Seek to 20:00', exact: true }).click();
  await expect.poll(async () => (await snapshot()).replay.cursor_game_ms).toBe(1200000);
  await expect(page.getByRole('button', { name: 'Confirm result & review', exact: true })).toHaveCount(0);
  assert.equal((await snapshot()).replay.outcome_available, false);
  await page.getByRole('button', { name: 'Seek to 20:01', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Confirm result & review', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Confirm result & review', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Prepare map 2', exact: true })).toBeVisible();
  state = await snapshot();
  assert.equal(state.review.accepted_options, 1);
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
  checks.push('Second map completes the connected series');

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
