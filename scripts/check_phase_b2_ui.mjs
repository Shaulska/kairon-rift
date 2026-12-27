/** PA42. Synthetic local store and PostgreSQL. No external browser requests. */
import { setTheme } from './browser_theme.mjs';
import assert from 'node:assert/strict';
import { minimumTextContrast } from './browser_text_contrast.mjs';
import { randomBytes } from 'node:crypto';
import { execFileSync, spawn } from 'node:child_process';
import { once } from 'node:events';
import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { createServer } from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { setTimeout as wait } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const { chromium, expect } = createRequire(new URL('../frontend/package.json', import.meta.url))('@playwright/test');
const artifacts = path.join(root, '.test-artifacts', 'phase-b2');
await mkdir(artifacts, { recursive: true });
const probe = createServer().listen(0, '127.0.0.1');
await once(probe, 'listening');
const { port } = probe.address();
await new Promise(resolve => probe.close(resolve));
const base = 'http://127.0.0.1:' + port;
const directory = await mkdtemp(path.join(os.tmpdir(), 'phase-b2-'));
const env = { ...process.env };
for (const key of Object.keys(env)) if (key.startsWith('RIFT_')) delete env[key];
const python = process.env.RIFT_PYTHON ?? path.join(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
const token = randomBytes(24).toString('hex');
env.RIFT_SHARED_AUTH_JSON = JSON.stringify({
  session_secret: randomBytes(32).toString('hex'),
  accounts: [{ actor_id: 'test-coach', display_name: 'Synthetic coach', team_id: 'team-aurora', role: 'COACH', token }],
});
env.RIFT_OPS_STATE_DIR = path.join(directory, 'ops');
env.RIFT_KB_DB_PATH = path.join(directory, "test #1?.sqlite");
execFileSync(python, ['-c', `
import os
from pathlib import Path
from tests.backend.test_phase_b2_kb_serving import fixture
assert fixture(Path(os.environ["RIFT_KB_DB_PATH"]).parent) == Path(os.environ["RIFT_KB_DB_PATH"])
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

function contrast(color, background) {
  function luminance(value) {
    const [r, g, b] = value.match(/\d+/g).map(Number).map(n => n / 255)
      .map(v => v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  }
  const fg = luminance(color);
  const bg = luminance(background);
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
  const navTarget = {
    'Meta & patches': ['Meta & Intel', 'Meta & patches'],
    'Draft workspace': ['Match Series', '1. Draft'],
  };
  async function navigate(name) {
    const [contourName, tabName] = navTarget[name] ?? [null, name];
    if (contourName) {
      if (await button('Workspace').isVisible()) await button('Workspace').click();
      await button(contourName).click();
    }
    const target = button(tabName);
    await target.focus();
    await page.keyboard.press('Tab');
    await page.keyboard.press('Shift+Tab');
    await expect(target).toBeFocused();
    assert.ok(await target.evaluate(el => el.matches(':focus-visible') && getComputedStyle(el).outlineStyle !== 'none'));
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
  await page.emulateMedia({ reducedMotion: 'reduce' });
  const kb = page.getByRole('region', { name: 'Tier-1 Pro Knowledge Base' });
  const cohort = kb.getByLabel('League cohort');
  const from = kb.getByLabel('From patch');
  const role = kb.getByRole('combobox', { name: 'Role', exact: true });
  const results = '**/v1/kb/champions?*';
  await page.route('**/v1/kb/status', route => route.fulfill({ json: { configured: false } }), { times: 1 });
  await navigate('Meta & patches');
  await expect(kb).toContainText('Local Tier-1 Knowledge Base not configured');
  await navigate('Draft workspace');
  await page.route(results, route => route.fulfill({ status: 503, json: {} }), { times: 1 });
  await navigate('Meta & patches');
  await kb.getByRole('button', { name: 'Retry' }).click();
  await expect(kb).toContainText('NEW_REGIME_INSUFFICIENT_PRO_SAMPLE');
  await expect(kb).toContainText('TIER1_MAJOR_ONLY');
  await expect(kb).toContainText('Synthetic fixture');
  await expect(kb).toContainText('NON_TIER1_AND_ACADEMY_EXCLUDED');
  await expect(kb).toContainText('Store quarantine · 5 records');
  const history = page.getByRole('region', { name: 'Patch regimes' }).locator('summary');
  await page.evaluate(() => document.fonts.ready);
  await history.scrollIntoViewIfNeeded();
  const anchor = await history.boundingBox();
  await history.click();
  await expect(page.getByRole('region', { name: 'Registered patches' })).toBeVisible();
  assert.deepEqual(await history.boundingBox(), anchor, 'Patch history toggle moved on expand');
  await history.press('Enter');
  await kb.locator('summary').press('Enter');
  await expect(kb.getByText('ACADEMY_OR_TIER2_EXCLUDED · 4')).toBeVisible();
  await kb.locator('summary').press('Enter');
  await cohort.focus();
  await page.keyboard.press('Tab');
  await expect(from).toBeFocused();
  assert.ok(await from.evaluate(e => e.matches(':focus-visible') && getComputedStyle(e).outlineStyle !== 'none'));
  await from.selectOption('26.09');
  await expect(kb).toContainText('5 stage matches');
  await expect(kb).toContainText('NON_COMMERCIAL_RESEARCH_ONLY');
  const search = kb.getByLabel('Find champion');
  await search.fill('C1');
  await cohort.selectOption('LCK');
  await expect(search).toHaveValue('C1');
  await expect(kb).toContainText('1 stage match');
  await role.selectOption('TOP');
  await expect(search).toHaveValue('C1');
  await expect(kb.locator('article')).toHaveCount(1);
  await search.clear();
  await expect(kb.locator('article')).toHaveCount(2);
  // Hold one relation read and verify that collapsing the preview cancels its fetch.
  await page.evaluate(() => {
    const fetch = window.fetch;
    window.fetch = (url, options) => {
      if (String(url).includes('/C1/relations?')) {
        window.pendingSignal = options.signal;
        window.fetch = fetch;
      }
      return fetch(url, options);
    };
  });
  const held = Promise.withResolvers();
  const pairUrl = '**/C1/relations?*';
  await page.route(pairUrl, async route => {
    await held.promise;
    await route.abort();
  }, { times: 1 });
  try {
    const started = page.waitForRequest(pairUrl);
    await button('Show pairs · C1').press('Enter');
    await started;
    await button('Hide pairs · C1').press('Enter');
    await expect.poll(() => page.evaluate(() => window.pendingSignal?.aborted)).toBe(true);
  } finally {
    held.resolve();
  }
  const metrics = [];
  async function capture(state, width, theme) {
    await page.evaluate(() => document.fonts.ready);
    const overflow = await kb.evaluate(el => Math.max(
      document.documentElement.scrollWidth - innerWidth, el.scrollWidth - el.clientWidth,
      ...Array.from(el.querySelectorAll('select, button, article, .kb-line, .kb-pairs, .kb-warning'),
        node => node.scrollWidth - node.clientWidth)));
    assert.equal(overflow, 0, state + ' ' + width + ' overflow');
    const measured = await kb.locator('h2,h3,p:visible,summary,select,label,button,span:visible,b,strong').evaluateAll(
      nodes => nodes.filter(el => el.innerText.trim()).length);
    const sample = await page.evaluate(minimumTextContrast, 'section[aria-label="Tier-1 Pro Knowledge Base"] *');
    const minimum = sample[0];
    assert.ok(minimum >= 4.5, 'contrast ' + JSON.stringify(sample));
    const filename = state + '-' + width + '-' + theme + '.png';
    await page.evaluate(() => window.scrollTo(0, 0));
    const clip = await kb.boundingBox();
    await page.screenshot({ fullPage: true, clip, path: path.join(artifacts, filename) });
    metrics.push({ filename, overflow, measured, minimum });
    console.log('PASS', filename, overflow, 'px overflow, minimum contrast', minimum.toFixed(2));
  }
  for (const width of [1440, 1280, 1024, 768, 720, 360]) {
    await page.setViewportSize({ width, height: width === 360 ? 844 : 900 });
    for (const theme of ['light', 'dark']) {
      await setTheme(page, theme);
      await from.selectOption('');
      await expect(kb).toContainText('No stage games match these filters since the reset.');
      await expect(kb).toContainText('Data Dragon 27.1.1');
      await expect(kb.locator('.kb-record .matchups-rate')).toHaveCount(0);
      await search.fill('C2');
      await expect(kb.locator('article')).toHaveCount(2);
      await capture('day1', width, theme);
      await from.selectOption('26.09');
      await expect(kb).toContainText('CROSSES_REGIME_RESET_BOUNDARY');
      await expect(kb).toContainText('1 pre-reset · 0 active-era');
      await expect(search).toHaveValue('C2');
      await search.clear();
      await expect(kb).toContainText('Low sample');
      const mainRate = kb.locator('.kb-record .matchups-rate').first();
      await expect(mainRate).toHaveText('54.5%');
      await expect(mainRate).toHaveAttribute('data-band', 'above');
      await expect(kb.locator('.kb-record').first()).toContainText('across 1 game');
      await expect(kb).not.toContainText(/\b[mn]\s*=/);
      await button('Show pairs · C1').press('Enter');
      await expect(kb).toContainText('Synergies · C1');
      await expect(kb).toContainText('Matchups · C1');
      await expect(kb).toContainText('95% range');
      const pair = kb.locator('.kb-pair').first();
      await expect(pair.getByRole('img')).toHaveAccessibleName(/C[0-9]+/);
      await expect(pair.locator('.kr-role-mark')).toBeVisible();
      await expect(pair.locator('.kb-pair-interval')).toContainText('95% range');
      await expect(pair.locator('.kb-pair-summary')).toContainText('Smoothed');
      for (const column of await kb.locator('.kb-pair-column').all()) {
        const rate = column.locator('.kb-pair-summary .matchups-rate').first();
        await expect(rate).toHaveText('54.5%');
        await expect(rate).toHaveAttribute('data-band', 'above');
        await expect(rate).toHaveCSS('color', await mainRate.evaluate(el => getComputedStyle(el).color));
        assert.ok(await rate.evaluate(el => getComputedStyle(el).color !== getComputedStyle(el.parentElement).color));
        await expect(column.locator('.kb-pair-interval .matchups-rate')).toHaveCount(0);
      }
      const columns = await kb.locator('.kb-pair-column').evaluateAll(nodes =>
        nodes.map(node => node.getBoundingClientRect().x));
      assert.equal(columns.length, 2);
      if (width === 360) assert.equal(columns[0], columns[1]);
      if (width === 1440) assert.ok(columns[0] < columns[1]);
      await capture('pairs', width, theme);
    }
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.evaluate(() => { document.documentElement.style.zoom = '200%'; });
  await setTheme(page, 'dark');
  await capture('zoom200', 1440, 'dark');
  await page.evaluate(() => { document.documentElement.style.zoom = ''; });
  await page.route(results, async route => {
    const response = await route.fetch({ headers: { cookie: '' } });
    assert.equal(response.status(), 401);
    await route.fulfill({ response });
  }, { times: 1 });
  await cohort.selectOption('ALL_TIER1');
  await expect(signIn).toBeVisible();
  assert.deepEqual(errors, []);
  await writeFile(path.join(artifacts, 'visual.json'), JSON.stringify({
    status: 'PASS', fixture: 'SYNTHETIC', chromium: browser.version(), metrics, errors,
  }, null, 2) + '\n');
  console.log('PASS unconfigured, retry, keyboard, PA42, quarantine, reset, pairs, abort, 200% CSS zoom, 401, zero page errors');
} finally {
  await browser?.close();
  server.kill('SIGINT');
  await stopped;
  await rm(directory, { recursive: true, force: true });
}
