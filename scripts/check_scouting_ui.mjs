/** Playwright and Visual QA checks for the Stage 2 Opponent Scouting panel. */
import assert from 'node:assert/strict';
import path from 'node:path';

export async function checkScoutingUi({ browser, base, expect, artifacts, checks }) {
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

    await page.getByRole('button', { name: 'Meta & Intel', exact: true }).click();
    // Only the first catalog item has art. Keep the name for missing or unknown portraits.
    const imagePath = '/v1/catalog/images/1.2.3/en_US/Fictional.png';
    await page.route('**/v1/catalog/champions', route => route.fulfill({ json: { champions: [
      { id: 'C01', key: '1001', name: 'Champion 01', image_url: imagePath },
      { id: 'C02', key: '1002', name: 'Champion 02', image_url: '/v1/catalog/images/1.2.3/en_US/Missing.png' },
    ] } }));
    await page.route('**' + imagePath, route => route.fulfill({ contentType: 'image/png', body: Buffer.from(
      'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aWeEAAAAASUVORK5CYII=', 'base64') }));
    await page.route('**/v1/catalog/images/1.2.3/en_US/Missing.png', route => route.fulfill({ status: 404, body: '' }));
    await page.getByRole('button', { name: 'Opponent scouting', exact: true }).click();
    const panel = page.getByRole('region', { name: 'Opponent scouting' });
    await expect(panel).toBeVisible();
    await expect(panel).toContainText('SYNTHETIC FIXTURE');
    await expect(panel).toContainText('MODEL_NOT_ADMITTED');
    await expect(panel).toContainText('OBSERVED_OBJECTIVE');
    await expect(panel).toContainText('OBSERVER_SPATIAL_PROXY');
    await expect(panel).toContainText('TEAM_VISION_UNKNOWN');

    // Switch to Ember Five at 2026-11-27 cutoff (excludes future embargoed series syn-ser-08-future).
    const opponentSelect = panel.getByLabel('Opponent');
    const dateInput = panel.getByLabel('As-of cutoff (UTC date)');
    const patchSelect = panel.getByLabel('Patch filter');

    // F4/F5: Opponent selector counts are scoped to active as_of (T00:00:00Z), never exposing future series.
    const emberOption = opponentSelect.locator('option[value="team-ember"]');
    await expect(emberOption).toContainText('(6 maps)');
    await expect(emberOption).not.toContainText('(7 maps)');

    await opponentSelect.selectOption('team-ember');
    await dateInput.fill('2026-11-26');
    await expect(emberOption).toContainText('(5 maps)');
    await expect(panel).toContainText('Eligible: 5 series · 5 maps');

    await dateInput.fill('2026-11-27');
    await expect(emberOption).toContainText('(6 maps)');
    await expect(panel).toContainText('Eligible: 6 series · 6 maps');
    await expect(panel).not.toContainText(/\b(?:n|unk)\s*=|P\(Grubs/);
    await expect(panel.locator('.scouting-rate').first()).toContainText('5 of 6 maps');
    await expect(panel.locator('.scouting-rate .matchups-rate')).toHaveCount(0);
    await expect(panel).toContainText('Joint observed: Both 1 · FD only 3 · Grubs only 1 · Neither 0');
    await expect(panel).not.toContainText('SPARSE SUPPORT');

    const pools = panel.locator('.scouting-roles');
    const portrait = pools.getByRole('img', { name: 'Champion 01', exact: true });
    // Portraits load lazily, including the failed image used to check the text fallback.
    await pools.evaluate(el => el.scrollIntoView({ block: 'center', behavior: 'instant' }));
    await expect.poll(() => portrait.locator('img').evaluate(img => img.naturalWidth)).toBeGreaterThan(0);
    await expect(pools.getByText('Champion 02', { exact: true })).toBeVisible();
    await expect(pools.getByText('C04', { exact: true })).toBeVisible();
    const hint = page.getByRole('tooltip');
    await portrait.hover();
    await expect(hint).toHaveText('Champion 01');
    await page.mouse.move(0, 0);
    await expect(hint).toHaveCount(0);
    await portrait.focus();
    await expect(hint).toHaveText('Champion 01');
    await page.keyboard.press('Escape');
    await expect(hint).toHaveCount(0);
    await expect(panel.locator('.scout-counts-ban').first()).toBeVisible();

    // Expand traceable episodes and verify no future embargoed series leaked.
    const episodesDetails = panel.locator('details', { hasText: 'Traceable episodes' });
    await episodesDetails.locator('summary').click();
    await expect(episodesDetails).toContainText('syn-ser-06');
    await expect(episodesDetails).not.toContainText('syn-ser-08-future');

    // Switch to Aurora and confirm sparse support badge appears (n = 2 < 5).
    await opponentSelect.selectOption('team-aurora');
    await expect(panel).toContainText('SPARSE SUPPORT');
    await expect(panel).toContainText('Eligible: 2 series · 2 maps');
    const attach = panel.getByRole('button', { name: 'Attach to plan assumption', exact: true }).first();
    await expect(panel).toContainText('Comparison only.');
    await expect(attach).toBeDisabled();

    // A genuine future profile can be inspected but cannot enter the active series.
    await opponentSelect.selectOption('team-ember');
    await dateInput.fill('2026-12-02');
    await expect(panel).toContainText('Eligible: 7 series · 7 maps');
    await expect(panel).toContainText('Comparison only.');
    await expect(attach).toBeDisabled();
    assert.deepEqual((await snapshot()).attached_scouting_findings, []);
    await dateInput.fill('2026-11-27');
    const effect = panel.getByLabel('Decision effect').first();
    await expect(effect).toBeEnabled();
    await expect(effect).toHaveValue('');
    await expect(attach).toBeDisabled();
    await effect.selectOption('CONFIRMS');
    await expect(attach).toBeEnabled();

    // Switch back to Ember, verify patch filter narrows cohort cleanly, then reset.
    await opponentSelect.selectOption('team-ember');
    await expect(panel).toContainText('Eligible: 6 series · 6 maps');
    await patchSelect.selectOption('26.22');
    await expect(panel).toContainText('Matched patches: 26.22');
    await patchSelect.selectOption('');
    await expect(panel).toContainText('Eligible: 6 series · 6 maps');

    // Attach a dated scouting finding to a plan assumption and verify coach authority (never auto-activates).
    const firstFinding = panel.locator('article.scouting-finding').first();
    await firstFinding.getByLabel('Decision effect').selectOption('REOPENS');
    await firstFinding.getByLabel('Plan assumption').fill('Re-evaluate bot-river contest vs Ember Five 0-10m Dragon setup');
    await firstFinding.getByRole('button', { name: 'Attach to plan assumption', exact: true }).click();
    await expect(panel.getByRole('region', { name: 'Attached scouting findings' })).toBeVisible();
    await expect(panel).toContainText('Reopens · Re-evaluate bot-river contest vs Ember Five 0-10m Dragon setup');

    const afterAttach = await snapshot();
    assert.equal(afterAttach.stage, 'DRAFT');
    assert.equal(afterAttach.context.plan_id, null);
    assert.equal(afterAttach.attached_scouting_findings.length, 1);
    assert.equal(afterAttach.attached_scouting_findings[0].decision_effect, 'REOPENS');

    const roleIcons = panel.locator('.scouting-role-tag svg');
    await expect(roleIcons.first()).toBeVisible();
    const roleColors = () => roleIcons.evaluateAll(nodes =>
      nodes.every(icon => getComputedStyle(icon).color === getComputedStyle(icon.closest('.scouting-role-tag')).color));
    assert.ok(await roleColors(), 'Light role icons retain the tag color');

    // Capture light desktop screenshot and verify zero horizontal overflow.
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({ path: path.join(artifacts, 'scouting-desktop-light.png'), fullPage: true });
    let overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    assert.ok(overflow <= 1, `Expected <= 1px horizontal overflow at 1440px light, got ${overflow}px`);

    // Toggle dark theme and capture dark desktop screenshot.
    await page.getByRole('button', { name: 'Dark theme', exact: true }).click();
    await expect.poll(() => page.evaluate(() => document.documentElement.dataset.theme)).toBe('dark');
    await page.evaluate(() => window.scrollTo(0, 0));
    assert.ok(await roleIcons.evaluateAll(icons =>
      icons.every(icon => getComputedStyle(icon).color === getComputedStyle(document.documentElement).color)),
      'All dark scouting role icons use the primary text color');
    await page.screenshot({ path: path.join(artifacts, 'scouting-desktop-dark.png'), fullPage: true });

    // Toggle back to light, verify strategy plan displays attached scouting assumption.
    await page.getByRole('button', { name: 'Dark theme', exact: true }).click();
    await panel.getByRole('button', { name: 'Review in strategy plan', exact: true }).click();
    const strategyAttached = page.getByRole('region', { name: 'Attached scouting assumptions' });
    await expect(strategyAttached).toBeVisible();
    await expect(strategyAttached).toContainText('REOPENS · Re-evaluate bot-river contest vs Ember Five 0-10m Dragon setup');

    // Reload page and confirm persistence, then test mobile 360px & 200%-zoom 720px layout + keyboard focus.
    await page.reload({ waitUntil: 'networkidle' });
    await page.getByRole('button', { name: 'Meta & Intel', exact: true }).click();
    await page.getByRole('button', { name: 'Opponent scouting', exact: true }).click();
    await expect(panel.getByRole('region', { name: 'Attached scouting findings' })).toBeVisible();

    await opponentSelect.focus();
    const focusedLabel = await page.evaluate(() => document.activeElement?.getAttribute('aria-label'));
    assert.equal(focusedLabel, 'Opponent');

    await page.setViewportSize({ width: 720, height: 500 });
    overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    assert.ok(overflow <= 1, `Expected <= 1px horizontal overflow at 720px (200% zoom), got ${overflow}px`);

    await page.setViewportSize({ width: 360, height: 800 });
    overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    assert.ok(overflow <= 1, `Expected <= 1px horizontal overflow at 360px mobile, got ${overflow}px`);
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({ path: path.join(artifacts, 'scouting-mobile-light.png'), fullPage: true });

    assert.deepEqual(scriptErrors, []);
    checks.push('Stage 2 Opponent Scouting UI: provenance, AS_KNOWN_THEN filtering, plan attachment without auto-activation, dark/light/mobile/zoom Visual QA');
  } finally {
    await context.close();
  }
}
