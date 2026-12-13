/** WF-102 · synthetic PostgreSQL workspace, local browser only. Run after the frontend build. */
import assert from 'node:assert/strict';
import { randomBytes } from 'node:crypto';
import { execFileSync, spawn } from 'node:child_process';
import { once } from 'node:events';
import { mkdir, mkdtemp, rm } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { createServer } from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { setTimeout as wait } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const { chromium, expect } = createRequire(new URL('../frontend/package.json', import.meta.url))('@playwright/test');
const artifacts = path.join(root, '.test-artifacts', 'phase-a2');
await mkdir(artifacts, { recursive: true });
const probe = createServer().listen(0, '127.0.0.1');
await once(probe, 'listening');
const { port } = probe.address();
await new Promise(resolve => probe.close(resolve));
const base = 'http://127.0.0.1:' + port;
const directory = await mkdtemp(path.join(os.tmpdir(), 'phase-a2-'));
const env = { ...process.env };
for (const key of Object.keys(env)) if (key.startsWith('RIFT_')) delete env[key];
const python = process.env.RIFT_PYTHON ?? path.join(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
const token = randomBytes(24).toString('hex');
env.RIFT_SHARED_AUTH_JSON = JSON.stringify({
  session_secret: randomBytes(32).toString('hex'),
  accounts: [{ actor_id: 'test-coach', display_name: 'Synthetic coach', team_id: 'team-aurora', role: 'COACH', token }],
});
env.RIFT_OPS_STATE_DIR = path.join(directory, 'ops');
execFileSync(python, ['-c', `
import os
from rift_oracle.ops_runner import OpsRunner
analyzer = OpsRunner(os.environ["RIFT_OPS_STATE_DIR"]).patch_analyzer
analyzer.register_snapshot(build="27.01.1", observed_at_utc="2027-01-07T00:00:00Z", champions={})
`], { cwd: root, env });
const server = spawn(python, ['scripts/dev.py', '--port', String(port), '--data-dir', path.join(directory, 'pg')],
  { cwd: root, env, stdio: ['ignore', 'ignore', 'pipe'] });
const stopped = once(server, 'close');
let log = '';
server.stderr.on('data', data => { log = (log + data).slice(-4096); });
let browser;

function contrast(element) {
  function luminance(value) {
    const [r, g, b] = value.match(/\d+/g).map(Number).map(n => n / 255)
      .map(v => v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  }
  let parent = element;
  while (getComputedStyle(parent).backgroundColor === 'rgba(0, 0, 0, 0)') parent = parent.parentElement;
  const fg = luminance(getComputedStyle(element).color);
  const bg = luminance(getComputedStyle(parent).backgroundColor);
  return (Math.max(fg, bg) + 0.05) / (Math.min(fg, bg) + 0.05);
}

try {
  for (let i = 0; i < 200 && !log.includes('Uvicorn running on ' + base); i++) {
    if (server.exitCode !== null) break;
    await wait(100);
  }
  assert.ok(log.includes('Uvicorn running on ' + base), log);
  browser = await chromium.launch({ headless: true, executablePath: process.env.RIFT_BROWSER_EXECUTABLE });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const errors = [];
  page.setDefaultTimeout(6500);
  page.on('pageerror', error => errors.push(error.message));
  await page.route('**/*', route => new URL(route.request().url()).origin === base ? route.continue() : route.abort());
  const button = name => page.getByRole('button', { name, exact: true });
  async function navigate(name) {
    if (await button('Workspace').isVisible()) await button('Workspace').click();
    await button(name).focus();
    await page.keyboard.press('Tab');
    await page.keyboard.press('Shift+Tab');
    await expect(button(name)).toBeFocused();
    assert.ok(await button(name).evaluate(el => el.matches(':focus-visible') && getComputedStyle(el).outlineStyle !== 'none'));
    await page.keyboard.press('Enter');
    await expect(page.getByRole('heading', { name, exact: true })).toBeVisible();
  }
  const signIn = page.getByRole('heading', { name: 'Sign in to Kairon Rift' });
  async function login() {
    await expect(signIn).toBeVisible();
    await page.getByLabel('Staff access token').fill(token);
    await button('Sign in').click();
    await page.getByTestId('staff-identity').waitFor();
  }
  await page.goto(base);
  await login();
  await button('Create synthetic series').click();
  await expect(button('Fill legal fixture draft')).toBeVisible();
  await expect(page.getByTestId('draft-range-panel')).toContainText('MODEL_NOT_ADMITTED_NEW_REGIME');
  const meta = page.getByRole('region', { name: 'Patch regimes' });
  const horizon = page.getByLabel('From patch', { exact: true });
  const warning = page.locator('.regime-warning');
  await page.route('**/v1/patch-regimes', r => r.fulfill({ status: 503, json: {} }), { times: 1 });
  await navigate('Meta & patches');
  await meta.getByRole('button', { name: 'Retry' }).click();
  await expect(meta).toContainText('2027-S1');
  await page.emulateMedia({ reducedMotion: 'reduce' });
  for (const width of [1440, 720, 360]) {
    await page.setViewportSize({ width, height: width === 360 ? 844 : 900 });
    for (const theme of ['light', 'dark']) {
      if (await page.locator('html').getAttribute('data-theme') !== theme) await button('Dark theme').click();
      const ratios = [];
      async function capture(name, panel, target) {
        await page.evaluate(() => document.fonts.ready);
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), name + ' page overflow');
        assert.ok(await panel.evaluate(el => el.scrollWidth <= el.clientWidth), name + ' panel overflow');
        const ratio = await target.evaluate(contrast);
        assert.ok(ratio >= 4.5, name + ' contrast ' + ratio);
        ratios.push(ratio.toFixed(2));
        await page.evaluate(() => window.scrollTo(0, 0));
        await page.screenshot({ fullPage: true, path: path.join(artifacts, name + '-' + width + '-' + theme + '.png') });
      }
      await navigate('Meta & patches');
      await expect(meta).toContainText('Active era 2027-S1 · From patch 27.01');
      await expect(meta).toContainText('MODEL_NOT_ADMITTED_NEW_REGIME');
      await meta.locator('summary').press('Enter');
      await expect(meta.getByText(/MAJOR_REGIME_RESET/)).toBeVisible();
      await capture('meta', meta, meta.locator('h2'));
      await navigate('Opponent scouting');
      await page.getByLabel('Opponent', { exact: true }).selectOption('team-ember');
      await expect(horizon).toHaveValue('');
      await expect(warning).toContainText('6 archival maps excluded');
      await expect(warning).toContainText('PRE_RESET_ARCHIVAL');
      await capture('floor', page.locator('.scouting-panel').first(), horizon);
      await horizon.focus();
      await expect(horizon).toBeFocused();
      const query = page.waitForResponse(r => r.url().includes('/v1/scouting/profile?') &&
        new URL(r.url()).searchParams.get('from_patch') === '26.22');
      await horizon.selectOption('26.22');
      assert.equal((await query).status(), 200);
      await expect(warning).toContainText('CROSSES_REGIME_RESET_BOUNDARY');
      await expect(warning).toContainText('6 archival maps included');
      await capture('scouting', page.locator('.scouting-panel').first(), warning);
      await horizon.selectOption('');
      await expect(warning).toContainText('6 archival maps excluded');
      console.log('PASS', width, theme, 'zero overflow, meta/control/warning contrast', ratios.join('/'));
    }
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.evaluate(() => { document.documentElement.style.zoom = '200%'; });
  await expect(horizon).toBeVisible();
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  await page.evaluate(() => { document.documentElement.style.zoom = ''; });
  // Expire only the tested request. Polling retains its cookie and cannot cause a false pass.
  async function expire(pattern) {
    await page.route(pattern, async route => {
      const response = await route.fetch({ headers: { cookie: '' } });
      assert.equal(response.status(), 401);
      await route.fulfill({ response });
    }, { times: 1 });
  }
  await expire('**/v1/workspaces/*/export');
  await button('Export brief').click();
  await button('Preview brief').click();
  await login();
  await expire('**/v1/research/runs');
  if (await button('Workspace').isVisible()) await button('Workspace').click();
  await button('Research lab').click();
  await expect(signIn).toBeVisible();
  assert.deepEqual(errors, []);
  console.log('PASS keyboard, retry, 200% CSS zoom, export and research 401 sign-in');
} finally {
  await browser?.close();
  server.kill('SIGINT');
  await stopped;
  await rm(directory, { recursive: true, force: true });
}
