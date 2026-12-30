/** WF-105 · synthetic PostgreSQL workspace, local browser only. Run after the frontend build. */
import { checkStartup } from './browser_theme.mjs';
import assert from 'node:assert/strict';
import { minimumTextContrast } from './browser_text_contrast.mjs';
import { spawn } from 'node:child_process';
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
const artifacts = path.join(root, '.test-artifacts', 'phase-b1');
await mkdir(artifacts, { recursive: true });
const probe = createServer().listen(0, '127.0.0.1');
await once(probe, 'listening');
const { port } = probe.address();
await new Promise(resolve => probe.close(resolve));
const base = 'http://127.0.0.1:' + port;
const directory = await mkdtemp(path.join(os.tmpdir(), 'phase-b1-'));
const env = { ...process.env };
for (const key of Object.keys(env)) if (key.startsWith('RIFT_')) delete env[key];
const python = process.env.RIFT_PYTHON ?? path.join(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
const browser = await chromium.launch({ headless: true, executablePath: process.env.RIFT_BROWSER_EXECUTABLE });

async function visual(page, screen) {
  for (const theme of ['stale', 'dark']) {
    await checkStartup(page, theme);
    for (const width of [1440, 1280, 1024, 768, 720, 360]) {
      await page.setViewportSize({ width, height: 900 });
      // The desktop toolbar moves into More at the mobile breakpoint.
      if (screen !== 'signin') {
        const more = page.locator('.kr-secondary-tools');
        if (width <= 768) {
          await expect(more).toHaveJSProperty('open', false);
          await more.locator(':scope > summary').press('Enter');
          await expect(more).toHaveJSProperty('open', true);
          await expect(more.locator('.topbar')).toBeVisible();
          await page.keyboard.press('Escape');
          await expect(more).toHaveJSProperty('open', false);
        } else {
          await expect(page.locator('.main-shell > .topbar')).toBeVisible();
          await expect(more).toHaveCount(0);
        }
      }
      await page.evaluate(() => document.fonts.ready);
      const result = {
        overflow: await page.evaluate(() => document.documentElement.scrollWidth - innerWidth),
        min: await page.evaluate(minimumTextContrast,
          '.playbook *, .auth-panel *, .staff-pill *, .account-team, .staff-signout'),
      };
      const label = [screen, theme, width].join('-');
      if ([1440,720,360].includes(width)) await page.screenshot({ path: path.join(artifacts, label+'.png'), fullPage: true });
      assert.ok(result.overflow <= 1 && result.min[0] >= 4.5, label + ' ' + JSON.stringify(result));
      console.log('PASS', label, 'overflow', result.overflow, 'minimum contrast', result.min[0].toFixed(2));
    }
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  await checkStartup(page, 'stale');
}

async function exercise(accounts) {
  const password = 'Synthetic passphrase';
  const config = {
    bootstrap_users: ['analyst','coach'].map(user_id => ({ user_id, email: user_id+'@example.org', password })),
    bootstrap_memberships: [
      { team_id:'alpha', user_id:'analyst', role:'ANALYST' },
      { team_id:'alpha', user_id:'coach', role:'COACH' },
      { team_id:'beta', user_id:'coach', role:'VIEWER' },
    ],
    google_oidc: { client_id:'demo', client_secret:'fixture', authorization_endpoint:base+'/authorize',
      redirect_uri:base+'/callback', token_endpoint:base+'/token', jwks_uri:base+'/keys' },
  };
  const server = spawn(python, ['scripts/dev.py', '--port', String(port), '--data-dir', path.join(directory, accounts ? 'club' : 'solo')],
    { cwd:root, env: accounts ? { ...env, RIFT_ACCOUNTS_AUTH_JSON:JSON.stringify(config) } : env, stdio:['ignore','ignore','pipe'] });
  const stopped = once(server,'close');
  let log = '';
  server.stderr.on('data', data => { log = (log+data).slice(-4096); });
  const page = await browser.newPage({ viewport:{ width:1440, height:900 }, reducedMotion:'reduce' });
  const errors = [];
  page.on('pageerror', err => errors.push(err.message));
  page.setDefaultTimeout(8000);
  await page.route('**/*', route => new URL(route.request().url()).origin === base ? route.continue() : route.abort());
  const button = name => page.getByRole('button', { name, exact:true });
  const fill = (label, value) => page.getByLabel(label, {exact:true}).fill(value);
  async function login(user) {
    await fill('Email', user+'@example.org');
    await fill('Password', password);
    await page.keyboard.press('Enter');
    await expect(page.getByTestId('staff-identity')).toContainText(user);
  }
  try {
    for (let i=0; i<200 && !log.includes('Uvicorn running on '+base) && server.exitCode === null; i++) await wait(100);
    assert.ok(log.includes('Uvicorn running on '+base), log);
    await page.goto(base);
    if (accounts) {
      await expect(button('Continue with Google')).toBeVisible();
      await visual(page, 'signin');
      await button('Register').click();
      await fill('Display name','Solo');
      await fill('Email','solo@example.org');
      await fill('Password',password);
      await button('Create account').click();
      await button('Forge').click();
      await button('Playbook').click();
      await expect(button('New blueprint')).toBeEnabled();
      await expect(page.getByTestId('staff-identity')).toContainText('Personal only');
      await page.getByTestId('staff-identity').click();
      await button("Sign out").click();
      await login('analyst');
    }
    await button('Create synthetic series').click();
    await expect(page).toHaveURL(/workspace=ws-/);
    const workspaceUrl = page.url();
    await page.setViewportSize({ width:720, height:900 });
    await button('Workspace').click();
    await button('Forge').press('Enter');
    await expect(page.locator('#main-content')).toBeFocused();
    await button('Playbook').press('Enter');
    await expect(button('New blueprint')).toBeEnabled();
    await button('New blueprint').focus();
    await page.keyboard.press('Enter');
    await expect(page.getByLabel('Title', { exact:true })).toBeFocused();
    assert.ok(await page.evaluate(() => document.activeElement.matches(':focus-visible')));
    await fill('Title','Mid priority');
    await fill('Patch ID','27.01');
    await fill('From patch','27.01');
    await fill('Top','C07');
    await fill('Middle','C21');
    await fill('Win condition','Secure river vision before committing.');
    await fill('Fallback plan','Reset through mid.');
    if (accounts) await visual(page, 'editor');
    await button('Create blueprint').click();
    await button('Edit').click();
    await fill('Title','Mid priority before river');
    await button('Save changes').click();
    await button('Publish to Team').click();
    await expect(page.getByText('PROPOSED · v1')).toBeVisible();
    if (accounts) {
      await expect(button('Approve')).toBeDisabled();
      await expect(page.getByText('Coach authority required')).toBeVisible();
      await visual(page, 'team');
      await page.evaluate(() => { document.body.style.zoom = '200%'; });
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
      await page.evaluate(() => { document.body.style.zoom = ''; });
      await page.getByTestId('staff-identity').click();
      await button("Sign out").click();
      await login('coach');
      await expect(page.getByRole('heading', { name:'Draft', exact:true })).toBeVisible();
      await button('Forge').click();
      await button('Playbook').click();
      await expect(page.getByText('No saved plans. Choose New blueprint or build in Draft Forge.')).toBeVisible();
      await button('Team Playbook').click();
    }
    await button('Approve').click();
    await expect(page.getByText('APPROVED · v2')).toBeVisible();
    await button('Fork to Personal').click();
    await expect(page.getByText('DRAFT · v1')).toBeVisible();
    await button('Team Playbook').click();
    const sent = page.waitForResponse(r => r.url().endsWith('/send-to-workspace'));
    await button('Send to Series Workspace').click();
    const result = await (await sent).json();
    assert.equal(result.workspace.plan.lifecycle, 'PROPOSED');
    assert.equal(result.workspace.plan.activation, null);
    assert.equal(result.workspace.active_series_plan, null);
    await expect(page.getByRole('heading', {name:'Plan', exact:true})).toBeVisible();
    await expect(page.getByRole('region', {name:'Legal draft branches'})).toBeVisible();
    assert.equal(page.url(), workspaceUrl);
    if (await button('Workspace').isVisible()) await button('Workspace').click();
    await button('Forge').click();
    await button('Playbook').click();
    await button('Team Playbook').click();
    await expect(button('Edit')).toBeVisible();
    await button('Archive').press('Enter');
    await expect(page.getByText('ARCHIVED · v4')).toBeVisible();
    await expect(button('Fork to Personal')).toBeEnabled();
    if (accounts) await visual(page, 'archived');
    await expect(button('Edit')).toHaveCount(0);
    if (accounts) {
      await page.getByTestId('staff-identity').click();
      await page.getByLabel('Active team').selectOption('beta');
      await expect(page.getByTestId('staff-identity')).toContainText('beta');
      await expect(page).toHaveURL(base+'/');
      await button('Forge').click();
      await button('Playbook').click();
      await button('Team Playbook').click();
      await expect(page.getByText('No team blueprints yet. Explore a composition in Draft Forge.')).toBeVisible();
    }
    assert.deepEqual(errors, []);
    console.log('PASS', accounts ? 'ACCOUNTS_OIDC_EMAIL' : 'LOCAL_LOOPBACK', 'PA44 keyboard, publish, approve, fork, PROPOSED handoff, archived read-only');
  } finally {
    await page.close();
    server.kill('SIGINT');
    await stopped;
  }
}
try {
  await exercise(true);
  await exercise(false);
} finally {
  await browser.close();
  await rm(directory, {recursive:true, force:true});
}
