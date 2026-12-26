/** Stage 4 shared browser workspace E2E check across 3 isolated BrowserContexts (PA36 / Visual QA). */
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { chmod, mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { createServer } from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const requireFrontend = createRequire(path.join(root, 'frontend/package.json'));
const { chromium } = requireFrontend('playwright');

const artifacts = path.join(root, '.test-artifacts');
await mkdir(artifacts, { recursive: true });
const reportPath = path.join(artifacts, 'stage04-shared-ui.json');
const python =
  process.env.RIFT_PYTHON ??
  path.join(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');

function selectPort() {
  const probe = createServer();
  return new Promise((resolve, reject) => {
    probe.once('error', reject);
    probe.listen({ host: '127.0.0.1', port: 0, exclusive: true }, () => {
      const { port } = probe.address();
      probe.close((err) => (err ? reject(err) : resolve(port)));
    });
  });
}

async function waitReady(baseUrl, timeoutMs = 25000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const resp = await fetch(`${baseUrl}/v1/auth/me`);
      if (resp.ok) {
        const body = await resp.json();
        if (body.auth_mode === 'SHARED_STAFF') return;
      }
    } catch {
      // Server still booting.
    }
    await new Promise((r) => setTimeout(r, 150));
  }
  throw new Error(`Shared staff server at ${baseUrl} did not become ready in ${timeoutMs}ms.`);
}

async function checkOverflowAndThemes(page, label, screenshotPrefix) {
  const results = {};
  for (const theme of ['light', 'dark']) {
    await page.evaluate((t) => {
      document.documentElement.dataset.theme = t;
    }, theme);
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.waitForTimeout(120);
    if (screenshotPrefix) {
      await page.screenshot({
        path: path.join(artifacts, `${screenshotPrefix}-${theme}.png`),
        fullPage: false,
      });
    }
    for (const width of [1440, 720, 360]) {
      await page.setViewportSize({ width, height: 900 });
      await page.waitForTimeout(80);
      const metrics = await page.evaluate(() => ({
        innerWidth: window.innerWidth,
        scrollWidth: document.documentElement.scrollWidth,
      }));
      assert.ok(
        metrics.scrollWidth <= metrics.innerWidth + 1,
        `${label} (${theme} @ ${width}px) horizontal overflow: scrollWidth=${metrics.scrollWidth} > innerWidth=${metrics.innerWidth}`,
      );
      results[`${theme}_${width}`] = metrics;
    }
  }
  await page.evaluate(() => {
    document.documentElement.dataset.theme = 'light';
  });
  await page.setViewportSize({ width: 1440, height: 900 });
  return results;
}

const tempRoot = await mkdtemp(path.join(os.tmpdir(), 'kairon-stage04-ui-'));
const pgDir = path.join(tempRoot, 'pg');
const authFile = path.join(tempRoot, 'shared_auth.json');

const tokens = {
  coachA: randomBytes(24).toString('base64url'),
  analystA: randomBytes(24).toString('base64url'),
  coachB: randomBytes(24).toString('base64url'),
};

await writeFile(
  authFile,
  JSON.stringify({
    session_secret: randomBytes(32).toString('hex'),
    accounts: [
      {
        actor_id: 'coach-a-1',
        display_name: 'Elena (Head Coach)',
        team_id: 'team-aurora',
        role: 'COACH',
        token: tokens.coachA,
      },
      {
        actor_id: 'analyst-a-1',
        display_name: 'Nora (Lead Analyst)',
        team_id: 'team-aurora',
        role: 'ANALYST',
        token: tokens.analystA,
      },
      {
        actor_id: 'coach-b-1',
        display_name: 'Viktor (Rival Coach)',
        team_id: 'team-ember',
        role: 'COACH',
        token: tokens.coachB,
      },
    ],
  }),
  'utf8',
);
await chmod(authFile, 0o600);

const port = await selectPort();
const baseUrl = `http://127.0.0.1:${port}`;
let server;
let browser;
const checks = [];
const pageErrors = [];

