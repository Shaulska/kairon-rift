/** Stage 6 Grounded Strategic Agent Q&A E2E & Visual QA check (Light/Dark, 1440/720/360px). */
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises';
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
const reportPath = path.join(artifacts, 'stage06-agent-ui.json');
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
      const resp = await fetch(`${baseUrl}/health`);
      if (resp.ok) {
        const body = await resp.json();
        if (body.database === 'postgresql') return;
      }
    } catch {
      // Server still booting.
    }
    await new Promise((r) => setTimeout(r, 150));
  }
  throw new Error(`Server at ${baseUrl} did not become ready in ${timeoutMs}ms.`);
}

async function checkOverflowAndThemes(page, label, screenshotPrefix) {
  const results = {};
  for (const theme of ['light', 'dark']) {
    await page.evaluate((t) => {
      document.documentElement.dataset.theme = t;
    }, theme);
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.waitForTimeout(150);
    if (screenshotPrefix) {
      const panel = page.locator('[data-testid="strategic-agent-panel"]');
      const box = await panel.boundingBox();
      const shotHeight = Math.min(2600, Math.max(900, Math.ceil((box?.height ?? 900) + 220)));
      await page.setViewportSize({ width: 1440, height: shotHeight });
      await panel.scrollIntoViewIfNeeded();
      await page.waitForTimeout(120);
      await panel.screenshot({
        path: path.join(artifacts, `${screenshotPrefix}-${theme}.png`),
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

const tempRoot = await mkdtemp(path.join(os.tmpdir(), 'kairon-stage06-ui-'));
const pgDir = path.join(tempRoot, 'pg');
const port = await selectPort();
const baseUrl = `http://127.0.0.1:${port}`;
const serverEnv = { ...process.env, RIFT_DATABASE_URL: '' };
delete serverEnv.RIFT_GRID_OPEN_ACCESS_KEY;

const server = spawn(
  python,
  [path.join(root, 'scripts/dev.py'), '--port', String(port), '--data-dir', pgDir],
  { cwd: root, stdio: ['ignore', 'pipe', 'pipe'], env: serverEnv },
);

let serverLogs = '';
server.stdout.on('data', (chunk) => {
  serverLogs += chunk.toString();
});
server.stderr.on('data', (chunk) => {
  serverLogs += chunk.toString();
});

const consoleErrors = [];
const pageErrors = [];
const checks = [];
let browser;

try {
  await waitReady(baseUrl);
  browser = await chromium.launch({
    headless: true,
    ...(process.env.RIFT_BROWSER_EXECUTABLE ? { executablePath: process.env.RIFT_BROWSER_EXECUTABLE } : {}),
  });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  page.on('console', (msg) => {
    if (msg.type() === 'error') consoleErrors.push(msg.text());
  });
  page.on('pageerror', (err) => {
    pageErrors.push(String(err));
  });

  await page.goto(baseUrl, { waitUntil: 'networkidle' });
  await page.getByRole('button', { name: 'Create synthetic series' }).click();
  await page.getByTestId('strategic-agent-panel').waitFor({ state: 'visible', timeout: 15000 });

  // 1. Grounded Draft Branch Q&A
  await page.getByTestId('agent-chip-draft-branch').click();
  await page.getByTestId('agent-answer-card').waitFor({ state: 'visible', timeout: 10000 });
  const draftStatus = await page.getByTestId('agent-status-badge').innerText();
  assert.equal(draftStatus.trim(), 'Grounded answer');
  const draftVerif = await page.getByTestId('agent-verification-badge').innerText();
  assert.equal(draftVerif.trim(), 'Deterministic template');
  const authNotice = await page.getByTestId('agent-authority-notice').innerText();
  assert.match(authNotice, /Read-only guidance — only a Coach can activate plan changes/i);

  // Expand Cited Evidence & Verification Trace
  await page.getByTestId('agent-citations-details').locator('summary').click();
  await page.getByTestId('agent-trace-details').locator('summary').click();
  const draftSummary = await page.getByTestId('agent-answer-summary').innerText();
  assert.doesNotMatch(draftSummary, /-0\.00/);
  const traceText = await page.getByTestId('agent-trace-details').innerText();
  assert.match(traceText, /PATCH_POOL_MINUS_FEARLESS/);
  assert.match(traceText, /DISABLEMENTS_UNVERIFIED/);
  assert.match(traceText, /MODEL_NOT_ADMITTED/);
  checks.push('Draft Branch grounded Q&A verified with citations and trace');

  // Visual QA + overflow check on Draft Q&A (Light & Dark across 1440/720/360)
  const draftLayout = await checkOverflowAndThemes(page, 'Draft Q&A', 'stage06-agent-draft');
  checks.push(`Draft Q&A layout verified across Light/Dark 1440/720/360 (${Object.keys(draftLayout).length} views)`);

  // 2. Stale-context invalidation banner after state mutation (commit 1 draft action)
  const grid = page.getByRole('group', { name: 'Draft champions', exact: true });
  await grid.getByRole('button').first().click();
  await page.getByRole('region', { name: 'Candidate preview' }).getByRole('button', { name: /^Confirm (ban|pick)$/ }).click();
  await page.getByTestId('agent-stale-banner').waitFor({ state: 'visible', timeout: 10000 });
  const staleText = await page.getByTestId('agent-stale-banner').innerText();
  assert.match(staleText, /Context updated — ask again for the current state/i);
  // Re-ask for current state clears stale banner
  await page.getByTestId('agent-reask-current').click();
  await page.getByTestId('agent-stale-banner').waitFor({ state: 'hidden', timeout: 10000 });
  checks.push('Stale-context banner appears on mutation and clears after re-asking');

  // 3. Honest Win-Probability abstention (MODEL_NOT_ADMITTED)
  await page.getByTestId('agent-chip-win-prob').click();
  await page.waitForFunction(
    () => document.querySelector('[data-testid="agent-status-badge"]')?.textContent?.includes('Abstained'),
    { timeout: 10000 },
  );
  const winStatus = await page.getByTestId('agent-status-badge').innerText();
  assert.equal(winStatus.trim(), 'Abstained — unsupported');
  const winSummary = await page.getByTestId('agent-answer-summary').innerText();
  assert.doesNotMatch(winSummary, /\d+%/);
  assert.match(winSummary, /no validated win probability|MODEL_NOT_ADMITTED/i);
  const winTrace = await page.getByTestId('agent-trace-details').textContent();
  assert.match(winTrace ?? '', /MODEL_NOT_ADMITTED/);
  checks.push('Win-probability request honestly abstains with MODEL_NOT_ADMITTED in trace and zero fabricated %');

  // 4. Advance to Replay & test Replay Window Q&A + TEAM perspective redaction
  await page.getByRole('button', { name: 'Fill legal fixture draft' }).click();
  const lockBtn = page.getByRole('button', { name: 'Lock draft' });
  await lockBtn.waitFor({ state: 'visible', timeout: 25000 });
  await lockBtn.click();
  const confirmActivateBtn = page.getByRole('button', { name: 'Confirm & Activate Plan', exact: true });
  await confirmActivateBtn.waitFor({ state: 'visible', timeout: 15000 });
  await confirmActivateBtn.click();
  await page.getByTestId('agent-chip-river-window').waitFor({ state: 'visible', timeout: 15000 });
  // Default perspective is TEAM (PA37 redacted)
  assert.equal(await page.locator('#strategic-agent-perspective').inputValue(), 'TEAM');
  await page.getByTestId('agent-chip-river-window').click();
  await page.waitForFunction(
    () => document.querySelector('[data-testid="agent-answer-summary"]')?.textContent?.includes('OBSERVER_ONLY_REDACTED'),
    { timeout: 10000 },
  );

  // Switch to explicit OBSERVER inspection and verify observer spatial proxy details
  await page.locator('#strategic-agent-perspective').selectOption('OBSERVER');
  await page.getByTestId('agent-chip-river-window').click();
  await page.waitForFunction(
    () => document.querySelector('[data-testid="agent-answer-summary"]')?.textContent?.includes('09:50'),
    { timeout: 10000 },
  );
  const replaySummary = await page.getByTestId('agent-answer-summary').innerText();
  assert.match(replaySummary, /River proximity \(SATISFIED\)/);
  assert.match(replaySummary, /Control Ward purchases \(SATISFIED\)/);
  assert.match(replaySummary, /OBSERVER_SPATIAL_PROXY/);
  assert.match(replaySummary, /TEAM_VISION_UNKNOWN/);
  assert.match(replaySummary, /09:50/);

  // Switch back to TEAM perspective and verify OBSERVER_ONLY_REDACTED
  await page.locator('#strategic-agent-perspective').selectOption('TEAM');
  await page.getByTestId('agent-chip-river-window').click();
  await page.waitForFunction(
    () => document.querySelector('[data-testid="agent-answer-summary"]')?.textContent?.includes('OBSERVER_ONLY_REDACTED'),
    { timeout: 10000 },
  );
  checks.push('Replay Window Q&A verified in OBSERVER and TEAM (PA37 redacted) perspectives');

  const replayLayout = await checkOverflowAndThemes(page, 'Replay Q&A', 'stage06-agent-replay');
  checks.push(`Replay Q&A layout verified across Light/Dark 1440/720/360 (${Object.keys(replayLayout).length} views)`);

  assert.equal(pageErrors.length, 0, `Page errors: ${pageErrors.join('; ')}`);
  assert.equal(consoleErrors.length, 0, `Console errors: ${consoleErrors.join('; ')}`);

  await writeFile(
    reportPath,
    JSON.stringify({ status: 'PASS', checks, pageErrors, consoleErrors }, null, 2) + '\n',
    'utf8',
  );
  console.log(`PASS: ${checks.length} Stage 6 UI checks passed with 0 page/console errors.`);
} catch (err) {
  await writeFile(
    reportPath,
    JSON.stringify({ status: 'FAIL', error: String(err), checks, pageErrors, consoleErrors, serverLogs }, null, 2) + '\n',
    'utf8',
  );
  console.error('Stage 6 UI check failed:', err);
  process.exitCode = 1;
} finally {
  if (browser) await browser.close();
  server.kill('SIGINT');
  await new Promise((resolve) => {
    const t = setTimeout(() => {
      server.kill('SIGKILL');
      resolve();
    }, 8000);
    server.once('close', () => {
      clearTimeout(t);
      resolve();
    });
  });
  await rm(tempRoot, { recursive: true, force: true });
}
