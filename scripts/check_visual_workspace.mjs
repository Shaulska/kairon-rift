/** Run against a fictional workspace. Capture before navigating to any source-backed view. */
import { expectTheme } from './browser_theme.mjs';
import { minimumTextContrast } from './browser_text_contrast.mjs';

export async function checkVisualWorkspace({ page, expect, assert, snapshot, capture, checks, base, verifyCached }) {
  const grid = page.getByRole('group', { name: 'Draft champions', exact: true });
  const inspector = page.getByRole('region', { name: 'Candidate preview' });
  const theme = page.getByRole('button', { name: 'Dark theme', exact: true });
  const available = page.getByRole('button', { name: 'Available', exact: true });
  const blocked = page.getByRole('button', { name: 'Unavailable', exact: true });
  const confirm = inspector.getByRole('button', { name: /^Confirm (ban|pick)$/ });
  const client = await page.context().newCDPSession(page);
  await page.setViewportSize({ width: 1440, height: 900 });
  await available.click();
  // Produce a representative confirmed board through the production action button.
  while ((await snapshot()).draft.actions.length < 9) {
    const before = (await snapshot()).draft.draft_version;
    await grid.getByRole('button').first().click();
    await confirm.click();
    await expect.poll(async () => (await snapshot()).draft.draft_version).toBe(before + 1);
    await expect(page.locator('.dw-revision')).toContainText(String(before + 1));
  }
  await available.click();
  await grid.getByRole('button').first().click();
  await expect(confirm).toBeEnabled();
  await page.evaluate(() => document.fonts.ready);
  await client.send('DOM.enable');
  await client.send('CSS.enable');
  const { root } = await client.send('DOM.getDocument');
  const renderedFonts = {};
  for (const [selector, family] of [
    ['h1', 'Plus Jakarta Sans'],
    ['.team-name', 'Plus Jakarta Sans'],
    ['.dw-revision', 'IBM Plex Mono'],
    ['.breadcrumb span', 'Plus Jakarta Sans'],
    ['.brand-name', 'Kairon Rift Heading'],
    ['.series-score strong', 'Kairon Rift Heading'],
  ]) {
    const { nodeId } = await client.send('DOM.querySelector', { nodeId: root.nodeId, selector });
    const { fonts } = await client.send('CSS.getPlatformFontsForNode', { nodeId });
    const rendered = fonts.find(font => font.isCustomFont && (font.familyName === family || font.familyName.startsWith(family + ' ')) && font.glyphCount > 0);
    assert.ok(rendered, `Rendered font unavailable for ${selector}: ${JSON.stringify(fonts)}`);
    renderedFonts[selector] = rendered.postScriptName;
  }
  await client.detach();
  checks.push(`Chromium used local web fonts for visible glyphs: ${Object.values(renderedFonts).join(', ')}`);

  const stoneInk = 'rgb(15, 31, 53)';
  const widths = [1440, 1280, 1024, 768, 390, 360];
  const minContrast = {};
  for (const tone of ['dark', 'light']) {
    if (tone === 'light') await theme.click();
    await expectTheme(page, tone);
    const ink = tone === 'dark' ? 'rgb(248, 250, 252)' : stoneInk;
    const search = page.getByRole('button', { name: 'Command palette', exact: true });
    await expect(search.locator('.kr-search-label')).toBeVisible();
    await search.click();
    await expect(page.locator('.kr-command-palette input')).toBeFocused();
    await page.keyboard.press('Escape');
    await expect(page.getByRole('img', { name: 'Kairon Rift', exact: true }).first()).toBeVisible();
    await expect(page.locator('.brand-name').first()).toHaveText('KAIRON RIFT');
    await expect(page.locator('.brand-name').first()).toHaveCSS('color', ink);
    await expect(page).toHaveTitle(/Kairon Rift/);
    await page.evaluate(() => Promise.allSettled(document.getAnimations().map(a => a.finished)));
    const contrastSample = await page.evaluate(minimumTextContrast, 'main *, .topbar *, .sidebar *');
    assert.ok(contrastSample[0] >= 4.5, `Text contrast below 4.5 in ${tone}: ${JSON.stringify(contrastSample)}`);
    minContrast[tone] = Number(contrastSample[0].toFixed(2));
    for (const width of widths) {
      await page.setViewportSize({ width, height: width >= 768 ? 900 : 844 });
      await page.evaluate(() => window.scrollTo(0, 0));
      await expect(confirm).toBeEnabled();
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), `Draft overflows at ${width}/${tone}`);
      const title = await page.locator('h1').evaluate(el => getComputedStyle(el).color);
      assert.equal(title, ink);
      if (width === 1440) {
        for (const selector of ['.dw-board h2', '.dw-inspector h2', '.dw-inspector .dw-message', '.dw-primary']) {
          const box = await page.locator(selector).boundingBox();
          assert.ok(box && box.y >= 0 && box.y + box.height <= 900, `${selector} outside first desktop viewport (${box?.y})`);
        }
      }
      if (width === 1440 || width === 390 || width === 360) await capture(`fixture-draft-${width}-${tone}.png`, false);
    }
    await blocked.click();
    await grid.getByRole('button').first().click();
    await expect(confirm).toBeDisabled();
    await expect(inspector).toContainText(/Banned on this map|Already picked on this map/);
    const reason = inspector.locator('.dw-message');
    for (const width of [390, 360]) {
      await page.setViewportSize({ width, height: 844 });
      await page.keyboard.press('Control+Home');
      await page.evaluate(() => window.scrollTo(0, 0));
      await page.mouse.move(width / 2, 650);
      const canReadBoth = () => inspector.evaluate(el =>
        ['.dw-message', '.dw-primary'].every(selector => {
          const node = el.querySelector(selector);
          const r = node.getBoundingClientRect();
          return r.top >= 0 && r.bottom <= innerHeight && r.left >= 0 && r.right <= innerWidth
            && node.contains(document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2));
        }));
      const height = await page.evaluate(() => document.documentElement.scrollHeight);
      for (let y = 0; y < height && !await canReadBoth(); y += 280) {
        await page.mouse.wheel(0, 280);
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
      }
      assert.ok(await canReadBoth(), `Restriction and Confirm unreachable at ${width}/${tone}`);
      await expect(reason).toBeInViewport({ ratio: 1 });
      await expect(confirm).toBeInViewport({ ratio: 1 });
      const size = width === 360 ? "mobile" : String(width);
      await capture(`fixture-blocked-${size}-${tone}.png`, false, false);
    }
    await page.setViewportSize({ width: 1440, height: 900 });
    await capture(`fixture-blocked-desktop-${tone}.png`, false);
    await available.click();
    await grid.getByRole('button').first().click();
    await expect(confirm).toBeEnabled();
  }
  const savedTheme = () => page.evaluate(() => localStorage.getItem('rift-oracle.theme.v1'));
  assert.equal(await savedTheme(), 'light');
  await page.reload();
  await expectTheme(page, 'light');
  await expect(page.locator('.brand-name').first()).toHaveCSS('color', stoneInk);
  await page.emulateMedia({ forcedColors: 'active', reducedMotion: 'reduce', contrast: 'more' });
  await page.getByRole('searchbox', { name: 'Search draft champions' }).focus();
  await page.keyboard.press('Tab');
  const focus = await page.evaluate(() => {
    const el = document.activeElement;
    return { visible: el.matches(':focus-visible') && getComputedStyle(el).outlineStyle !== 'none',
      forced: matchMedia('(forced-colors: active)').matches,
      zeroMotion: /^0(?:ms|s)$/.test(getComputedStyle(document.documentElement).getPropertyValue('--ro-motion-normal').trim()) };
  });
  assert.deepEqual(focus, { visible: true, forced: true, zeroMotion: true });
  await expect(page.locator('.brand-name').first()).toBeVisible();
  await page.emulateMedia({ forcedColors: 'none', reducedMotion: 'no-preference', contrast: 'no-preference' });
  await theme.click();
  await expectTheme(page, 'dark');
  assert.equal(await savedTheme(), 'dark');
  await page.reload();
  await expectTheme(page, 'dark');
  checks.push(`Six viewport widths in both themes (min contrast light=${minContrast.light}:1, dark=${minContrast.dark}:1), v1.1 Zero-Black Sapphire and Stone Paper, first-viewport turn/choice/reason, keyboard focus, forced colors, reduced motion and persisted theme`);

  if (verifyCached) {
    const unexpected = [];
    const record = req => { if (new URL(req.url()).origin !== base) unexpected.push(new URL(req.url()).origin); };
    page.on('request', record);
    try {
      await page.getByRole('button', { name: 'Preparation catalog', exact: true }).click();
      const portraits = page.getByRole('region', { name: 'Preparation catalog' }).locator('.champ-portrait img');
      await expect(portraits.first()).toBeVisible();
      await portraits.first().scrollIntoViewIfNeeded();
      const rendered = await portraits.first().evaluate(async image => {
        await image.decode();
        return image.naturalWidth > 0 && image.naturalWidth === image.naturalHeight && new URL(image.currentSrc).origin === location.origin;
      });
      assert.ok(rendered);
      assert.deepEqual(unexpected, []);
      await page.getByRole('button', { name: 'Draft pool', exact: true }).click();
      checks.push('Separate local official-cache smoke: browser decoded a square portrait on the application origin');
    } finally {
      page.off('request', record);
    }
  }
}
