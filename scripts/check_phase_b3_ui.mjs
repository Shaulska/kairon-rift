/** PA40 / PA44. Synthetic local store and PostgreSQL. No external browser requests. */
import { checkStartup } from './browser_theme.mjs';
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
    'Draft Forge': ['Forge', 'Draft Forge'],
    'Playbook': ['Forge', 'Playbook'],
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
  const forge = page.getByRole('region', { name: 'Draft Forge workbench' });
  const selects = ['Opponent', 'League cohort', 'Comfort tier', 'Enemy Top', 'Champion ID', 'Scope', 'Manual ban'];
  function label(name) {
    const role = selects.includes(name) ? 'combobox' : name === 'Weight adjustment' ? 'spinbutton'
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
  await expect(forge.locator('.forge-evidence .matchups-rate')).toHaveCount(0);
  await button('Branch B').press('Enter');
  // A new branch copies the slots, while the undo stack stays branch-local.
  await expect(button('Undo last pick')).toBeDisabled();
  await button('Remove C05').click();
  await expect(forge).toContainText('4 / 4 profiles');
  await button('Undo last pick').click();
  await expect(forge).toContainText('5 / 5 profiles');
  await button('Remove C05').click();
  // The second lineup must survive switching away before its evidence arrives.
  await expect(forge).toContainText('4 / 4 profiles');
  let release;
  const hold = new Promise(resolve => { release = resolve; });
  await page.route(endpoint, async route => { await hold; await route.continue(); }, { times: 1 });
  try {
    const evaluating = page.waitForRequest(endpoint);
    await button('Add to Support · C08').click();
    await evaluating;
    await expect(button('Remove C08')).toBeVisible();
    await button('Branch A').click();
  } finally {
    release();
  }
  await expect(button('Remove C05')).toBeVisible();
  await expect(forge).toContainText('Compare with Branch B');
  const comparison = forge.locator('details').filter({has: page.locator('summary', {hasText:'Compare with Branch B'})});
  await comparison.locator('summary').first().click();
  await expect(comparison.locator('.kr-role-pair').last()).toContainText('C08');
  await expect(comparison).toContainText('5 / 5 profiles');
  await comparison.locator('summary').first().click();
  await expect(button('Remove C08')).toHaveCount(0);
  await button('Clear').press('Enter');
  await label('Find champion').fill('C12');
  await expect(forge.locator('.forge-list article')).toHaveCount(1);
  await label('Find champion').fill('');
  await button('New / Switch series').click();
  await button('Create synthetic series').click();
  await expect(button('Fill legal fixture draft')).toBeVisible();
  await navigate('Draft Forge');
  const metrics = [];
  async function capture(state, width, theme, zoom = false) {
    await page.evaluate(() => document.fonts.ready);
    await page.evaluate(() => window.scrollTo(0,0));
    const { overflow, measured, columns } = await forge.evaluate(root => {
      const nodes = [...root.querySelectorAll('*')].filter(el => el.getClientRects().length && el.clientWidth);
      const overflow = Math.max(document.documentElement.scrollWidth - innerWidth,
        root.scrollWidth - root.clientWidth, ...nodes.map(el => el.scrollWidth - el.clientWidth));
      const measured = nodes.filter(el => el.matches('input,button,textarea,select') ||
        [...el.childNodes].some(c => c.nodeType === Node.TEXT_NODE && c.textContent.trim())).length;
      const columns = new Set([...root.querySelector('.forge-grid').children].map(child => child.getBoundingClientRect().left)).size;
      return { overflow, measured, columns };
    });
    const filename = state + '-' + width + '-' + theme + '.png';
    const sample = await page.evaluate(minimumTextContrast, '.forge *');
    const minimum = sample[0];
    await page.screenshot({ fullPage: true, clip: await forge.boundingBox(), path: path.join(artifacts, filename) });
    console.log(filename, 'overflow', overflow, 'contrast', minimum.toFixed(2), 'columns', columns);
    assert.equal(overflow, 0);
    assert.ok(minimum >= 4.5, JSON.stringify(sample));
    assert.equal(columns, zoom ? 1 : width >= 1200 ? 3 : width >= 1024 ? 2 : 1);
    metrics.push({ filename, overflow, measured, minimum, columns });
  }
  async function screens(state) {
    for (const width of [1440, 1024, 720, 360]) {
      await page.setViewportSize({ width, height: 900 });
      for (const theme of ['stale','dark']) {
        await checkStartup(page, theme);
        await capture(state, width, theme);
      }
    }
    await page.setViewportSize({ width: 1440, height: 900 });
  }
  await expect(forge).toContainText('No measured rate');
  await forge.locator('summary').filter({ hasText: 'Availability' }).press('Enter');
  await expect(forge).toContainText('Fearless always on');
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
  await forge.getByRole('tab', { name: 'Playbooks', exact: true }).click();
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
  await label('Weight adjustment').fill('0.5');
  await label('Coach note').fill('Reliable in practice');
  await button('Save comfort').click();
  await expect(forge.locator('.forge-list')).toContainText('COACH_OVERRIDE · By Synthetic coach');
  await expect(forge.locator('.forge-list')).toContainText('SIGNATURE');
  await button('Add to Top · C01').press('Enter');
  await expect(forge).toContainText('1 / 1 profiles');
  await screens('day1');
  await button('Clear').click();
  const filterSummary = forge.locator('.forge-filters summary');
  await filterSummary.press('Enter');
  await label('League cohort').selectOption('LCK');
  await label('From patch').fill('16.09');
  await button('Apply horizon').click();
  await filterSummary.press('Enter');
  await expect(filterSummary).toContainText('LCK · 16.09');
  await expect(forge).toContainText('CROSSES_REGIME_RESET_BOUNDARY');
  await expect(forge).toContainText('1 win / 1 game');
  await expect(forge).toContainText('Smoothed win rate 54.5%');
  await forge.locator(".forge-candidate-card").filter({ has: button("Add to Top · C01") }).locator(".forge-card-details summary").press("Enter");
  await expect(forge).toContainText('95% range · 20.7%–100.0%');
  await expect(forge).toContainText('Low sample');
  await expect(forge.locator('.forge-evidence .matchups-rate').first()).toHaveAttribute('data-band', 'above');
  await expect(forge).not.toContainText(/\b[mn]\s*=/);
  await fillTree();
  await expect(forge).toContainText('Gold gap at 15 min · 42g across 1 game');
  await forge.locator('summary').filter({ hasText: 'Synergies' }).first().press('Enter');
  await expect(forge.locator('.forge-column').first()).toContainText('Smoothed win rate 54.5%');
  await screens('sparse');
  await page.evaluate(() => { document.documentElement.style.zoom = '200%'; });
  await checkStartup(page, 'dark');
  await capture('zoom200', 1440, 'dark', true);
  await checkStartup(page, 'stale');
  await capture('zoom200', 1440, 'stale', true);
  await page.evaluate(() => { document.documentElement.style.zoom = ''; });
  await label('Title').fill('Prepare river control');
  await label('Win condition').fill('Secure vision before the objective.');
  await label('Fallback plan').fill('Trade for mid pressure.');
  await button('Save to Personal Sandbox').click();
  await expect(forge).toContainText('Personal Sandbox · DRAFT');
  await button('Publish to Team Playbook').click();
  await expect(forge).toContainText('Team Playbook · PROPOSED');
  await forge.getByRole('combobox', { name: 'Anchor timing' }).selectOption('SECOND');
  await forge.getByRole('combobox', { name: 'If Champion 01 is banned' }).selectOption('C08');
  const response = page.waitForResponse('**/send-to-workspace');
  await button('Send to Series Workspace').click();
  const sent = await (await response).json();
  assert.equal(sent.workspace.plan.lifecycle, 'PROPOSED');
  assert.equal(sent.workspace.plan.activation, null);
  assert.equal(sent.blueprint.scope, 'TEAM');
  assert.equal(sent.blueprint.structural_passport.evaluated_slots, 5);
  assert.equal(sent.blueprint.opponent_frame.slots[0].champion_id, 'C06');
  await expect(page.getByRole('heading', { name: 'Plan', exact: true })).toBeVisible();
  const assessment = sent.workspace.assessment;
  const review = assessment.playbook_review;
  assert.deepEqual(review.ally_slots, sent.blueprint.ally_slots);
  assert.deepEqual(review.structural_passport, sent.blueprint.structural_passport);
  assert.deepEqual(review.opponent_frame, sent.blueprint.opponent_frame);
  assert.equal(review.version, sent.blueprint.version - 1);
  assert.equal(assessment.selected_branch_id, null);
  assert.equal(sent.workspace.draft.locked, false);
  assert.equal(sent.workspace.draft.actions.length, 0);
  const own = sent.workspace.series.teams[0].team_id;
  const lineup = branch => branch.actions.filter(a => a.kind === 'PICK' && a.acting_team_id === own).map(a => a.champion_id);
  assert.deepEqual(lineup(assessment.branches[0]), ['C02', 'C01', 'C03', 'C04', 'C05']);
  assert.deepEqual(lineup(assessment.branches[1]), ['C02', 'C08', 'C03', 'C04', 'C05']);
  const submitted = page.getByRole('region', { name: 'Submitted playbook' });
  await expect(submitted).toContainText('Submitted lineup · 5 / 5');
  await expect(submitted.locator('.handoff-slots .kr-role-mark svg')).toHaveCount(5);
  await expect(submitted.locator('p .kr-role-mark[data-lane="TOP"]')).toHaveAttribute('title', 'Top');
  await expect(submitted.locator('.handoff-slots .kr-role-mark[data-lane="SUPPORT"]')).toHaveAttribute('title', 'Support');
  await expect(submitted).toContainText('Champion 05');
  await expect(submitted).toContainText('Opponent ·');
  await expect(submitted).toContainText('Champion 06');
  await expect(submitted).toContainText('Replacement ·');
  await expect(submitted).toContainText('Champion 08');
  await expect(submitted).toContainText('Staff selected');
  await expect(submitted).toContainText('Different patches');
  await expect(submitted).toContainText('Manual review only');
  await page.screenshot({ path: path.join(artifacts, 'proposal.png'), fullPage: true });
  for (const width of [360, 720, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    assert.ok(await submitted.evaluate(el => el.scrollWidth <= el.clientWidth + 1));
  }
  await navigate('Draft Forge');
  await expect(forge).toContainText('No measured rate');
  await page.route(endpoint, async route => {
    const response = await route.fetch({ headers: { cookie: '' } });
    assert.equal(response.status(), 401);
    await route.fulfill({ response });
  }, { times: 1 });
  await filterSummary.press('Enter');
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
