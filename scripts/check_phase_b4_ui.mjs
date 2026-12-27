/** PA43. Synthetic local store and PostgreSQL. No external browser requests. */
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
const artifacts = path.join(root, '.test-artifacts', 'phase-b4');
await mkdir(artifacts, { recursive: true });
const probe = createServer().listen(0, '127.0.0.1');
await once(probe, 'listening');
const { port } = probe.address();
await new Promise(resolve => probe.close(resolve));
const base = 'http://127.0.0.1:' + port;
const directory = await mkdtemp(path.join(os.tmpdir(), 'phase-b4-'));
const env = { ...process.env };
for (const key of Object.keys(env)) if (key.startsWith('RIFT_')) delete env[key];
const python = process.env.RIFT_PYTHON ?? path.join(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
const password = randomBytes(24).toString("hex");
env.RIFT_ACCOUNTS_AUTH_JSON = JSON.stringify({
  bootstrap_users: [{ user_id: "coach", email: "coach@example.org", password }],
  bootstrap_memberships: [
    { user_id: "coach", role: "COACH", team_id: "alpha" },
    { user_id: "coach", role: "VIEWER", team_id: "beta" },
  ],
});
env.RIFT_OPS_STATE_DIR = path.join(directory, 'ops');
env.RIFT_KB_DB_PATH = path.join(directory, "practice.sqlite");
execFileSync(python, ['-c', `
import os
from pathlib import Path
from tests.backend.test_phase_b4_soloq_and_scrims import practice_fixture
assert practice_fixture(Path(os.environ["RIFT_KB_DB_PATH"]).parent) == Path(os.environ["RIFT_KB_DB_PATH"])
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
    'Pro SoloQ & Scrims': ['Meta & Intel', 'Pro SoloQ & Scrims'],
    'Draft Forge': ['Draft & Playbooks', 'Draft Forge'],
  };
  async function navigate(name) {
    const [contourName, tabName] = navTarget[name] ?? [null, name];
    if (contourName) {
      if (await button('Workspace').isVisible()) await button('Workspace').click();
      await button(contourName).click();
    }
    const target = button(tabName);
    await target.focus();
    // Signals is the final tab. The panel after it mounts new controls while
    // loading. Check the keyboard round-trip via its stable navigation neighbor.
    const backFirst = name === 'Pro SoloQ & Scrims';
    await page.keyboard.press(backFirst ? 'Shift+Tab' : 'Tab');
    await page.keyboard.press(backFirst ? 'Tab' : 'Shift+Tab');
    await expect(target).toBeFocused();
    assert.ok(await target.evaluate(el => el.matches(':focus-visible') && getComputedStyle(el).outlineStyle !== 'none'));
    await page.keyboard.press('Enter');
    await expect(page.getByRole('heading', { name, exact: true })).toBeVisible();
  }
  const signIn = page.getByRole('heading', { name: 'Sign in to Kairon Rift' });
  const metrics = [];
  const panel = page.locator('.signals');
  const label = name => page.getByLabel(name, { exact: true });
  async function screens(state, root = panel) {
    for (const [width, zoom] of [[1440,100],[720,100],[360,100],[1440,200]]) {
      await page.setViewportSize({ width, height: 900 });
      await page.evaluate(z => { document.documentElement.style.zoom = z + '%'; }, zoom);
      for (const theme of ['light','dark']) {
        if (await page.locator('html').getAttribute('data-theme') !== theme) await button('Dark theme').click();
        await page.evaluate(() => document.fonts.ready);
        await page.evaluate(() => window.scrollTo(0, 0));
        const { overflow, measured } = await root.evaluate(el => {
          const nodes = [el, ...el.querySelectorAll('*')].filter(n => n.getClientRects().length && n.clientWidth);
          const overflow = Math.max(document.documentElement.scrollWidth-innerWidth,
            ...nodes.map(n => n.scrollWidth-n.clientWidth));
          const measured = nodes.filter(n => n.matches('input,button,textarea,select') ||
            [...n.childNodes].some(c => c.nodeType === Node.TEXT_NODE && c.textContent.trim())).length;
          return { overflow, measured };
        });
        const selector = root === panel ? '.signals, .signals *' : '.forge, .forge *';
        const sample = await page.evaluate(minimumTextContrast, selector);
        const minimum = sample[0];
        const filename = [state,width,theme,zoom].join('-') + '.png';
        await page.screenshot({ fullPage: true, path: path.join(artifacts, filename) });
        console.log(filename, 'overflow', overflow, 'contrast', minimum.toFixed(2));
        assert.equal(overflow, 0);
        assert.ok(minimum >= 4.5, JSON.stringify(sample));
        metrics.push({ filename, overflow, measured, minimum, zoom });
      }
    }
    await page.evaluate(() => { document.documentElement.style.zoom = ''; });
    await button('Dark theme').click();
  }
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto(base);
  await label('Email').fill('coach@example.org');
  await label('Password').fill(password);
  await page.keyboard.press('Enter');
  await expect(page.getByTestId('staff-identity')).toContainText('alpha');
  const screen = 'Pro SoloQ & Scrims';
  const signals = '**/v1/soloq/signals*';
  await page.route(signals, route => route.fulfill({ status: 503, json: {} }), { times: 1 });
  await navigate(screen);
  await button('Retry').press('Enter');
  await expect(panel).toContainText('12 SoloQ games');
  await expect(panel).toContainText('North · Aurora');
  await expect(panel).toContainText('VERIFIED_PRO_ACCOUNT');
  await expect(panel).toContainText('Patch 27.01');
  await expect(panel).not.toContainText('Maybe');
  await expect(panel.locator('.signal-rate .matchups-rate').first()).toHaveAttribute('data-band', /^(low|below|even|above|high)$/);
  await expect(panel.locator('.signal-rate').first()).not.toContainText(/\b[mn]\s*=/);
  await screens('practice');
  const alias = label('Include unverified aliases');
  await alias.press('Space');
  await expect(panel).toContainText('UNVERIFIED_ALIAS');
  await expect(panel).toContainText('Maybe');
  await expect(panel).toContainText('24 SoloQ games');
  await alias.uncheck();
  await expect(panel).toContainText('12 SoloQ games');
  await button('Private Club Scrims').click();
  await expect(panel).toContainText('Isolated to alpha');
  await page.getByRole('combobox', {name: 'Source format'}).selectOption('ROFL_HEADER');
  const raw = Buffer.from(JSON.stringify({ gameLength: 1500000, gameVersion: '27.1.123.1', statsJson: JSON.stringify([
    { TEAM: '100', SKIN: 'C1', TEAM_POSITION: 'TOP', WIN: 'Win' },
    { TEAM: '200', SKIN: 'C2', TEAM_POSITION: 'TOP', WIN: 'Fail' },
  ]) }));
  const header = Buffer.alloc(288);
  header.write('RIOT');
  header.writeUInt16LE(288,262);
  header.writeUInt32LE(288,264);
  header.writeUInt32LE(raw.length,268);
  await panel.locator('input[type=file]').setInputFiles({ name: 'synthetic.rofl', mimeType: 'application/octet-stream',
    buffer: Buffer.concat([header, raw, Buffer.alloc(2000000)]) });
  await label('Opponent label').fill('Synthetic Moon');
  const uploaded = page.waitForRequest('**/v1/scrims/import');
  await button('Import metadata').press('Enter');
  assert.equal(Buffer.from((await uploaded).postDataJSON().rofl_header_base64,'base64').length,65536);
  await expect(panel).toContainText('Synthetic Moon · 27.01');
  await page.getByRole('combobox', {name: 'Source format'}).selectOption('GRID_SCRIM');
  await label('Opponent label').fill('Synthetic Sun');
  await label('Metadata JSON').fill(JSON.stringify({ patch_id: '27.01', played_at_utc: '2027-01-17T21:30:00Z',
    ally_picks: ['C1'], enemy_picks: ['C3'], outcome: 'LOSS' }));
  await button('Import metadata').click();
  await expect(panel).toContainText('1 win / 2 games');
  await expect(panel).toContainText('SCRIM_FEED_NOT_PROVISIONED');
  const rate = panel.locator('.signal-rate .matchups-rate').first();
  await expect(rate).toHaveText('50.0%');
  await expect(rate).toHaveAttribute('data-band', 'even');
  await screens('scrims');
  await navigate('Draft Forge');
  const forge = page.locator('.forge');
  await expect(forge).toContainText('0 stage matches');
  await expect(forge).toContainText('Stage matches · 0');
  await expect(forge).toContainText('12 verified games');
  await button('Add to Top · C1').click();
  await expect(forge).toContainText('C1 · 2 ally games');
  await expect(forge).toContainText('TEAM_PRIVATE');
  await expect(forge).toContainText('0 stage matches');
  await button('Add to Jungle · C2').click();
  await expect(forge).toContainText('C2 · 0 games · 0 in 7 days');
  await expect(forge).toContainText('C1 · 12 games · 7 in 7 days');
  await screens('forge',forge);
  await button('New / Switch series').click();
  await button('Create synthetic series').click();
  await expect(page).toHaveURL(/workspace=ws-/);
  await expect(button('Fill legal fixture draft')).toBeVisible();
  await navigate(screen);
  await button('Private Club Scrims').click();
  await expect(panel).toContainText('Synthetic Moon');
  await button('Remove').first().click();
  await expect(panel).toContainText('Scrim history · 1');
  await page.getByTestId('staff-identity').click();
  await label('Active team').selectOption('beta');
  await expect(page.getByTestId('staff-identity')).toContainText('beta');
  await navigate(screen);
  await button('Private Club Scrims').click();
  await expect(panel).toContainText('Isolated to beta');
  await expect(panel).toContainText('Scrim history · 0');
  await expect(panel).not.toContainText('Synthetic Moon');
  await expect(panel).toContainText('Coach/Analyst authority required');
  await expect(button('Import metadata')).toBeDisabled();
  await page.screenshot({ fullPage: true, path: path.join(artifacts, 'viewer.png') });
  await page.route('**/v1/scrims*', async route => {
    const response = await route.fetch({ headers: { cookie: '' } });
    assert.equal(response.status(),401);
    await route.fulfill({response});
  }, {times:1});
  await label('From patch').fill('26.09');
  await expect(signIn).toBeVisible();
  assert.deepEqual(errors, []);
  await writeFile(path.join(artifacts,'visual.json'), JSON.stringify({
    status:'PASS', fixture:'SYNTHETIC', chromium:browser.version(), metrics, errors,
  }, null, 2) + '\n');
  console.log('PASS PA43, retry, aliases, ROFL prefix, GRID, Forge, workspace, removal, viewer, isolation, 401');
} finally {
  await browser?.close();
  server.kill('SIGINT');
  await stopped;
  await rm(directory, { recursive: true, force: true });
}
