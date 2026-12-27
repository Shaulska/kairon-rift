// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
/** WF-163. Synthetic local store and PostgreSQL. No external browser requests. */
import { expectTheme, setTheme } from './browser_theme.mjs';
import assert from 'node:assert/strict';
import { minimumTextContrast } from './browser_text_contrast.mjs';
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
const artifacts = path.join(root, '.test-artifacts', 'wf163');
await mkdir(artifacts, { recursive: true });
const probe = createServer().listen(0, '127.0.0.1');
await once(probe, 'listening');
const { port } = probe.address();
await new Promise(resolve => probe.close(resolve));
const base = 'http://127.0.0.1:' + port;
const directory = await mkdtemp(path.join(os.tmpdir(), 'wf163-'));
const env = { ...process.env };
for (const key of Object.keys(env)) if (key.startsWith('RIFT_')) delete env[key];
const python = process.env.RIFT_PYTHON ?? path.join(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
env.RIFT_KB_DB_PATH = path.join(directory, "navigation.sqlite");
execFileSync(python, ['-c', `
import os
from pathlib import Path
from tests.backend.test_wf163_navigation_and_sorting import navigation_kb
from rift_oracle.adapters.riot_catalog import DEFAULT_CACHE, read_catalog
catalog = read_catalog(DEFAULT_CACHE)
assert len(catalog.champions) > 100, "Install the local Data Dragon catalog before this walkthrough."
print("Data Dragon", catalog.version, len(catalog.champions), "champions")
navigation_kb(Path(os.environ["RIFT_KB_DB_PATH"]).parent, [c.id for c in catalog.champions])
`], { cwd: root, env, stdio: 'inherit' });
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
  const offOrigin = [], lanes = [], layouts = [];
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
  page.on('response', response => {
    if (response.status() >= 400) errors.push([response.status(), new URL(response.url()).pathname]);
  });
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.origin !== base) {
      offOrigin.push(url.origin);
      return route.abort();
    }
    if (url.pathname === '/v1/kb/champions' && url.searchParams.get('limit') === '12') {
      lanes.push(url.searchParams.get('league') + '/' + url.searchParams.get('role'));
    }
    return route.continue();
  });
  const button = name => page.getByRole('button', { name, exact: true });
  const fill = (label, value) => page.getByLabel(label, { exact: true }).fill(value);
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto(base, { waitUntil: "networkidle" });
  await button("Draft & Playbooks").click();
  const forge = page.locator(".forge");
  const clash = page.locator(".clash-prep");
  const book = page.locator(".playbook");
  const shot = async file => {
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: path.join(artifacts, file + '.png') });
  };
  // Probe the five existing CSS bands on both depth surfaces, independently of fixture outcomes.
  async function checkBands(theme) {
    const bands = ['low', 'below', 'even', 'above', 'high'];
    await page.evaluate(values => {
      for (const surface of ['kr-surface-z0', 'kr-card-z1']) {
        const wrapper = document.createElement('div');
        wrapper.className = surface;
        wrapper.dataset.rateProbe = '';
        for (const band of values) {
          const sample = document.querySelector('.forge .matchups-rate').cloneNode(true);
          sample.dataset.band = band;
          wrapper.append(sample);
        }
        document.body.append(wrapper);
      }
    }, bands);
    try {
      const colors = new Set();
      const ratios = [];
      for (const band of bands) {
        const [ratio, , , color] = await page.evaluate(minimumTextContrast,
          `[data-rate-probe] .matchups-rate[data-band="${band}"]`);
        colors.add(color);
        ratios.push(ratio.toFixed(2));
        assert.ok(ratio >= 4.5);
      }
      assert.equal(colors.size, 5);
      console.log('PASS', theme, 'Z0/Z1 band minima', ratios.join(', '));
    } finally {
      await page.locator('[data-rate-probe]').evaluateAll(nodes => nodes.forEach(node => node.remove()));
    }
  }
  async function audit(screen, selector, open) {
    for (const theme of ['dark', 'light']) {
      await setTheme(page, theme);
      if (screen === 'forge') await checkBands(theme);
      for (const [width, zoom] of [[1440, 1], [1280, 1], [1222, 1], [1024, 1], [768, 1], [720, 1],
        [390, 1], [360, 1], [320, 1], [1440, 2]]) {
        const height = width === 1222 ? 666 : width === 1280 ? 720 : 900;
        await page.setViewportSize({ width, height });
        await page.evaluate(z => {
          document.documentElement.style.zoom = z === 2 ? '200%' : '';
          document.querySelector('.main-content').scrollTop = 0;
          window.scrollTo(0, 0);
        }, zoom);
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
        if (open) {
          await open();
          await expect(page.locator('.role-options')).toBeInViewport({ ratio: 1 });
        }
        await page.evaluate(() => document.fonts.ready);
        const sample = await page.evaluate(minimumTextContrast, selector + ' *');
        const layout = await page.locator(selector).evaluate(el => {
          const root = document.documentElement;
          const overflow = Math.max(0, root.scrollWidth - innerWidth, el.scrollWidth - el.clientWidth);
          const grid = el.querySelector('.forge-grid');
          const columns = grid && new Set([...grid.children].map(c => c.getBoundingClientRect().left)).size;
          return { overflow, outerY: root.scrollHeight - innerHeight, columns };
        });
        const row = { screen, theme, width, height, zoom, ...layout, contrast: sample[0] };
        layouts.push(row);
        assert.ok(layout.overflow <= 1 && sample[0] >= 4.5, JSON.stringify({ row, sample }));
        if (screen === 'forge') {
          assert.equal(layout.columns, zoom === 2 ? 1 : width >= 1200 ? 3 : width >= 1024 ? 2 : 1);
          if (width >= 1200 && zoom === 1) {
            assert.ok(layout.outerY <= 1, JSON.stringify(row));
            await expect(forge.locator('.forge-candidate-card').first()).toBeInViewport({ ratio: 1 });
            await expect(forge.locator('.forge-slot-btn').first()).toBeInViewport({ ratio: 1 });
          }
        }
        if (zoom === 1 && [1440, 1280, 1222, 360].includes(width)) {
          const prefix = width === 1440 ? { forge: 'forge-meta-rail', clash: 'clash-meta-picker',
            playbook: 'playbook-visual', editor: 'playbook-picker' }[screen] : screen;
          await shot([prefix, width, theme].join('-'));
        }
        if (open) await page.keyboard.press('Escape');
      }
      await page.evaluate(() => { document.documentElement.style.zoom = ''; });
      await page.emulateMedia({ forcedColors: 'active' });
      if (open) await open();
      await expect(page.locator(selector)).toBeVisible();
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
      await shot(screen + '-forced-' + theme);
      if (open) await page.keyboard.press('Escape');
      await page.emulateMedia({ forcedColors: 'none' });
    }
    await setTheme(page, 'dark');
    console.log('PASS', screen, 'both themes, 9 widths, 200% zoom and forced colors');
  }

  await expectTheme(page, 'dark');
  const first = forge.locator('.forge-rail .forge-list article').first();
  await expect(first).toContainText('Ornn');
  await expect(first).toContainText('7 games');
  await expect(first).toContainText('Pres 100.0%');
  await expect(first.locator('.matchups-rate').first()).toHaveText('29.4%');
  await expect(forge.locator('.forge-rail .forge-list article')).toHaveCount(5);
  await expect(forge.locator('.forge-rail .forge-list')).not.toContainText('Garen');
  await expect(first.locator('img')).toHaveJSProperty('complete', true);
  assert.ok(await first.locator('img').evaluate(img => img.naturalWidth > 0));
  await expect(forge.locator('.forge-canvas .forge-list')).toHaveCount(0);
  await audit('forge', '.forge');
  await forge.locator('.forge-slot-card').nth(2).click({ position: { x: 16, y: 20 } });
  await expect(button('Target Middle')).toBeVisible();
  await button('Select Top').click();
  await button('Win rate').click();
  await expect(first).toContainText('Gnar');
  await expect(first).toContainText('61.5%');
  await shot('forge-win-rate-1440-dark');
  await first.locator('summary').click();
  await expect(first).toContainText('95% range');
  await first.locator('summary').click();
  const order = ['Top', 'Jungle', 'Middle', 'Bottom', 'Support'];
  for (const [i, id] of ['Gnar', 'Sejuani', 'Orianna', 'Ashe', 'Nautilus'].entries()) {
    await expect(first.locator('.forge-slot-btn')).toHaveAccessibleName('Add to ' + order[i] + ' · ' + id);
    await first.locator('.forge-slot-btn').click();
    await expect(button('Remove ' + id)).toBeVisible();
  }
  await expect(forge.locator('.forge-complete')).toContainText('Composition complete · 5 / 5');
  await expect(forge.locator('.forge-complete .forge-pair')).toHaveCount(10);
  await expect(forge.locator('.forge-canvas')).toContainText('Structural passport');
  await expect(forge.locator('.forge-canvas')).toContainText('Fearless series resilience');
  await forge.getByRole('group', { name: 'Role filter' }).getByRole('button', { name: 'All' }).click();
  const universe = Number(await forge.locator('.forge-rail-head .forge-mono-count').textContent());
  assert.ok(universe > 100);
  await expect(forge.locator('.forge-rail-item')).toHaveCount(universe);
  await fill('Find champion', 'Wuk');
  await expect(button('Slot MonkeyKing')).toBeDisabled();
  await button('Remove Gnar').click();
  const offMeta = forge.getByRole('button', { name: /^Show \d+ off-meta champions/ });
  await offMeta.click();
  await expect(button('Add to Top · MonkeyKing')).toBeEnabled();
  await button('Hide off-meta').click();
  await expect(button('Add to Top · MonkeyKing')).toHaveCount(0);
  await fill('Find champion', 'Wuk');
  await expect(button('Add to Top · MonkeyKing')).toBeEnabled();
  await button('Reset').click();
  console.log('PASS five ranked clicks, complete pairs, full catalog, partial display name and off-meta search');

  await button('Clash & 5-Stack').click();
  await expect(clash.locator('.clash-starters')).toHaveCount(5);
  await expect(clash.locator('.clash-starters button')).toHaveCount(20);
  await shot('clash-empty-1440-dark');
  await button('Add Ornn to Top').click();
  const jungle = page.getByRole('searchbox', { name: 'Add Jungle champion' });
  const dropdown = clash.locator('.clash-options');
  const openJungle = async () => {
    await jungle.click();
    await expect(dropdown).toContainText('Jungle pro meta');
  };
  await expect(clash.locator('.clash-pick')).toContainText('Ornn');
  await expect(clash).toContainText('1/3 ready');
  await audit('clash', '.clash-prep', openJungle);
  await openJungle();
  const suggested = dropdown.locator('.role-picker-option').first();
  await expect(suggested).toContainText('Vi');
  await dropdown.getByRole('button', { name: 'Win rate' }).click();
  await expect(suggested).toContainText('Sejuani');
  await suggested.click();
  await expect(dropdown).toHaveCount(0);
  await expect(button('Remove Sejuani from Jungle')).toBeVisible();
  await openJungle();
  await expect(dropdown).not.toContainText('Sejuani');
  await jungle.press('ArrowDown');
  await expect(suggested).toBeFocused();
  await page.keyboard.press('ArrowDown');
  await expect(dropdown.locator('.role-picker-option').nth(1)).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(jungle).toBeFocused();
  await jungle.fill('Vi');
  await expect(suggested.locator('.matchups-rate')).toHaveText('29.4%');
  await jungle.press('Escape');
  await expect(dropdown).toHaveCount(0);
  await clash.locator('.clash-bans summary').click();
  await page.getByLabel('Enemy target bans', { exact: true }).click();
  await expect(suggested).toContainText('Ornn');
  await page.getByLabel('Our planned bans', { exact: true }).click();
  const banNames = await dropdown.locator('.role-picker-option').allTextContents();
  assert.ok(banNames.length > 0 && banNames.length === new Set(banNames).size);
  await clash.locator('h2').first().click();
  await expect(dropdown).toHaveCount(0);
  assert.deepEqual(lanes.slice().sort(), order.map(l => 'ALL_TIER1/' + l.toUpperCase()).sort());
  await clash.getByLabel('Pro reference').selectOption('LPL');
  await expect(clash.locator('.clash-starters')).toHaveCount(0);
  await jungle.fill('Wukong');
  await jungle.press('Enter');
  await expect(button('Remove Wukong from Jungle')).toBeVisible();
  console.log('PASS starters, one cohort fetch per role, sorting, both ban lists and catalog fallback');

  await button('Playbook').click();
  await button('New blueprint').click();
  await fill('Title', 'River priority');
  await fill('Patch ID', '27.01');
  await fill('Win condition', 'Secure river vision before committing.');
  await fill('Fallback plan', 'Trade for the opposite objective.');
  const top = book.getByLabel('Top', { exact: true });
  const openTop = async () => {
    await top.click();
    await expect(book.locator('.book-options')).toContainText('Top pro meta');
  };
  await audit('editor', '.playbook', openTop);
  await openTop();
  await book.locator('.role-picker-option').first().click();
  await expect(top).toHaveValue('Ornn');
  await button('Clear Top').click();
  await expect(top).toHaveValue('');
  await openTop();
  await book.locator('.role-picker-option').first().click();
  await fill('Jungle', 'Wuk');
  await book.locator('.book-options .role-picker-option').first().click();
  await expect(book.getByLabel('Jungle', { exact: true })).toHaveValue('MonkeyKing');
  await fill('Jungle', 'Wukong');
  await expect(book.locator('.role-picker-field img')).toHaveCount(2);
  await button('Create blueprint').click();
  await expect(book.locator('article')).toContainText('River priority');
  await expect(book.locator('.book-slots img')).toHaveCount(2);
  await expect(book.locator('.book-slots')).toContainText('Wukong');
  await audit('playbook', '.playbook');
  await button('Open in Draft Forge').click();
  await expect(page.getByTestId('forge-handoff-banner')).toContainText('Playbook · River priority');
  await expect(button('Remove Ornn')).toBeVisible();
  await expect(button('Remove MonkeyKing')).toBeVisible();
  await expect(button('Target Middle')).toBeVisible();
  await expect(forge.locator('.forge-filters summary')).toContainText('27.01');
  await expect(forge).toContainText('2 / 2 profiles');
  await button('Playbook').click();
  await button('Build visually in Draft Forge').click();
  await expect(button('Remove MonkeyKing')).toBeVisible();
  console.log('PASS saved portraits, typed display name to Riot ID, Playbook to Forge with patch and next role');
  assert.deepEqual(errors, []);
  assert.deepEqual(offOrigin, []);
  const report = { browser: browser.version(), layouts, errors, offOrigin };
  await writeFile(path.join(artifacts, 'matrix.json'), JSON.stringify(report, null, 2) + '\n');
  console.log(JSON.stringify({ browser: report.browser, layouts: layouts.length,
    maxOverflow: Math.max(...layouts.map(r => r.overflow)), minContrast: Math.min(...layouts.map(r => r.contrast)),
    errors, offOrigin }));
} finally {
  await browser?.close();
  server.kill('SIGINT');
  await stopped;
  await rm(directory, { recursive: true, force: true });
}
