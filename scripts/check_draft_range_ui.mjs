/** Playwright and Visual QA checks for the Stage 3 Shadow Draft-Range (M02_L2_cond) & 5! Flex panel. */
import assert from 'node:assert/strict';
import path from 'node:path';

export async function checkDraftRangeUi({ browser, base, expect, artifacts, checks }) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  try {
    const page = await context.newPage();
    const scriptErrors = [];
    page.on('pageerror', error => scriptErrors.push(error.message));

    await page.goto(base, { waitUntil: 'networkidle' });
    await page.getByRole('button', { name: 'Create synthetic series', exact: true }).click();
    await expect(page.getByRole('button', { name: 'Fill legal fixture draft', exact: true })).toBeVisible();
    const workspaceId = await page.evaluate(() => localStorage.getItem('rift-oracle.workspace.v1'));
    assert.ok(workspaceId);

    async function snapshot() {
      const response = await fetch(`${base}/v1/workspaces/${workspaceId}/snapshot`);
      assert.equal(response.status, 200);
      return response.json();
    }

    const panel = page.getByTestId('draft-range-panel');
    await expect(panel).toBeVisible();
    await expect(panel.getByTestId('dr-admission-badge')).toContainText('Shadow · Model Not Admitted');
    await expect(panel.getByTestId('dr-pool-basis-pill')).toContainText('PATCH_POOL_MINUS_FEARLESS · Disablements unverified');
    await expect(panel.getByTestId('dr-source-pill')).toContainText('SYNTHETIC FIXTURE');
    await expect(panel.getByTestId('dr-m01-abstention')).toContainText('Map Win Forecast: Unavailable (MODEL_NOT_ADMITTED)');
    await expect(panel.getByTestId('dr-m01-abstention')).toContainText('KR_GRID_03_AWAITING_SEALED_HOLDOUT');
    await expect(panel.getByTestId('dr-m01-abstention')).toContainText('Estimate: null');
    await expect(panel.getByTestId('dr-flex-strip')).toContainText('Unassigned mass');

    const initialSnap = await snapshot();
    const initialPool = initialSnap.draft.pool.filter(c => c.available).length;
    assert.ok(initialPool >= 20);

    // Verify Top 5 default + explicit Other mass, then toggle Top 10 and back.
    const candidatesList = panel.getByTestId('dr-candidates-list');
    await expect(candidatesList.locator('button.dr-candidate')).toHaveCount(5);
    await expect(panel.getByTestId('dr-other-mass')).toContainText(`Other (${initialPool - 5} remaining legal champions)`);

    const top10Btn = panel.getByRole('button', { name: 'Top 10', exact: true });
    await top10Btn.focus();
    assert.equal(await page.evaluate(() => document.activeElement?.textContent?.trim()), 'Top 10');
    await top10Btn.click();
    await expect(candidatesList.locator('button.dr-candidate')).toHaveCount(10);
    await expect(panel.getByTestId('dr-other-mass')).toContainText(`Other (${initialPool - 10} remaining legal champions)`);
    await panel.getByRole('button', { name: 'Top 5', exact: true }).click();
    await expect(candidatesList.locator('button.dr-candidate')).toHaveCount(5);

    // Coach authority invariant: clicking a shadow candidate ONLY previews it — NEVER auto-picks or auto-locks!
    const firstCand = candidatesList.locator('button.dr-candidate').first();
    const firstChampId = await firstCand.getAttribute('data-champion-id');
    assert.ok(firstChampId);
    await firstCand.click();

    const inspector = page.getByRole('region', { name: 'Candidate preview' });
    await expect(inspector).toContainText(firstChampId);
    const confirmBan = page.getByRole('button', { name: 'Confirm ban', exact: true });
    await expect(confirmBan).toBeEnabled();

    const beforeConfirm = await snapshot();
    assert.equal(beforeConfirm.draft.draft_version, 0);
    assert.equal(beforeConfirm.draft.actions.length, 0);

    // Explicitly confirm the ban and verify DraftRangePanel auto-refreshes to Turn 2 with Legal pool = initialPool - 1.
    await confirmBan.click();
    await expect(panel).toContainText('Turn 2');
    const controlsMeta = panel.locator('.dr-meta').first();
    await expect(controlsMeta).toContainText(`Legal pool ${initialPool - 1}`);
    await expect(controlsMeta).toContainText('Mass check');
    await expect(panel.locator('.dr-head')).not.toContainText('M02_L2_cond');
    await expect(panel.locator('.dr-head')).not.toContainText('|C_i|');
    await expect(controlsMeta).not.toContainText('|C_i|');
    await expect(controlsMeta).not.toContainText('Σp');

    // F11: Exact technical model/formula identifiers stay inside the provenance drawer.
    const provenanceDetails = panel.getByTestId('dr-provenance-details');
    await provenanceDetails.locator('summary').click();
    await expect(provenanceDetails).toContainText('M02_L2_cond');
    await expect(provenanceDetails).toContainText('|C_i|');
    await expect(provenanceDetails).toContainText('Σp');
    await provenanceDetails.locator('summary').click();

    await expect(candidatesList.locator(`button[data-champion-id="${firstChampId}"]`)).toHaveCount(0);

    // Capture Visual QA screenshots at desktop light (1440px), desktop dark (1440px), 200% zoom (720px), mobile (360px).
    await page.evaluate(() => {
      if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
      window.scrollTo(0, 0);
    });
    await page.screenshot({ path: path.join(artifacts, 'draft-range-desktop-light.png'), fullPage: true });
    let overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    assert.ok(overflow <= 1, `Expected <= 1px horizontal overflow at 1440px light, got ${overflow}px`);

    await page.getByRole('button', { name: 'Dark theme', exact: true }).click();
    await expect.poll(() => page.evaluate(() => document.documentElement.dataset.theme)).toBe('dark');
    await page.evaluate(() => {
      if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
      window.scrollTo(0, 0);
    });
    await page.screenshot({ path: path.join(artifacts, 'draft-range-desktop-dark.png'), fullPage: true });
    await page.getByRole('button', { name: 'Dark theme', exact: true }).click();
    await expect.poll(() => page.evaluate(() => document.documentElement.dataset.theme)).toBe('light');

    await page.setViewportSize({ width: 720, height: 500 });
    await page.evaluate(() => {
      if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
      window.scrollTo(0, 0);
    });
    overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    assert.ok(overflow <= 1, `Expected <= 1px horizontal overflow at 720px (200% zoom), got ${overflow}px`);
    await page.screenshot({ path: path.join(artifacts, 'draft-range-zoom-720.png'), fullPage: true });

    await page.setViewportSize({ width: 360, height: 800 });
    await page.evaluate(() => {
      if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
      window.scrollTo(0, 0);
    });
    overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    assert.ok(overflow <= 1, `Expected <= 1px horizontal overflow at 360px mobile, got ${overflow}px`);
    await page.screenshot({ path: path.join(artifacts, 'draft-range-mobile-light.png'), fullPage: true });

    // Restore desktop viewport, complete Map 1 -> advance to Map 2, verify Fearless depletion updates |C_i| and candidates!
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.getByRole('button', { name: 'Fill legal fixture draft', exact: true }).click();
    await expect(page.getByRole('button', { name: 'Lock draft', exact: true })).toBeVisible({ timeout: 20000 });
    // After 10 picks are filled on Map 1, 5! Flex strip shows confirmed picks and updated unassigned mass.
    await expect(panel.getByTestId('dr-flex-strip')).toContainText('Entropy');

    await page.getByRole('button', { name: 'Lock draft', exact: true }).click();
    await page.getByRole('button', { name: 'Review full plan first', exact: true }).click();
    await expect(page.getByRole('button', { name: 'Activate plan', exact: true })).toBeVisible();
    await page.getByRole('button', { name: 'Activate plan', exact: true }).click();
    await expect(page.getByRole('button', { name: 'Seek to 20:01', exact: true })).toBeVisible();
    await page.getByRole('button', { name: 'Seek to 20:01', exact: true }).click();
    await expect(page.getByRole('button', { name: 'Confirm result & review', exact: true })).toBeVisible();
    await page.getByRole('button', { name: 'Confirm result & review', exact: true }).click();
    await expect(page.getByRole('button', { name: 'Prepare map 2', exact: true })).toBeVisible();
    await page.getByRole('button', { name: 'Prepare map 2', exact: true }).click();

    await expect(panel).toBeVisible();
    await expect(panel).toContainText('Map 2');
    await expect(panel).toContainText(`Legal pool ${initialPool - 10}`);

    const map2Snap = await snapshot();
    const map1Picks = new Set(
      Object.values(map2Snap.series.completed_maps[0].picks).flat(),
    );
    assert.equal(map1Picks.size, 10);
    const map2CandidateIds = await candidatesList.locator('button.dr-candidate').evaluateAll(
      els => els.map(el => el.getAttribute('data-champion-id')),
    );
    assert.equal(map2CandidateIds.length, 5);
    for (const cid of map2CandidateIds) {
      assert.ok(!map1Picks.has(cid), `Fearless violation: Map 1 pick ${cid} appeared in Map 2 shadow candidates`);
    }

    // F7: A failed /draft-range refresh on turn transition must clear prior-turn candidates (never clickable)
    // and display an explicit stale/unavailable notice until a fresh refresh succeeds.
    await page.route('**/draft-range*', route => route.fulfill({
      status: 500,
      contentType: 'application/json',
      body: JSON.stringify({ error: { code: 'TEST_INJECTED_FAILURE', message: 'Injected draft-range refresh error' } }),
    }));
    await candidatesList.locator('button.dr-candidate').first().click();
    await page.getByRole('button', { name: 'Confirm ban', exact: true }).click();
    await expect(panel.getByTestId('dr-unavailable-alert')).toBeVisible();
    await expect(candidatesList.locator('button.dr-candidate')).toHaveCount(0);

    await page.unroute('**/draft-range*');
    await panel.getByRole('button', { name: 'Refresh', exact: true }).click();
    await expect(panel).toContainText('Turn 2');
    await expect(panel).toContainText(`Legal pool ${initialPool - 11}`);
    await expect(candidatesList.locator('button.dr-candidate')).toHaveCount(5);

    assert.deepEqual(scriptErrors, []);
    checks.push('Stage 3 Shadow Draft Range & 5! Flex UI: click-to-preview only, Fearless Map 2 depletion, M01 abstention, F7 stale-turn guard, F11 plain headers, dark/light/mobile/zoom Visual QA');
  } finally {
    await context.close();
  }
}
