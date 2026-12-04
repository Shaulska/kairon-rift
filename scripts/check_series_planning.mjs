import assert from 'node:assert/strict';
import path from 'node:path';

async function enterIntent(page) {
  await page.getByRole('button', { name: 'Assess a series plan', exact: true }).click();
  await page.getByLabel('Series objective').fill('Preserve our second-map river setup');
  await page.getByLabel('Win condition').fill('Enter river with vision and a safe reset');
  await page.getByLabel('Map priority').fill('Confirm entry before contesting');
  await page.getByLabel('Fallback plan').fill('Trade across the map when entry closes');
  await page.getByLabel('Required pick').selectOption('C07');
  await page.getByLabel('Flexible pick').selectOption('C21');
  await page.getByLabel('Action window').selectOption('RIVER_09');
  await page.getByRole('button', { name: 'Compare legal branches' }).click();
}

async function checkFirstSelection({ browser, base, expect, artifacts, checks }) {
  for (const resolved of [true, false]) {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' });
    try {
      await page.goto(base);
      const fixture = resolved ? 'rehearsal-first-selection-bo3' : 'rehearsal-first-selection-unresolved';
      const scenario = page.getByLabel('Rehearsal scenario');
      await expect(scenario.locator(`option[value="${fixture}"]`)).toHaveCount(1);
      await scenario.selectOption(fixture);
      await page.getByRole('button', { name: 'Create synthetic series' }).click();
      const board = page.getByRole('region', { name: 'Confirmed draft' });
      if (!resolved) {
        await expect(board.getByRole('heading', { name: 'Draft priority unknown' })).toBeVisible();
        await expect(page.getByRole('button', { name: 'Fill legal fixture draft' })).toBeDisabled();
        await expect(page.getByRole('button', { name: 'Confirm action' })).toBeDisabled();
        await expect(page.getByRole('region', { name: 'Champion pool' })).toContainText('64 available');
        await page.getByRole('button', { name: 'Strategy plan' }).click();
        await expect(page.getByRole('region', { name: 'Coach plan' })).toContainText('Draft priority unknown');
        await expect(page.getByRole('button', { name: 'Compare legal branches' })).toHaveCount(0);
        await page.getByRole('button', { name: 'Choose rehearsal' }).click();
        const unknownSide = 'rehearsal-first-selection-unknown-side';
        await expect(scenario.locator(`option[value="${unknownSide}"]`)).toHaveCount(1);
        await scenario.selectOption(unknownSide);
        await page.getByRole('button', { name: 'Create synthetic series' }).click();
        await expect(board.getByRole('region', { name: 'Ember rail' })).toContainText('Map side unknown · First pick');
        await expect(board.getByRole('heading', { name: 'Ember to ban' })).toBeVisible();
        await expect(page.getByRole('button', { name: 'Fill legal fixture draft' })).toBeEnabled();
        await enterIntent(page);
        await expect(page.getByRole('region', { name: 'Legal draft branches' }).getByRole('article')).toHaveCount(2);
        continue;
      }
      const red = board.getByRole('region', { name: 'Red rail' });
      await expect(red).toContainText('Ember');
      await expect(red).toContainText('Red side · First pick');
      await expect(board.getByRole('region', { name: 'Blue rail' })).toContainText('Blue side · Second pick');
      await expect(board.getByRole('heading', { name: 'Ember to ban' })).toBeVisible();
      await board.scrollIntoViewIfNeeded();
      await board.screenshot({ path: path.join(artifacts, 'first-selection-desktop.png') });
      await page.getByRole('button', { name: 'Fill legal fixture draft' }).click();
      await page.getByRole('button', { name: 'Lock draft' }).click();
      await page.getByRole('button', { name: 'Activate plan', exact: true }).click();
      await page.getByRole('button', { name: 'Seek to 20:01' }).click();
      await page.getByRole('button', { name: 'Confirm result & review' }).click();
      await page.getByRole('button', { name: 'Prepare map 2' }).click();
      await expect(red).toContainText('Aurora');
      await expect(red).toContainText('Red side · First pick');
      await expect(board.getByRole('heading', { name: 'Aurora to ban' })).toBeVisible();
      await page.getByRole('button', { name: 'Dark theme' }).click();
      await page.setViewportSize({ width: 360, height: 860 });
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
      await board.screenshot({ path: path.join(artifacts, 'first-selection-map2-mobile.png') });
    } finally {
      await page.close();
    }
  }
  checks.push('First Selection shows Red first, carries team identities through a side swap, and blocks drafts with unknown priority');
}