try {
  server = spawn(
    python,
    [
      path.join(root, 'scripts/dev.py'),
      '--port',
      String(port),
      '--data-dir',
      pgDir,
      '--shared-auth-config',
      authFile,
    ],
    { cwd: root, stdio: ['ignore', 'pipe', 'pipe'] },
  );

  await waitReady(baseUrl);

  browser = await chromium.launch({ headless: true, executablePath: process.env.RIFT_BROWSER_EXECUTABLE });
  const chromiumVersion = browser.version();

  const attachErrorTrap = (ctxName, page) => {
    page.on('pageerror', (err) => {
      pageErrors.push({ context: ctxName, message: String(err) });
    });
  };

  // --- Context 1: Coach Team A ---
  const ctxCoachA = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const pageCoachA = await ctxCoachA.newPage();
  attachErrorTrap('coach_team_a', pageCoachA);

  await pageCoachA.goto(baseUrl, { waitUntil: 'networkidle' });
  await pageCoachA.getByRole('heading', { name: 'Sign in to Kairon Rift' }).waitFor();
  await pageCoachA.getByLabel('Staff access token').fill(tokens.coachA);
  await pageCoachA.getByRole('button', { name: 'Sign in' }).click();

  const coachPill = pageCoachA.getByTestId('staff-identity');
  await coachPill.waitFor();
  const coachPillText = await coachPill.innerText();
  assert.ok(coachPillText.includes('Elena') && coachPillText.includes('COACH') && coachPillText.includes('team-aurora'));

  // Verify token is never stored in browser storage.
  const storageDump = await pageCoachA.evaluate(() => ({
    local: JSON.stringify(window.localStorage),
    session: JSON.stringify(window.sessionStorage),
  }));
  assert.ok(!storageDump.local.includes(tokens.coachA), 'Token leaked to localStorage');
  assert.ok(!storageDump.session.includes(tokens.coachA), 'Token leaked to sessionStorage');
  checks.push({ name: 'coach_signin_and_zero_storage_leak', status: 'PASS' });

  // Create synthetic series and verify URL-addressable workspace + Copy workspace link.
  await pageCoachA.getByRole('button', { name: 'Create synthetic series' }).click();
  await pageCoachA.waitForURL(/\?workspace=ws-/);
  const sharedUrl = pageCoachA.url();
  await pageCoachA.getByRole('button', {name:'Copy workspace link'}).waitFor();
  const beforeHeaderTest = pageCoachA.viewportSize();
  for (const width of [1366,1280,1120]) {
    await pageCoachA.setViewportSize({width,height:768});
    await pageCoachA.evaluate(() => document.fonts.ready);
    const bar = await pageCoachA.locator('header.kr-global-bar').evaluate(el => ({
      height:el.getBoundingClientRect().height, overflow:el.scrollWidth - el.clientWidth,
      labels:[...el.querySelectorAll('.kr-density-toggle button, .theme-toggle')].map(b => b.getBoundingClientRect().height)
    }));
    assert.ok(bar.height <= 52 && bar.overflow <= 1 && bar.labels.every(height => height <= 34), JSON.stringify({width,bar}));
  }
  await pageCoachA.setViewportSize(beforeHeaderTest);
  const workspaceId = new URL(sharedUrl).searchParams.get('workspace');
  assert.ok(workspaceId && workspaceId.startsWith('ws-'));

  await pageCoachA.getByRole('button', { name: 'Copy workspace link' }).click();
  await pageCoachA.locator('.copy-feedback').waitFor();
  checks.push({ name: 'url_sync_and_copy_link', status: 'PASS', workspace_id: workspaceId });

  // Visual QA overflow + light/dark screenshots for Coach view.
  const coachLayout = await checkOverflowAndThemes(pageCoachA, 'coach_draft', 'stage04-coach');
  checks.push({ name: 'coach_visual_qa_light_dark_overflow', status: 'PASS', viewports: coachLayout });

  // Coach commits first ban action via UI.
  const coachPoolButtons = pageCoachA
    .getByRole('group', { name: 'Draft champions', exact: true })
    .getByRole('button');
  await coachPoolButtons.first().click();
  const coachConfirmBtn = pageCoachA.getByRole('button', { name: /Confirm ban/i });
  await coachConfirmBtn.waitFor({ state: 'visible' });
  await pageCoachA.waitForFunction(
    () => {
      const btn = [...document.querySelectorAll('button')].find((b) => /Confirm ban/i.test(b.textContent || ''));
      return Boolean(btn && !btn.disabled);
    },
    undefined,
    { timeout: 10000 },
  );
  await coachConfirmBtn.click();
  await pageCoachA.waitForFunction(() => /Turn 2 \/ 20/i.test(document.body.textContent || ''));

  // --- Context 2: Analyst Team A joins via exact shared URL ---
  const ctxAnalystA = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const pageAnalystA = await ctxAnalystA.newPage();
  attachErrorTrap('analyst_team_a', pageAnalystA);

  await pageAnalystA.goto(sharedUrl, { waitUntil: 'networkidle' });
  await pageAnalystA.getByRole('heading', { name: 'Sign in to Kairon Rift' }).waitFor();
  assert.ok((await pageAnalystA.locator('main').innerText()).includes(workspaceId));
  await pageAnalystA.getByLabel('Staff access token').fill(tokens.analystA);
  await pageAnalystA.getByRole('button', { name: 'Sign in' }).click();

  await pageAnalystA.getByTestId('staff-identity').waitFor();
  const analystPillText = await pageAnalystA.getByTestId('staff-identity').innerText();
  assert.ok(analystPillText.includes('Nora') && analystPillText.includes('ANALYST') && analystPillText.includes('team-aurora'));
  assert.equal(new URL(pageAnalystA.url()).searchParams.get('workspace'), workspaceId);
  await pageAnalystA.getByRole('heading', { name: 'Draft workspace' }).waitFor();

  // Verify Coach-only draft controls are visibly disabled with Coach authority required hint even on an available champion.
  await pageAnalystA
    .getByRole('group', { name: 'Draft champions', exact: true })
    .getByRole('button')
    .nth(1)
    .click();
  await pageAnalystA.waitForFunction(() =>
    (document.body.textContent || '').includes('Server verified this ban'),
  );
  const analystConfirmBtn = pageAnalystA.getByRole('button', { name: /Confirm ban/i });
  assert.equal(await analystConfirmBtn.isDisabled(), true, 'Analyst Confirm ban must be disabled');
  assert.ok((await pageAnalystA.locator('main').innerText()).includes('Coach authority required'));
  await pageAnalystA.evaluate(() => window.scrollTo(0, 0));
  const analystLayout = await checkOverflowAndThemes(pageAnalystA, 'analyst_draft', 'stage04-analyst');
  checks.push({ name: 'analyst_shared_url_join_and_role_hints', status: 'PASS', viewports: analystLayout });

  // Coach completes and locks draft via UI so Strategy plan is proposed.
  await pageCoachA.getByRole('button', { name: 'Fill legal fixture draft' }).click();
  await pageCoachA.getByRole('button', { name: 'Lock draft' }).waitFor({ state: 'visible', timeout: 25000 });
  await pageCoachA.getByRole('button', { name: 'Lock draft' }).click();
  await pageCoachA.getByRole('button', { name: 'Review full plan first', exact: true }).click();
  await pageCoachA.getByRole('button', { name: 'Activate plan', exact: true }).waitFor({ state: 'visible', timeout: 15000 });

  // Analyst navigates to Strategy plan -> live sync updates snapshot, Activate plan is disabled + 403 FORBIDDEN_ROLE via direct API.
  await pageAnalystA.getByRole('button', { name: '2. Active Plan', exact: true }).click();
  const analystActivateBtn = pageAnalystA.getByRole('button', { name: 'Activate plan', exact: true });
  await analystActivateBtn.waitFor({ state: 'visible', timeout: 10000 });
  assert.equal(await analystActivateBtn.isDisabled(), true, 'Analyst Activate plan must be disabled');

  const analystDirectActivate = await pageAnalystA.evaluate(async (wsId) => {
    const snap = await (await fetch(`/v1/workspaces/${encodeURIComponent(wsId)}/snapshot`, { credentials: 'same-origin' })).json();
    const res = await fetch(`/v1/plans/${encodeURIComponent(snap.plan.plan_id)}/activate`, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        schema_version: '1.0',
        workspace_id: wsId,
        context_ref: snap.context_ref,
        expected_state_version: snap.context.state_version,
        idempotency_key: crypto.randomUUID(),
        expected_plan_version: snap.plan.plan_version,
        selected_revision: snap.plan.plan_version,
        originating_context_hash: snap.plan.originating_context_ref.context_hash,
      }),
    });
    return { status: res.status, body: await res.json() };
  }, workspaceId);
  assert.equal(analystDirectActivate.status, 403);
  assert.equal(analystDirectActivate.body.error.code, 'FORBIDDEN_ROLE');
  checks.push({ name: 'analyst_plan_activation_blocked_ui_and_api', status: 'PASS' });

  // Coach activates plan -> Analyst live-syncs to "Coach activated" WITHOUT page reload!
  await pageCoachA.getByRole('button', { name: 'Activate plan', exact: true }).click();
  await pageCoachA.getByRole('heading', { name: 'Map replay' }).waitFor({ timeout: 10000 });
  await pageAnalystA.getByText('Coach activated').waitFor({ timeout: 10000 });
  checks.push({ name: 'multi_client_live_sync_without_reload', status: 'PASS' });

  // Offline / online reconnect recovery on Analyst context.
  await ctxAnalystA.setOffline(true);
  await pageAnalystA.getByRole('button', { name: 'Refresh workspace' }).click();
  await pageAnalystA.getByRole('alert').filter({ hasText: 'Connection needs attention' }).waitFor({ timeout: 8000 });
  await ctxAnalystA.setOffline(false);
  await pageAnalystA.evaluate(() => window.dispatchEvent(new Event('online')));
  await pageAnalystA.getByRole('alert').waitFor({ state: 'detached', timeout: 10000 });
  checks.push({ name: 'offline_online_reconnect_recovery', status: 'PASS' });

  // Stale-write 409 conflict recovery on Coach A (fresh workspace so draft is open).
  await pageCoachA.getByRole('button', { name: 'New / Switch series', exact: true }).click();
  await pageCoachA.getByRole('button', { name: 'Create synthetic series' }).click();
  await pageCoachA.waitForFunction(
    (oldId) => {
      const id = new URLSearchParams(window.location.search).get('workspace');
      return Boolean(id && id !== oldId);
    },
    workspaceId,
  );
  const conflictWsId = new URL(pageCoachA.url()).searchParams.get('workspace');
  await pageCoachA
    .getByRole('group', { name: 'Draft champions', exact: true })
    .locator('button:not([disabled])')
    .first()
    .click();
  await pageCoachA.waitForFunction(
    () => {
      const btn = [...document.querySelectorAll('button')].find((b) => /Confirm ban/i.test(b.textContent || ''));
      return Boolean(btn && !btn.disabled);
    },
    undefined,
    { timeout: 10000 },
  );

  // Out-of-band concurrent commit advances server state_version before Coach clicks Confirm ban.
  const oobStatus = await pageCoachA.evaluate(async (wsId) => {
    const snap = await (await fetch(`/v1/workspaces/${encodeURIComponent(wsId)}/snapshot`, { credentials: 'same-origin' })).json();
    const avail = snap.draft.pool.filter((c) => c.available);
    const res = await fetch(`/v1/drafts/${encodeURIComponent(snap.draft.draft_id)}/actions`, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        schema_version: '1.0',
        workspace_id: wsId,
        context_ref: snap.context_ref,
        expected_state_version: snap.context.state_version,
        idempotency_key: crypto.randomUUID(),
        expected_draft_version: snap.draft.draft_version,
        action: { ...snap.draft.next_action, champion_id: avail[1].champion_id },
      }),
    });
    return res.status;
  }, conflictWsId);
  assert.equal(oobStatus, 200);

  await pageCoachA.getByRole('button', { name: /Confirm ban/i }).click();
  const conflictAlert = pageCoachA.getByRole('alert').filter({ hasText: 'This workspace changed' });
  await conflictAlert.waitFor({ timeout: 8000 });
  await conflictAlert.getByRole('button', { name: 'Refresh', exact: true }).click();
  await conflictAlert.waitFor({ state: 'detached', timeout: 8000 });
  checks.push({ name: 'stale_write_409_recovery_banner', status: 'PASS' });

  // --- Context 3: Coach Team B attempts to open Team A's exact shared URL ---
  const ctxCoachB = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const pageCoachB = await ctxCoachB.newPage();
  attachErrorTrap('coach_team_b', pageCoachB);

  await pageCoachB.goto(sharedUrl, { waitUntil: 'networkidle' });
  await pageCoachB.getByRole('heading', { name: 'Sign in to Kairon Rift' }).waitFor();
  await pageCoachB.getByLabel('Staff access token').fill(tokens.coachB);
  await pageCoachB.getByRole('button', { name: 'Sign in' }).click();

  await pageCoachB.getByRole('alert').filter({ hasText: 'Team access denied' }).waitFor({ timeout: 8000 });
  await pageCoachB.getByRole('heading', { name: 'Team isolation active' }).waitFor();
  const teamBText = await pageCoachB.locator('main').innerText();
  assert.ok(!teamBText.includes('Aurora'), 'Team A state leaked into Team B DOM');
  await pageCoachB.screenshot({
    path: path.join(artifacts, 'stage04-team-b-denied.png'),
    fullPage: false,
  });

  const teamBDirectApi = await pageCoachB.evaluate(async (wsId) => {
    const res = await fetch(`/v1/workspaces/${encodeURIComponent(wsId)}/snapshot`, { credentials: 'same-origin' });
    return { status: res.status, body: await res.json() };
  }, workspaceId);
  assert.equal(teamBDirectApi.status, 403);
  assert.equal(teamBDirectApi.body.error.code, 'FORBIDDEN_TEAM');
  checks.push({ name: 'team_b_cross_team_denial_ui_and_api', status: 'PASS' });

  assert.equal(pageErrors.length, 0, `Unexpected page errors: ${JSON.stringify(pageErrors)}`);

  const report = {
    schema_version: '1.0',
    generated_at_utc: new Date().toISOString(),
    environment: {
      os_platform: os.platform(),
      os_release: os.release(),
      arch: os.arch(),
      node: process.version,
      browser_tested: `Chromium ${chromiumVersion}`,
      cross_os_matrix: {
        macos_chromium: `TESTED_PASS (${chromiumVersion})`,
        windows_edge: 'PENDING_CROSS_OS_MATRIX',
        linux_firefox: 'PENDING_CROSS_OS_MATRIX',
      },
    },
    page_errors: pageErrors.length,
    screenshots: [
      '.test-artifacts/stage04-coach-light.png',
      '.test-artifacts/stage04-coach-dark.png',
      '.test-artifacts/stage04-analyst-light.png',
      '.test-artifacts/stage04-analyst-dark.png',
      '.test-artifacts/stage04-team-b-denied.png',
    ],
    checks,
    verdict: 'PASS',
  };
  await writeFile(reportPath, JSON.stringify(report, null, 2) + '\n', 'utf8');
  console.log(JSON.stringify(report, null, 2));
} finally {
  if (browser) await browser.close();
  if (server && server.exitCode === null) {
    server.kill('SIGINT');
    await new Promise((resolve) => {
      const timer = setTimeout(() => {
        server.kill('SIGKILL');
        resolve();
      }, 10000);
      server.once('exit', () => {
        clearTimeout(timer);
        resolve();
      });
    });
  }
  await rm(tempRoot, { recursive: true, force: true });
}
