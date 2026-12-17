/** Stage 5 Plan Monitor, 2 s on-demand detail, PA37 perspective, & PA38 Review-to-Next-Draft E2E check. */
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
const reportPath = path.join(artifacts, 'stage05-monitor-ui.json');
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

async function signIn(page, baseUrl, token, workspaceId = null) {
  const url = workspaceId ? `${baseUrl}/?workspace=${encodeURIComponent(workspaceId)}` : baseUrl;
  await page.goto(url, { waitUntil: 'networkidle' });
  await page.getByLabel('Staff access token').fill(token);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await page.getByTestId('staff-identity').waitFor({ state: 'visible', timeout: 10000 });
}

async function checkOverflowAndThemes(page, label, screenshotPrefix) {
  const results = {};
  for (const theme of ['light', 'dark']) {
    const themeToggle = page.getByRole('button', { name: 'Dark theme', exact: true }).first();
    if (await themeToggle.getAttribute('aria-pressed') !== String(theme === 'dark')) await themeToggle.click();
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.waitForTimeout(150);
    if (screenshotPrefix) {
      await page.screenshot({
        path: path.join(artifacts, `${screenshotPrefix}-${theme}.png`),
        fullPage: true,
      });
    }
    for (const width of [1440, 1280, 1024, 768, 390, 360]) {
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
  const toggle = page.getByRole('button', { name: 'Dark theme', exact: true }).first();
  if (await toggle.getAttribute('aria-pressed') === 'true') await toggle.click();
  await page.setViewportSize({ width: 1440, height: 900 });
  return results;
}

const tempRoot = await mkdtemp(path.join(os.tmpdir(), 'kairon-stage05-ui-'));
const pgDir = path.join(tempRoot, 'pg');
const authFile = path.join(tempRoot, 'shared_auth.json');

const tokens = {
  coachA: randomBytes(24).toString('base64url'),
  analystA: randomBytes(24).toString('base64url'),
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
    ],
  }),
  'utf8',
);
await chmod(authFile, 0o600);

const port = await selectPort();
const baseUrl = `http://127.0.0.1:${port}`;
const server = spawn(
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
  {
    cwd: root,
    stdio: ['ignore', 'pipe', 'pipe'],
  },
);

let serverLogs = '';
server.stdout.on('data', (chunk) => {
  serverLogs += chunk.toString();
});
server.stderr.on('data', (chunk) => {
  serverLogs += chunk.toString();
});

const pageErrors = [];
const consoleErrors = [];
let browser;

