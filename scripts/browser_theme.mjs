// SPDX-License-Identifier: AGPL-3.0-only
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { minimumTextContrast } from './browser_text_contrast.mjs';

const { expect } = createRequire(new URL('../frontend/package.json', import.meta.url))('@playwright/test');
const checked = new WeakMap();

async function checkSurface(page) {
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await expect(page.locator('.theme-toggle, [aria-label="Dark theme"], #theme')).toHaveCount(0);
  const image = await page.evaluate(() => getComputedStyle(document.body, '::before').backgroundImage);
  assert.match(image, /^radial-gradient\(/);
  assert.equal(image.match(/gradient\(/g).length, 1);
  assert.deepEqual(await page.locator('.kr-canvas-dotgrid').evaluateAll(nodes =>
    nodes.filter(el => getComputedStyle(el).backgroundImage !== 'none').map(el => el.className)), []);
}

// Public and observer routes do not load the lazy win-rate component. Exercise
// its actual inks on both of their surfaces without altering the working tab.
async function checkInks(page) {
  const css = await readFile(new URL('../frontend/src/win-rate.css', import.meta.url), 'utf8');
  const bands = ['low', 'below', 'even', 'above', 'high'];
  await page.evaluate(({ bands, css }) => {
    const sheet = new CSSStyleSheet();
    sheet.replaceSync(css);
    document.adoptedStyleSheets.push(sheet);
    for (const surface of ['kr-surface-z0', 'kr-card-z1']) {
      const row = document.createElement('div');
      row.className = surface;
      row.dataset.inkProbe = '';
      for (const band of bands) {
        const sample = document.createElement('span');
        sample.textContent = band;
        sample.className = 'matchups-rate';
        sample.dataset.band = band;
        row.append(sample);
      }
      document.body.append(row);
    }
  }, { bands, css });
  for (const surface of ['kr-surface-z0', 'kr-card-z1']) {
    const inks = new Set();
    for (const band of bands) {
      const [ratio,,, color] = await page.evaluate(minimumTextContrast, `.${surface}[data-ink-probe] [data-band="${band}"]`);
      assert.ok(ratio >= 4.5, `${surface} ${band} contrast ${ratio}`);
      inks.add(color);
    }
    assert.equal(inks.size, 5);
  }
}

// Use a fresh session for each startup so unsaved scenarios, modal state,
// credentials and the original tab's keyboard focus stay untouched.
export async function checkStartup(page, profile = 'dark') {
  const browser = page.context().browser();
  const url = new URL(page.url());
  const target = new URL(url.pathname, url.origin);
  const observer = url.searchParams.get('workspace');
  if (['retrospective', 'timed-replay', 'delayed-analysis'].includes(observer)) target.searchParams.set('workspace', observer);
  const stale = profile === 'stale';
  await page.emulateMedia({ colorScheme: stale ? 'light' : 'dark' });
  await checkSurface(page);
  const key = target.href + '#' + profile;
  if (!checked.has(browser)) checked.set(browser, new Set());
  if (checked.get(browser).has(key)) return;
  const probe = await browser.newPage({
    colorScheme: stale ? 'light' : 'dark',
    ignoreHTTPSErrors: ['127.0.0.1', 'localhost'].includes(url.hostname),
  });
  try {
    await probe.addInitScript(stale => {
      if (stale) localStorage.setItem('rift-oracle.theme.v1', 'light');
      window.startupColors = [];
      const sample = () => {
        if (document.documentElement) window.startupColors.push(document.documentElement.dataset.theme);
      };
      new MutationObserver(sample).observe(document, { childList: true, subtree: true, attributeFilter: ['data-theme'] });
      requestAnimationFrame(sample);
    }, stale);
    await probe.goto(target.href);
    await checkSurface(probe);
    const colors = await probe.evaluate(() => window.startupColors);
    assert.ok(colors.length && colors.every(value => value === 'dark'), JSON.stringify(colors));
    assert.equal(await probe.evaluate(() => localStorage.getItem('rift-oracle.theme.v1')), null);
    await checkInks(probe);
    checked.get(browser).add(key);
    console.log('PASS Sapphire startup', target.pathname, profile, '5 inks on Z0/Z1');
  } finally {
    await probe.close();
  }
}