async function checkPlanningLayout(page, expect, artifacts) {
  const comparison = page.getByRole('region', { name: 'Legal draft branches' });
  const disclosure = comparison.getByText('Scouting sample, filters and patch source', { exact: true });
  await disclosure.focus();
  await page.keyboard.press('Enter');
  await expect(comparison).toContainText('Known opening bans');
  assert.equal(await disclosure.evaluate(el => el.closest('details').open), true);
  assert.equal(await disclosure.evaluate(el => getComputedStyle(el).outlineStyle), 'solid');
  await page.keyboard.press('Enter');
  for (const theme of ['light', 'dark']) {
    if (theme === 'dark') await page.getByRole('button', { name: 'Dark theme' }).click();
    for (const width of [1440, 1280, 1024, 768, 360]) {
      await page.setViewportSize({ width, height: 900 });
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1), false, `Overflow at ${width} in ${theme}`);
      if (width === 1440 || width === 360) {
        await page.evaluate(() => scrollTo(0, 0));
        await page.screenshot({ path: path.join(artifacts, `coach-branches-${width}-${theme}.png`) });
      }
    }
  }
  await page.getByRole('button', { name: 'Dark theme' }).click();
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.evaluate(() => document.documentElement.style.zoom = '2');
  const zoom = await page.evaluate(() => ({ viewport: innerWidth, content: document.documentElement.scrollWidth }));
  assert.ok(zoom.content <= zoom.viewport + 1, `200% zoom: content ${zoom.content}px, viewport ${zoom.viewport}px`);
  await page.evaluate(() => document.documentElement.style.zoom = '');
}

