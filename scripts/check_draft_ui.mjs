/** Exercise draft previews against the real synthetic workspace and the read-only catalog against fictional responses. */
import { checkStartup } from './browser_theme.mjs';

export async function runDraftChecks({ page, expect, assert, snapshot, capture, checks, base }) {
  const grid = page.getByRole('group', { name: 'Draft champions', exact: true });
  const inspector = page.getByRole('region', { name: 'Candidate preview', exact: true });
  const search = page.getByRole('searchbox', { name: 'Search draft champions' });
  const confirm = inspector.getByRole('button', { name: 'Confirm ban', exact: true });
  const initial = await snapshot();
  await expect(grid.getByRole('button')).toHaveCount(16);
  await page.getByRole('button', { name: 'Next page', exact: true }).click();
  await expect(grid.getByRole('button').first()).toContainText('Champion 17');
  await search.fill('no fixture champion matches');
  await expect(page.getByText('No champions match these filters.')).toBeVisible();
  await search.fill('C01');
  await expect(grid.getByRole('button')).toHaveCount(1);
  await search.fill('');
  let releaseFirst;
  const held = new Promise(resolve => { releaseFirst = resolve; });
  let firstResponseHeld = false;
  let firstResponseReleased = false;
  let temporaryFailure = true;
  await page.route('**/v1/drafts/validate', async route => {
    const { action } = route.request().postDataJSON();
    if (action.champion_id === 'C01' && !firstResponseHeld) {
      const response = await route.fetch();
      assert.equal(response.status(), 200);
      firstResponseHeld = true;
      await held;
      await route.fulfill({ response });
      firstResponseReleased = true;
      return;
    }
    if (action.champion_id === 'C02' && temporaryFailure) {
      temporaryFailure = false;
      return route.fulfill({ status: 503, json: { error: { message: 'Validation unavailable for this check.' } } });
    }
    return route.continue();
  });
  await grid.getByRole('button').first().click();
  await expect.poll(() => firstResponseHeld).toBe(true);
  await expect(confirm).toBeDisabled();
  await grid.getByRole('button').first().focus();
  await page.keyboard.press('ArrowRight');
  await expect(grid.getByRole('button').nth(1)).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(inspector).toContainText('Champion 02');
  await expect(inspector).toContainText('Validation unavailable for this check.');
  releaseFirst();
  await expect.poll(() => firstResponseReleased).toBe(true);
  await expect(inspector).toContainText('Validation unavailable for this check.');
  await expect(confirm).toBeDisabled();
  await inspector.getByRole('button', { name: 'Retry validation' }).click();
  await expect(confirm).toBeEnabled();
  await page.unroute('**/v1/drafts/validate');
  checks.push('Read-only server validation, pending confirmation, stale response rejection and retry');
  assert.equal((await snapshot()).draft.draft_version, initial.draft.draft_version);
  let writes = 0;
  const countConfirm = req => {
    if (req.method() === 'POST' && new URL(req.url()).pathname.endsWith('/actions')) writes++;
  };
  page.on('request', countConfirm);
  // Both activations reach the handler before React can paint a disabled control.
  await confirm.evaluate(button => { button.click(); button.click(); });
  await page.waitForLoadState('networkidle');
  page.off('request', countConfirm);
  assert.equal(writes, 1, 'Rapid confirmation must send a single draft action');
  await expect(page.getByRole('region', { name: 'Blue rail' })).toContainText('Champion 02');
  const confirmed = await snapshot();
  assert.equal(confirmed.draft.actions.length, 1);
  assert.equal(confirmed.draft.actions[0].champion_id, 'C02');
  await page.getByRole('button', { name: 'Unavailable', exact: true }).click();
  await expect(grid.getByRole('button')).toHaveCount(1);
  await grid.getByRole('button').click();
  await expect(inspector).toContainText('Banned on this map');
  await expect(confirm).toBeDisabled();
  await capture('draft-blocked-desktop.png');
  await page.getByRole('button', { name: 'Available', exact: true }).click();
  await expect(grid).not.toContainText('Champion 02');
  checks.push('Real draft search, paging, keyboard preview, server-confirmed ban and inspectable exclusion');

  await grid.getByRole('button').first().click();
  await expect(confirm).toBeEnabled();
  const evidence = page.getByRole('button', { name: 'Evidence', exact: true });
  await evidence.focus();
  await page.keyboard.press('Enter');
  await expect(evidence).toHaveAttribute('aria-expanded', 'true');
  const panel = page.locator('#' + await evidence.getAttribute('aria-controls'));
  await expect(panel.getByRole('heading', { name: 'Reproducible context' })).toBeVisible();
  await expect(evidence).toBeFocused();
  await page.keyboard.press('Space');
  await expect(evidence).toHaveAttribute('aria-expanded', 'false');
  await expect(panel).toBeHidden();
  await expect(evidence).toBeFocused();
  for (let tabs = 0; tabs < 48 && !await confirm.evaluate(el => el === document.activeElement); tabs++) {
    await page.keyboard.press('Tab');
  }
  await expect(confirm).toBeFocused();
  checks.push('One request from rapid confirmation; inline Evidence opens and closes by keyboard, then Tab reaches Confirm');
  const next = confirmed.draft.next_action;
  const response = await fetch(`${base}/v1/drafts/${confirmed.draft.draft_id}/actions`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      schema_version: '1.0', workspace_id: confirmed.workspace_id, context_ref: confirmed.context_ref,
      expected_state_version: confirmed.context.state_version, expected_draft_version: confirmed.draft.draft_version,
      idempotency_key: crypto.randomUUID(), action: { ...next, champion_id: 'C03' },
    }),
  });
  assert.equal(response.status, 200);
  await confirm.click();
  await expect(page.getByRole('alert')).toContainText('This workspace changed');
  await expect(confirm).toBeDisabled();
  assert.equal((await snapshot()).draft.actions.length, 2);
  await page.getByRole('alert').getByRole('button', { name: 'Refresh', exact: true }).click();
  await expect(page.getByRole('alert')).toHaveCount(0);
  await expect(confirm).toBeDisabled();
  await expect(page.getByRole('region', { name: 'Red rail' })).toContainText('Champion 03');
  checks.push('Server refused a stale commit. Refresh advanced the rails and cleared the preview');

  const catalogPath = '/v1/catalog/champions';
  const imagePath = '/v1/catalog/images/1.2.3/en_US/Fictional.png';
  let catalogReads = 0;
  let imageReads = 0;
  await page.route(`**${catalogPath}`, async route => {
    catalogReads++;
    if (catalogReads === 1) return route.fulfill({ status: 503, body: '{}' });
    await route.fulfill({ json: {
      scope: 'current', status: 'stale', version: '1.2.3', locale: 'en_US', checked_at: '2026-01-01T00:00:00Z',
      champions: [
        { id: 'Fictional', key: '123', name: 'Fictional catalog champion', image_url: imagePath },
        { id: 'Unsafe', key: '124', name: 'Invalid portrait path', image_url: '//images.invalid/offsite.png' },
      ],
    } });
  });
  await page.route(`**${imagePath}`, async route => {
    imageReads++;
    if (imageReads === 1) return route.fulfill({ status: 404, body: '' });
    await route.fulfill({ contentType: 'image/png', body: Buffer.from(
      'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aWeEAAAAASUVORK5CYII=', 'base64') });
  });
  const offsite = [];
  const track = request => { if (new URL(request.url()).origin !== base) offsite.push(request.url()); };
  const invalidOrigin = /^https?:\/\/images\.invalid\//;
  await page.route(invalidOrigin, route => route.abort());
  page.on('request', track);
  try {
    await page.getByRole('button', { name: 'Preparation catalog', exact: true }).click();
    const catalog = page.getByRole('region', { name: 'Preparation catalog', exact: true });
    const patchSummary = catalog.getByText('Patch 26.23 · Syndra E', { exact: true });
    const patchEndpoint = url => url.pathname === '/v1/catalog/patch-evidence';
    await page.route(patchEndpoint, route => route.fulfill({ status: 503, json: {} }), { times: 1 });
    await patchSummary.focus();
    await patchSummary.press('Enter');
    await expect(catalog.getByText(/Could not load patch evidence/)).toBeVisible();
    const patchRead = page.waitForResponse(response => patchEndpoint(new URL(response.url())) && response.status() === 200);
    await catalog.getByRole('button', { name: 'Retry patch evidence' }).press('Enter');
    await patchRead;
    await expect(catalog).toContainText('Rank-one base cooldown · 15 s → 17 s');
    await expect(catalog).toContainText('Tournament and stage applicability unknown');
    await expect(catalog).toContainText('Second cast at 16 s');
    await checkStartup(page, 'dark');
    await patchSummary.scrollIntoViewIfNeeded();
    await capture('patch-reference-desktop.png', false, false);
    const viewport = page.viewportSize();
    await page.setViewportSize({ width: 360, height: 860 });
    await checkStartup(page, 'stale');
    await patchSummary.evaluate(el => el.scrollIntoView({ block: 'start' }));
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    await capture('patch-reference-mobile.png', false, false);
    await checkStartup(page, 'dark');
    await page.setViewportSize(viewport);
    await patchSummary.press('Enter');
    await expect(catalog.getByRole('alert')).toBeVisible();
    await catalog.getByRole('button', { name: 'Retry catalog', exact: true }).click();
    await expect(catalog).toContainText('1.2.3');
    await expect(catalog).toContainText('Stale');
    await expect(catalog).toContainText('Fictional catalog champion');
    await expect(catalog.getByRole('button', { name: /confirm (pick|ban)/i })).toHaveCount(0);
    await expect(catalog.getByText('Portrait unavailable', { exact: true }).first()).toBeVisible();
    await expect.poll(() => imageReads).toBe(1);
    await capture('catalog-missing-art-fictional.png');
    await catalog.getByRole('button', { name: 'Reload local catalog', exact: true }).click();
    await expect.poll(() => imageReads).toBe(2);
    await expect(catalog.locator('img').first()).toBeVisible();
    assert.deepEqual(offsite, []);
    assert.equal((await snapshot()).draft.actions.length, 2);
    await page.getByRole('button', { name: 'Draft pool', exact: true }).click();
    checks.push('Public patch receipt and fictional 16-second recast remain readable offline without assigning a competition patch');
    checks.push('Read-only preparation catalog, stale cache, local retry, missing art and rejected external portrait');
  } finally {
    page.off('request', track);
    await page.unroute(invalidOrigin);
    await page.unroute(`**${catalogPath}`);
    await page.unroute(`**${imagePath}`);
  }
}
