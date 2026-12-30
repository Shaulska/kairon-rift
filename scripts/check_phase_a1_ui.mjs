/** WF-101 · synthetic PostgreSQL workspace, local browser only. Run after the frontend build. */
import { checkStartup } from './browser_theme.mjs';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { mkdir, mkdtemp, readFile, rm } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { createServer } from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { setTimeout as wait } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const { chromium, expect } = createRequire(new URL('../frontend/package.json', import.meta.url))('@playwright/test');
const artifacts = path.join(root, '.test-artifacts', 'phase-a1');
await mkdir(artifacts, { recursive: true });
const probe = createServer().listen(0, '127.0.0.1');
await once(probe, 'listening');
const { port } = probe.address();
await new Promise(resolve => probe.close(resolve));
const base = 'http://127.0.0.1:' + port;
const directory = await mkdtemp(path.join(os.tmpdir(), 'phase-a1-'));
const env = { ...process.env };
for (const key of Object.keys(env)) if (key.startsWith('RIFT_')) delete env[key];
const python = process.env.RIFT_PYTHON ?? path.join(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
const server = spawn(python, ['scripts/dev.py', '--port', String(port), '--data-dir', directory],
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
  const dialog = page.getByRole('dialog');
  const navTarget = {
    'Research': ['Lab', 'Research'],
    'Meta': ['Intel', 'Meta'],
    'Scouting': ['Intel', 'Scouting'],
    'Scrims': ['Intel', 'Scrims'],
    'Draft Forge': ['Forge', 'Draft Forge'],
    'Playbook': ['Forge', 'Playbook'],
    'Draft': ['Series', '1. Draft'],
    'Plan': ['Series', '2. Plan'],
    'Replay': ['Series', '3. Replay'],
    'Review': ['Series', '4. Review'],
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
  await page.goto(base);
  await button('Create synthetic series').click();
  await expect(button('Fill legal fixture draft')).toBeVisible();
  const workspace = new URL(page.url()).searchParams.get('workspace');
  assert.ok(workspace);
  const endpoint = base + '/v1/workspaces/' + workspace + '/export';
  const brief = { scope: 'FULL_BRIEF', format: 'MARKDOWN' };
  for (const flags of [{ include_raw_payload: true }, { include_observer_only_telemetry: true }, { perspective_kind: 'OBSERVER' }]) {
    const response = await page.request.post(endpoint, { data: { ...brief, ...flags } });
    assert.equal(response.status(), 403);
    assert.equal(response.headers()['cache-control'], 'no-store');
    assert.equal((await response.json()).error.code, 'POLICY_DENIED');
  }
  await page.route('**/v1/research/runs', route => route.fulfill({ status: 503, json: {} }), { times: 1 });
  await navigate('Research');
  const archive = page.locator('#offline-runs');
  await expect(archive).toHaveJSProperty('open', false);
  await expect(page.getByRole('alert')).toContainText('Research records unavailable');
  await button('Retry').click();
  await page.locator('.lab-strip summary').click();
  await expect(page.getByText(/UNCONFIGURED/)).toBeVisible();
  await button('Offline runs').click();
  await expect(archive.locator(':scope > summary')).toBeFocused();
  await page.getByRole('combobox', { name: 'Model', exact: true }).selectOption('M08');
  await expect(page.locator('.research-grid article')).toHaveCount(1);
  await page.getByRole('combobox', { name: 'Model', exact: true }).selectOption('');
  await button('Export brief').click();
  await page.route(endpoint, async route => {
    const response = await route.fetch({ postData: { ...brief, include_raw_payload: true } });
    await route.fulfill({ response });
  }, { times: 1 });
  await button('Preview brief').click();
  await expect(dialog.getByRole('alert')).toContainText('POLICY_DENIED');
  await expect(button('Download Markdown')).toHaveCount(0);
  await page.keyboard.press('Escape');
  for (const [view, scope] of [['Plan', 'PLAN'], ['Review', 'DECISION_REVIEW']]) {
    await navigate(view);
    await button('Export brief').click();
    await expect(dialog.getByLabel('Scope')).toHaveValue(scope);
    await button('Close').click();
  }
  for (const width of [1440, 720, 360]) {
    await page.setViewportSize({ width, height: width === 360 ? 844 : 900 });
    for (const theme of ['stale', 'dark']) {
      await checkStartup(page, theme);
      const ratios = [];
      async function capture(name, target) {
        await page.evaluate(async () => { await document.fonts.ready; window.scrollTo(0, 0); });
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), name + ' page overflow');
        assert.ok(await target.evaluate(el => el.scrollWidth <= el.clientWidth + 1), name + ' panel overflow');
        const ratio = await target.locator('h2').first().evaluate(contrast);
        assert.ok(ratio >= 4.5, name + ' heading contrast ' + ratio);
        ratios.push(ratio.toFixed(2));
        await page.screenshot({ path: path.join(artifacts, name + '-' + width + '-' + theme + '.png') });
      }
      await navigate('Research');
      await expect(page.locator('.research-boundary')).toContainText('MODEL_NOT_ADMITTED · M08_MODEL_NOT_ADMITTED');
      await expect(archive).toHaveJSProperty('open', false);
      await archive.locator(':scope > summary').press('Enter');
      const shadow = page.locator('article').filter({ hasText: 'WF-092 F3' });
      await shadow.locator('summary').press('Enter');
      await expect(shadow.locator('tbody tr')).toHaveCount(9);
      for (const gate of ['G4', 'G6']) await expect(shadow.locator('tr').filter({ hasText: gate })).toContainText('OPEN');
      await capture('research', page.locator('.research-lab'));
      await navigate('Meta');
      const patch = page.getByRole('region', { name: 'Patch reference' });
      await patch.locator('summary').press('Enter');
      await expect(patch).toContainText('Rank-one base cooldown');
      await expect(patch).toContainText('27.01');
      await capture('meta', patch);
      const share = page.locator(".kr-secondary-tools > summary");
      if (await share.isVisible()) await share.click();
      await button('Export brief').click();
      await expect(dialog.getByRole('combobox', { name: 'Perspective', exact: true })).toHaveValue('TEAM');
      await dialog.getByLabel('Monitor cutoff').fill('620');
      await dialog.getByLabel('Late correction addendum').check();
      const response = page.waitForResponse(endpoint);
      await button('Preview brief').click();
      const { content } = await (await response).json();
      await expect(dialog.locator('pre')).toHaveText(content);
      assert.ok(content.includes('OBSERVER_ONLY_REDACTED') && content.includes('CORRECTED_RECONSTRUCTION'));
      await capture('markdown', dialog);
      const downloaded = page.waitForEvent('download');
      await button('Download Markdown').click();
      assert.equal(await readFile(await (await downloaded).path(), 'utf8'), content);
      await dialog.getByLabel('Format').selectOption('PRINT_HTML');
      await expect(button('Download Markdown')).toHaveCount(0);
      await button('Preview brief').click();
      const frame = dialog.frameLocator('iframe');
      await expect(frame.locator('h1')).toHaveText('Kairon Rift Export');
      await expect(frame.locator('script')).toHaveCount(0);
      await expect(frame.locator('body')).toContainText('OBSERVER_ONLY_REDACTED');
      assert.ok(await frame.locator('html').evaluate(el => el.scrollWidth <= el.clientWidth + 1));
      await expect(dialog.locator('iframe')).toHaveAttribute('sandbox', 'allow-same-origin allow-modals');
      await capture('print', dialog);
      if (width === 1440 && theme === 'stale') {
        const sheet = await browser.newPage();
        await sheet.setContent(await dialog.locator('iframe').getAttribute('srcdoc'));
        const pdf = await sheet.pdf({ format: 'A4', path: path.join(artifacts, 'print-sample.pdf') });
        assert.equal(pdf.subarray(0, 5).toString(), '%PDF-');
        await sheet.close();
      }
      // Exercise the call without launching a host print dialog.
      await frame.locator('body').evaluate(() => { window.print = () => document.body.dataset.printed = 'yes'; });
      await button('Print / Save as PDF').click();
      await expect(frame.locator('body')).toHaveAttribute('data-printed', 'yes');
      await page.keyboard.press('Escape');
      await expect(dialog).toHaveCount(0);
      console.log('PASS', width, theme, 'research/meta/markdown/print heading ratios', ratios.join('/'));
    }
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  await navigate('Research');
  await archive.locator(':scope > summary').press('Enter');
  await page.evaluate(() => { document.body.style.zoom = '200%'; });
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), '200% reflow');
  await page.evaluate(() => { document.body.style.zoom = ''; });
  await navigate('Draft');
  // A confirmed action must supersede a pending read, even if that read returns last.
  const held = Promise.withResolvers();
  const release = Promise.withResolvers();
  await page.route('**/snapshot', async route => {
    const response = await route.fetch();
    held.resolve();
    await release.promise;
    await route.fulfill({ response });
  }, { times: 1 });
  await button('Refresh workspace').click();
  await held.promise;
  try {
    await button('Fill legal fixture draft').click();
    await expect(button('Lock draft')).toBeVisible({ timeout: 20000 });
  } finally {
    release.resolve();
  }
  await page.waitForLoadState('networkidle');
  await expect(button('Lock draft')).toBeVisible();
  console.log('PASS Chromium A4 PDF, 200% CSS zoom, superseded refresh');
  assert.deepEqual(errors, []);
  console.log('PASS policy, keyboard, retry, scope defaults, server downloads and sandboxed print dispatch');
} finally {
  await browser?.close();
  server.kill('SIGINT');
  await stopped;
  await rm(directory, { recursive: true, force: true });
}