/** Exercise normal coach writes, conditional score paths, cumulative pools and terminal review. */
export async function checkSeriesPlanning({ browser, base, expect, artifacts, checks }) {
  await checkFirstSelection({ browser, base, expect, artifacts, checks });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' });
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  try {
    await page.goto(base);
    for (const [fixture, expectedScores] of [
      ['connected-two-map-v1', [[1, 0], [2, 0]]],
      ['rehearsal-bo3-a', [[1, 0], [1, 1], [2, 1]]],
      ['rehearsal-bo5-a', [[1, 0], [1, 1], [2, 1], [2, 2], [3, 2]]],
    ]) {
      if (fixture !== 'connected-two-map-v1') await page.getByRole('button', { name: 'New synthetic series' }).click();
      await page.getByLabel('Rehearsal scenario').selectOption(fixture);
      await page.getByRole('button', { name: 'Create synthetic series' }).click();
      await enterIntent(page);
      const id = await page.evaluate(() => localStorage.getItem('rift-oracle.workspace.v1'));
      async function readWorkspace() {
        const response = await page.request.get(`${base}/v1/workspaces/${id}/snapshot`);
        assert.equal(response.status(), 200);
        return response.json();
      }
      for (let index = 0; index < expectedScores.length; index++) {
        const game = index + 1;
        const assessment = page.getByRole('region', { name: 'Legal draft branches' });
        const branches = assessment.getByRole('article');
        if (index > 0) await page.getByRole('button', { name: 'Review assessed branches' }).click();
        await expect(branches).toHaveCount(2);
        const prior = await readWorkspace();
        assert.equal(prior.draft.actions.length, 0);
        assert.equal(prior.assessment.game_no, game);
        assert.equal(prior.series.completed_maps.length, index);
        const paths = page.getByRole('region', { name: 'Hypothetical series paths' });
        await expect(paths.getByRole('article')).toHaveCount(2);
        await expect(paths).toContainText('Role feasibility is unknown');
        await expect(page.getByRole('region', { name: 'Fictional observed cohorts' })).toContainText(prior.later_map_meta.ruleset_id);
        if (game === 1 && fixture === 'rehearsal-bo5-a') {
          await checkPlanningLayout(page, expect, artifacts);
          const route = paths.getByRole('article').first();
          const lastMap = route.getByRole('listitem').filter({ has: page.getByText('Map 5', { exact: true }) });
          await lastMap.getByText('Reach conditions, picks and pools').click();
          await expect(lastMap).toContainText('Reachable starting scores · 2–2');
          await expect(lastMap.getByText(/Available before draft/)).toHaveCount(2);
          assert.deepEqual(await readWorkspace(), prior);
          await page.getByRole('heading', { name: 'Reserve a later-map fallback' }).scrollIntoViewIfNeeded();
          await page.screenshot({ path: path.join(artifacts, 'series-conditional-bo5.png') });
        }
        const selectPrimary = game === 1 && fixture === 'rehearsal-bo3-a';
        await branches.nth(selectPrimary ? 0 : 1).getByRole('button', { name: 'Use this draft' }).click();
        await expect(page.getByText('Proposed plan awaits activation.')).toBeVisible();
        const proposed = await readWorkspace();
        assert.equal(proposed.context.plan_id, null);
        assert.equal(proposed.plan.lifecycle, 'PROPOSED');
        assert.equal(proposed.assessment.selected_branch_id, selectPrimary ? 'primary' : 'substitute');
        assert.equal(proposed.series_projection, null);
        if (game === 1 && fixture === 'connected-two-map-v1')
          await page.screenshot({ path: path.join(artifacts, 'coach-proposed-plan.png') });
        await page.getByRole('button', { name: 'Activate plan', exact: true }).click();
        await expect(page.getByRole('button', { name: 'Next checkpoint' })).toBeVisible();
        if (game === 1 && (selectPrimary || fixture === 'connected-two-map-v1')) {
          await page.getByRole('button', { name: 'Seek to 09:00' }).click();
          if (selectPrimary) {
            await expect(page.getByRole('button', { name: 'Accept option' })).toHaveCount(0);
            await page.getByRole('button', { name: 'Seek to 09:30' }).click();
          }
          await expect(page.getByRole('button', { name: 'Accept option' })).toBeVisible();
          await page.getByRole('button', { name: 'Seek to 11:00' }).click();
          await expect(page.getByRole('button', { name: 'Acknowledge check' })).toBeVisible();
          await expect(page.getByRole('button', { name: 'Accept option' })).toHaveCount(0);
        }
        await expect(page.getByRole('button', { name: 'Confirm result & review' })).toHaveCount(0);
        await page.getByRole('button', { name: 'Seek to 20:01' }).click();
        await page.getByRole('button', { name: 'Confirm result & review' }).click();
        await expect(page.getByRole('heading', { name: 'Map review' })).toBeVisible();
        const confirmed = await readWorkspace();
        assert.deepEqual(confirmed.series.teams.map(team => team.score), expectedScores[index]);
        assert.equal(confirmed.series.completed_maps.length, game);
        if (game === expectedScores.length) {
          await expect(page.getByRole('button', { name: 'New synthetic series' })).toBeVisible();
          await expect(page.getByText('No remaining maps')).toBeVisible();
          await expect(page.getByRole('button', { name: /Prepare map/ })).toHaveCount(0);
        } else {
          const diff = page.getByRole('region', { name: 'Plan revision comparison' });
          await expect(diff).toContainText('Confirmed evidence');
          assert.equal(confirmed.plan.plan_version, proposed.plan.plan_version);
          assert.equal(confirmed.plan.lifecycle, 'ACTIVE');
          if (game === 1 && fixture === 'connected-two-map-v1') {
            await diff.evaluate(el => el.scrollIntoView({ block: 'start' }));
            await page.evaluate(() => window.scrollBy(0, -80));
            await page.screenshot({ path: path.join(artifacts, 'coach-between-map-revision.png') });
          }
          await page.getByRole('button', { name: `Prepare map ${game + 1}` }).click();
          await expect(page.getByRole('button', { name: 'Review assessed branches' })).toBeVisible();
          const next = await readWorkspace();
          assert.deepEqual(next.assessment.intent, confirmed.revision_comparison.proposed_intent);
          assert.deepEqual(next.draft.pool.filter(champ => champ.available).map(champ => champ.champion_id), confirmed.revision_comparison.next_pool);
        }
      }
      checks.push(`Coach-authored ${fixture}: ${expectedScores.length} actual maps, conditional alternatives, explicit activation and terminal review`);
    }
    assert.deepEqual(errors, []);
  } finally {
    await context.close();
  }
}