try {
  await waitReady(baseUrl);
  browser = await chromium.launch({
    headless: true,
    ...(process.env.RIFT_BROWSER_EXECUTABLE ? { executablePath: process.env.RIFT_BROWSER_EXECUTABLE } : {}),
  });

  const coachCtx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const analystCtx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const coachPage = await coachCtx.newPage();
  const analystPage = await analystCtx.newPage();

  for (const [who, p] of [
    ['coach', coachPage],
    ['analyst', analystPage],
  ]) {
    p.on('pageerror', (err) => pageErrors.push(`${who}: ${err.message}`));
    p.on('console', (msg) => {
      if (msg.type() === 'error') consoleErrors.push(`${who}: ${msg.text()}`);
    });
  }

  // 1. Coach A signs in, creates synthetic series, completes & locks Map 1 draft, activates plan -> Replay.
  await signIn(coachPage, baseUrl, tokens.coachA);
  await coachPage.getByLabel('Rehearsal scenario').selectOption('rehearsal-bo3-visible');
  await coachPage.getByRole('button', { name: 'Create synthetic series' }).click();
  await coachPage.waitForURL(/\?workspace=ws-/);
  await coachPage.getByRole('button', { name: 'Fill legal fixture draft' }).waitFor({ state: 'visible', timeout: 15000 });

  const workspaceId = new URL(coachPage.url()).searchParams.get('workspace');
  assert.ok(workspaceId && workspaceId.startsWith('ws-'), `Expected workspace id in URL, got ${coachPage.url()}`);

  await coachPage.locator('.kr-series-roster summary').click();
  await coachPage.getByRole('button', { name: 'Load fictional six' }).click();
  await coachPage.getByRole('button', { name: 'Register roster and confirm five' }).click();
  await coachPage.getByText('Five have available picks').waitFor({ state: 'visible' });
  await coachPage.getByRole('button', { name: 'Fill legal fixture draft' }).click();
  const lockBtn = coachPage.getByRole('button', { name: 'Lock draft' });
  await lockBtn.waitFor({ state: 'visible', timeout: 25000 });
  await lockBtn.click();

  const confirmActivateBtn = coachPage.getByRole('button', { name: 'Confirm & Activate Plan', exact: true });
  await confirmActivateBtn.waitFor({ state: 'visible', timeout: 15000 });
  await confirmActivateBtn.click();

  // 2. Replay view: advance replay cursor to 10:00 (600 s) so 09:00–10:00 is within AS_KNOWN_THEN, then inspect Plan Monitor.
  await coachPage.getByTestId('plan-monitor-panel').waitFor({ state: 'visible', timeout: 15000 });
  await coachPage.getByRole('button', { name: 'Seek to 09:00' }).click();
  const dial = coachPage.getByTestId('replay-deadline');
  await dial.waitFor({ state: 'visible', timeout: 10000 });
  assert.match(await dial.innerText(), /00:50/);
  await dial.screenshot({ path: path.join(artifacts, 'stage05-replay-deadline.png') });
  await coachPage.getByRole('button', { name: 'Seek to 10:00' }).click();
  await coachPage.getByTestId('monitor-perspective-select').selectOption('OBSERVER');
  await coachPage.getByTestId('monitor-preset-540').click();
  await coachPage.waitForFunction(
    () => document.querySelector('[data-testid="monitor-window-status"]')?.textContent?.includes('OPEN'),
    { timeout: 10000 },
  );

  assert.match(await coachPage.getByTestId('monitor-observation').innerText(), /Inspection only.*10:00/);
  assert.equal(await coachPage.getByTestId('replay-deadline').count(), 0);
  assert.equal(await coachPage.getByTestId('plan-monitor-panel').getByText('Advice: Active').count(), 0);

  // Open provenance drawer and verify exact contract markers.
  const drawer = coachPage.getByTestId('monitor-provenance-drawer');
  await drawer.locator('summary').click();
  const drawerText = await drawer.innerText();
  for (const token of [
    'OBSERVER_SPATIAL_PROXY',
    'TEAM_VISION_UNKNOWN',
    'OBSERVED_OBJECTIVE',
    'SCRIM_FEED_NOT_PROVISIONED',
    'M08 ABSTAIN',
    'MODEL_NOT_ADMITTED',
  ]) {
    assert.ok(drawerText.includes(token), `Provenance drawer missing ${token}`);
  }

  // Verify 2 s detail is strictly on-demand (not loaded until clicked).
  assert.equal(await coachPage.getByTestId('monitor-2s-detail').count(), 0);
  await coachPage.getByTestId('load-2s-detail').click();
  await coachPage.getByTestId('monitor-2s-detail').waitFor({ state: 'visible', timeout: 10000 });
  const detailText = await coachPage.getByTestId('monitor-2s-detail').innerText();
  assert.ok(detailText.includes('On-demand 2 s spatial detail'), 'Expected 2 s spatial detail header');

  // Capture Light & Dark screenshots of Replay Plan Monitor and check overflow.
  const replayMetrics = await checkOverflowAndThemes(
    coachPage,
    'replay-plan-monitor',
    'stage05-monitor-replay',
  );

  // Loss-of-evidence withdrawal at 09:40 -> UNKNOWN.
  await coachPage.getByTestId('monitor-preset-580').click();
  await coachPage.waitForFunction(
    () => document.querySelector('[data-testid="monitor-window-status"]')?.textContent?.includes('UNKNOWN'),
    { timeout: 10000 },
  );

  // AS_KNOWN_THEN gate: at 09:00 (540 s), enabling late correction must NOT leak the future 10:10 (610 s) reversal.
  await coachPage.getByTestId('monitor-perspective-select').selectOption('OBSERVER');
  await coachPage.getByTestId('monitor-preset-540').click();
  await coachPage.waitForFunction(
    () => document.querySelector('[data-testid="monitor-window-status"]')?.textContent?.includes('OPEN'),
    { timeout: 10000 },
  );
  assert.equal(await coachPage.getByTestId('mark-correction-mark-open-540').count(), 0);
  await coachPage.getByTestId('monitor-include-correction').check();
  await coachPage.waitForTimeout(300);
  assert.equal(
    await coachPage.getByTestId('mark-correction-mark-open-540').count(),
    0,
    'Future 610 s reversal must NOT leak at 540 s cutoff',
  );

  // At 10:10 (610 s) preset with include_correction checked, late reversal attaches separately while original is preserved.
  await coachPage.getByTestId('monitor-preset-610').click();
  await coachPage.getByTestId('mark-correction-mark-open-540').waitFor({ state: 'visible', timeout: 10000 });
  const origText = await coachPage.getByTestId('mark-original-mark-open-540').innerText();
  const corrText = await coachPage.getByTestId('mark-correction-mark-open-540').innerText();
  assert.ok(origText.includes('AS_KNOWN_THEN'), 'Original evidence missing AS_KNOWN_THEN');
  assert.ok(corrText.includes('REVERSED_PURCHASE'), 'Correction card missing REVERSED_PURCHASE');

  // The independent clock does not cover missing spatial evidence. NPC observations remain redacted.
  await coachPage.getByTestId('monitor-preset-580').click();
  await coachPage.getByTestId('monitor-perspective-select').selectOption('TEAM');
  await coachPage.waitForFunction(
    () => document.querySelector('[data-testid="monitor-window-status"]')?.textContent?.includes('UNKNOWN'),
    { timeout: 10000 },
  );
  await coachPage.getByTestId('load-2s-detail').click();
  await coachPage.getByTestId('monitor-2s-detail').waitFor({ state: 'visible', timeout: 10000 });
  const teamDetailText = await coachPage.getByTestId('monitor-2s-detail').innerText();
  assert.ok(teamDetailText.includes('OBSERVER_ONLY_REDACTED'), 'TEAM detail missing OBSERVER_ONLY_REDACTED');
  await coachPage.getByTestId('monitor-perspective-select').selectOption('OBSERVER');

  // 3. Complete Map 1 -> Review.
  await coachPage.locator('.checkpoint-buttons button').last().click();
  const confirmReviewBtn = coachPage.getByRole('button', { name: 'Confirm result & review' });
  await confirmReviewBtn.waitFor({ state: 'visible', timeout: 10000 });
  await coachPage.getByRole('button', { name: 'Follow replay (20:01)' }).click();
  await coachPage.getByText(/Observation cutoff 20:00.*Disclosure clock 20:01/).waitFor({ state: 'visible', timeout: 10000 });
  assert.equal(await coachPage.getByTestId('plan-monitor-panel').getByRole('alert').count(), 0);
  await confirmReviewBtn.click();
  await coachPage.getByTestId('review-adaptation-section').waitFor({ state: 'visible', timeout: 15000 });

  const handoff = coachPage.getByTestId('next-map-brief');
  assert.match(await handoff.innerText(), /No change submitted/);
  assert.equal(await coachPage.locator('.kr-confirmed-rail').count(), 2);
  for (const rail of await coachPage.locator('.kr-confirmed-rail').all()) {
    assert.equal(await rail.locator('.champ-slot').count(), 5);
  }
  const jump = handoff.getByRole('link', { name: 'Inspect episode marks' });
  await jump.focus();
  await coachPage.keyboard.press('Enter');
  assert.equal(await coachPage.evaluate(() => document.activeElement.id), 'review-adjustments');

  // 4. Analyst A opens shared workspace on Review, proposes adaptation, and sees Coach-only activation gate.
  await signIn(analystPage, baseUrl, tokens.analystA, workspaceId);
  await analystPage.getByTestId('review-adaptation-section').waitFor({ state: 'visible', timeout: 15000 });
  await analystPage.getByTestId('adapt-note-input').fill('Shift Map 2 river prep 20 s earlier.');
  await analystPage.getByTestId('propose-adaptation-btn').click();
  await analystPage.getByTestId('review-plan-diff').waitFor({ state: 'visible', timeout: 15000 });

  assert.match(await analystPage.getByTestId('next-map-brief').innerText(), /Proposed only/);
  assert.match(await analystPage.getByTestId('next-map-brief').innerText(), /Coach required/);
  const analystActivateBtn = analystPage.getByTestId('activate-adapted-revision');
  await analystActivateBtn.waitFor({ state: 'visible', timeout: 10000 });
  assert.equal(await analystActivateBtn.isDisabled(), true, 'Analyst must NOT be able to activate adapted revision');
  const authorityHint = await analystPage.getByTestId('activate-authority-hint').innerText();
  assert.ok(authorityHint.includes('Coach authority required'), 'Missing Coach authority required hint for Analyst');

  const reviewMetrics = await checkOverflowAndThemes(
    analystPage,
    'review-adaptation-diff',
    'stage05-review-adapt',
  );

  // 5. Coach A sees Analyst A's proposed diff (via refresh/sync) and explicitly activates it.
  await coachPage.getByRole('button', { name: 'Refresh workspace' }).click();
  const coachActivateBtn = coachPage.getByTestId('activate-adapted-revision');
  await coachActivateBtn.waitFor({ state: 'visible', timeout: 15000 });
  assert.equal(await coachActivateBtn.isDisabled(), false, 'Coach must be able to activate adapted revision');
  const next = coachPage.getByRole('button', { name: 'Prepare map 2', exact: true });
  assert.match(await handoff.innerText(), /Proposed only/);
  assert.equal(await next.isDisabled(), true);
  const skip = coachPage.getByRole('checkbox', { name: 'Keep the last approved intent without this proposal' });
  await skip.check();
  assert.equal(await next.isEnabled(), true);
  await skip.uncheck();
  assert.equal(await next.isDisabled(), true);
  await coachActivateBtn.click();

  await coachPage.waitForFunction(
    () => document.querySelector('[data-testid="review-adaptation-status"]')?.textContent?.includes('Activated by coach-a-1'),
    { timeout: 15000 },
  );

  // 6. PA38 shared-staff propagation: Analyst A automatically sees the activated revision without manual reload.
  await analystPage.waitForFunction(
    () => document.querySelector('[data-testid="review-adaptation-status"]')?.textContent?.includes('Activated by coach-a-1'),
    { timeout: 12000 },
  );

  assert.match(await handoff.innerText(), /Approved for draft/);
  assert.equal(await skip.count(), 0);
  assert.equal(await next.isEnabled(), true);
  await handoff.screenshot({ path: path.join(artifacts, 'stage05-approved-brief.png') });

  // 7. Coach A clicks Prepare map 2 -> Map 2 Draft displays CarriedAdaptationBanner; Analyst A sees it too.
  await coachPage.getByRole('button', { name: 'Prepare map 2' }).click();
  await coachPage.getByTestId('carried-adaptation-banner').waitFor({ state: 'visible', timeout: 15000 });
  const bannerText = await coachPage.getByTestId('carried-adaptation-banner').innerText();
  assert.ok(bannerText.includes('CARRIED FROM MAP 1 REVIEW'), 'Expected Map 1 review carryover banner');
  assert.ok(bannerText.includes('Coach activated'), 'Expected Coach activated pill on Map 2 banner');

  await analystPage.getByRole('button', { name: '1. Draft', exact: true }).click();
  await analystPage.getByTestId('carried-adaptation-banner').waitFor({ state: 'visible', timeout: 15000 });

  // A carried objective without adequate telemetry remains manually verified.
  await coachPage.getByRole('button', { name: 'Fill legal fixture draft' }).click();
  await lockBtn.click();
  await confirmActivateBtn.waitFor({ state: 'visible', timeout: 15000 });
  await confirmActivateBtn.click();
  await coachPage.getByRole('button', { name: 'Seek to 09:00' }).click();
  const manual = coachPage.getByTestId('manual-verification');
  await manual.waitFor({ state: 'visible', timeout: 10000 });
  assert.match(await manual.innerText(), /no automatic window/);
  assert.equal(await coachPage.locator('.pm-clock-grid').count(), 0);
  assert.equal(await coachPage.getByTestId('replay-deadline').count(), 0);
  assert.equal(await coachPage.getByRole('button', { name: 'Accept option' }).count(), 0);
  assert.equal(pageErrors.length, 0, `Uncaught page errors: ${pageErrors.join('; ')}`);
  assert.equal(consoleErrors.length, 0, `Console errors: ${consoleErrors.join('; ')}`);

  await writeFile(
    reportPath,
    JSON.stringify(
      {
        status: 'PASS',
        workspace_id: workspaceId,
        replay_metrics: replayMetrics,
        review_metrics: reviewMetrics,
        page_errors: pageErrors,
        console_errors: consoleErrors,
      },
      null,
      2,
    ),
    'utf8',
  );
  console.log('Stage 5 Plan Monitor & PA38 Review-to-Next-Draft UI check PASSED.');
} catch (err) {
  console.error('Stage 5 UI check FAILED:', err);
  console.error('Server logs:\n', serverLogs);
  process.exitCode = 1;
} finally {
  if (browser) await browser.close();
  server.kill('SIGTERM');
  await new Promise((r) => setTimeout(r, 300));
  if (!server.killed) server.kill('SIGKILL');
  await rm(tempRoot, { recursive: true, force: true });
}
