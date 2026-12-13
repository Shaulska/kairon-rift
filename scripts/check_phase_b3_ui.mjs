/** PA40 / PA44. Synthetic local store and PostgreSQL. No external browser requests. */
import assert from 'node:assert/strict';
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
const artifacts = path.join(root, '.test-artifacts', 'phase-b3');
await mkdir(artifacts, { recursive: true });
const probe = createServer().listen(0, '127.0.0.1');
await once(probe, 'listening');
const { port } = probe.address();
await new Promise(resolve => probe.close(resolve));
const base = 'http://127.0.0.1:' + port;
const directory = await mkdtemp(path.join(os.tmpdir(), 'phase-b3-'));
const env = { ...process.env };
for (const key of Object.keys(env)) if (key.startsWith('RIFT_')) delete env[key];
const python = process.env.RIFT_PYTHON ?? path.join(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
const token = randomBytes(24).toString('hex');
env.RIFT_SHARED_AUTH_JSON = JSON.stringify({
  session_secret: randomBytes(32).toString('hex'),
  accounts: [{ actor_id: 'test-coach', display_name: 'Synthetic coach', team_id: 'team-aurora', role: 'COACH', token }],
});
env.RIFT_OPS_STATE_DIR = path.join(directory, 'ops');
env.RIFT_KB_DB_PATH = path.join(directory, "forge.sqlite");
execFileSync(python, ['-c', `
import os
from pathlib import Path
from tests.backend.test_phase_b3_draft_forge import forge_fixture
assert forge_fixture(Path(os.environ["RIFT_KB_DB_PATH"]).parent) == Path(os.environ["RIFT_KB_DB_PATH"])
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
  const forge = page.getByRole('region', { name: 'Draft Forge workbench' });
  const selects = ['Opponent', 'League cohort', 'Comfort tier', 'Enemy Top', 'Champion ID', 'Scope', 'Manual ban'];
  function label(name) {
    const role = selects.includes(name) ? 'combobox' : name === 'Weight Δ' ? 'spinbutton'
      : name === 'Find champion' ? 'searchbox' : 'textbox';
    return forge.getByRole(role, { name, exact: true });
  }
  const endpoint = '**/v1/draft-forge/evaluate';
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.route(endpoint, route => route.fulfill({ status: 503, json: {} }), { times: 1 });
  await navigate('Draft Forge');
  await button('Retry').press('Enter');
  await expect(forge).toContainText('NEW_REGIME_INSUFFICIENT_PRO_SAMPLE');
  await expect(forge).toContainText('No measured rate');
  await expect(forge).toContainText('MODEL_NOT_ADMITTED_NEW_REGIME');
  await expect(forge).toContainText('NON_TIER1_AND_ACADEMY_EXCLUDED');
  const roles = ['Top','Jungle','Middle','Bottom','Support'];
  async function fillTree() {
    for (const [index, role] of roles.entries()) {
      const add = button('Add to ' + role + ' · C0' + (index+1));
      await add.focus();
      await page.keyboard.press('Enter');
      await expect(forge).toContainText((index+1) + ' / ' + (index+1) + ' profiles');
    }
  }
  await fillTree();
  await expect(forge).toContainText('LOW_WAVECLEAR_DEFENSE');
  await expect(forge).toContainText('Sole anchor');
  await expect(forge).not.toContainText('Shrunk');
  await button('Branch B').press('Enter');
  await button('Undo last pick').click();
  await button('Add to Support · C08').click();
  await expect(button('Remove C08')).toBeVisible();
  await button('Branch A').click();
  await expect(button('Remove C05')).toBeVisible();
  await expect(forge).toContainText('Compare with Branch B');
  await expect(button('Remove C08')).toHaveCount(0);
  await button('Clear').press('Enter');
  await label('Find champion').fill('C12');
  await expect(forge.locator('.forge-list article')).toHaveCount(1);
  await label('Find champion').fill('');
  await button('Choose rehearsal').click();
  await button('Create synthetic series').click();
  await expect(button('Fill legal fixture draft')).toBeVisible();
  await navigate('Draft Forge');
  const metrics = [];
  async function capture(state, width, theme, zoom = false) {
    await page.evaluate(() => document.fonts.ready);
    await page.evaluate(() => window.scrollTo(0,0));
    const { overflow, colors, columns } = await forge.evaluate(root => {
      const nodes = [...root.querySelectorAll('*')].filter(el => el.getClientRects().length && el.clientWidth);
      const overflow = Math.max(document.documentElement.scrollWidth - innerWidth,
        root.scrollWidth - root.clientWidth, ...nodes.map(el => el.scrollWidth - el.clientWidth));
      const colors = nodes.filter(el => el.matches('input,button,textarea,select') ||
        [...el.childNodes].some(c => c.nodeType === Node.TEXT_NODE && c.textContent.trim())).map(el => {
        let parent = el;
        while (getComputedStyle(parent).backgroundColor === 'rgba(0, 0, 0, 0)') parent = parent.parentElement;
        return [getComputedStyle(el).color, getComputedStyle(parent).backgroundColor];
      });
      const columns = new Set([...root.querySelector('.forge-grid').children].map(child => child.getBoundingClientRect().left)).size;
      return { overflow, colors, columns };
    });
    const filename = state + '-' + width + '-' + theme + '.png';
    const minimum = Math.min(...colors.map(pair => contrast(...pair)));
    await page.screenshot({ fullPage: true, clip: await forge.boundingBox(), path: path.join(artifacts, filename) });
    console.log(filename, 'overflow', overflow, 'contrast', minimum.toFixed(2), 'columns', columns);
    assert.equal(overflow, 0);
    assert.ok(minimum >= 4.5);
    assert.equal(columns, zoom ? 1 : width >= 1200 ? 3 : width === 720 ? 2 : 1);
    metrics.push({ filename, overflow, measured: colors.length, minimum, columns });
  }
  async function screens(state) {
    for (const width of [1440,720,360]) {
      await page.setViewportSize({ width, height: 900 });
      for (const theme of ['light','dark']) {
        if (await page.locator('html').getAttribute('data-theme') !== theme) await button('Dark theme').click();
        await capture(state, width, theme);
      }
    }
    await page.setViewportSize({ width: 1440, height: 900 });
  }
  await expect(forge).toContainText('No measured rate');
  await forge.locator('summary').filter({ hasText: 'Availability' }).press('Enter');
  await button('Import Series Fearless Pool').press('Enter');
  await expect(forge).toContainText('No earlier picks');
  await label('Manual ban').selectOption('C08');
  await expect(button('Add to Top · C08')).toHaveCount(0);
  await button('Unban C08').click();
  await expect(button('Add to Top · C08')).toBeVisible();
  await forge.locator('summary').filter({ hasText: 'Availability' }).press('Enter');
  await label('Opponent').selectOption('WORKSPACE_SCOUTING');
  await expect(forge).toContainText('REGIME_WITHHELD');
  await label('Opponent').selectOption('MANUAL_DRAFT');
  await label('Enemy Top').selectOption('C06');
  await expect(button('Add to Top · C06')).toHaveCount(0);
  await label('Scope').selectOption('TEAM');
  await label('Champion ID').fill('C01');
  await button('Save comfort').click();
  await expect(button('Edit C01')).toBeVisible();
  await button('Edit C01').click();
  await label('Comfort tier').selectOption('PRACTICING');
  await button('Save comfort').click();
  await expect(forge.locator('.forge-list')).toContainText('PRACTICING');
  await button('Remove override C01').click();
  await expect(button('Edit C01')).toHaveCount(0);
  await label('Scope').selectOption('PERSONAL');
  await label('Comfort tier').selectOption('SIGNATURE');
  await label('Weight Δ').fill('0.5');
  await label('Coach note').fill('Reliable in practice');
  await button('Save comfort').click();
  await expect(forge.locator('.forge-list')).toContainText('COACH_OVERRIDE · By Synthetic coach');
  await expect(forge.locator('.forge-list')).toContainText('SIGNATURE');
  await button('Add to Top · C01').press('Enter');
  await expect(forge).toContainText('1 / 1 profiles');
  await screens('day1');
  await button('Clear').click();
  await label('League cohort').selectOption('LCK');
  await label('From patch').fill('16.09');
  await button('Apply horizon').click();
  await expect(forge).toContainText('CROSSES_REGIME_RESET_BOUNDARY');
  await expect(forge).toContainText('1 / 1 wins');
  await expect(forge).toContainText('Shrunk 54.5%');
  await expect(forge).toContainText('Wilson 95% CI 20.7%–100.0%');
  await expect(forge).toContainText('SPARSE_SUPPORT');
  await fillTree();
  await expect(forge).toContainText('Lane Δ 15m 42');
  await forge.locator('summary').filter({ hasText: 'Synergies' }).first().press('Enter');
  await expect(forge.locator('.forge-column').first()).toContainText('Shrunk 54.5%');
  await screens('sparse');
  await page.evaluate(() => { document.documentElement.style.zoom = '200%'; });
  await capture('zoom200', 1440, 'dark', true);
  await button('Dark theme').click();
  await capture('zoom200', 1440, 'light', true);
  await page.evaluate(() => { document.documentElement.style.zoom = ''; });
  await label('Title').fill('Prepare river control');
  await label('Win condition').fill('Secure vision before the objective.');
  await label('Fallback plan').fill('Trade for mid pressure.');
  await button('Save to Personal Sandbox').click();
  await expect(forge).toContainText('Personal Sandbox · DRAFT');
  await button('Publish to Team Playbook').click();
  await expect(forge).toContainText('Team Playbook · PROPOSED');
  const response = page.waitForResponse('**/send-to-workspace');
  await button('Send to Series Workspace').click();
  const sent = await (await response).json();
  assert.equal(sent.workspace.plan.lifecycle, 'PROPOSED');
  assert.equal(sent.workspace.plan.activation, null);
  assert.equal(sent.blueprint.scope, 'TEAM');
  assert.equal(sent.blueprint.structural_passport.evaluated_slots, 5);
  assert.equal(sent.blueprint.opponent_frame.slots[0].champion_id, 'C06');
  await expect(page.getByRole('heading', { name: 'Strategy plan', exact: true })).toBeVisible();
  await page.screenshot({ path: path.join(artifacts, 'proposal.png'), fullPage: true });
  await navigate('Draft Forge');
  await expect(forge).toContainText('No measured rate');
  await page.route(endpoint, async route => {
    const response = await route.fetch({ headers: { cookie: '' } });
    assert.equal(response.status(), 401);
    await route.fulfill({ response });
  }, { times: 1 });
  await label('League cohort').selectOption('LPL');
  await expect(signIn).toBeVisible();
  assert.deepEqual(errors, []);
  await writeFile(path.join(artifacts, 'visual.json'), JSON.stringify({
    status: 'PASS', fixture: 'SYNTHETIC', chromium: browser.version(), metrics, errors,
  }, null, 2) + '\n');
  console.log('PASS PA40/44, retry, keyboard, tree, branches, reset, roster, PROPOSED, null activation, 401');
} finally {
  await browser?.close();
  server.kill('SIGINT');
  await stopped;
  await rm(directory, { recursive: true, force: true });
}
