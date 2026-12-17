import assert from 'node:assert/strict';
import path from 'node:path';

async function enterIntent(page, required = "C07", flexible = "C21", window = "RIVER_09") {
  await page.getByRole('button', { name: 'Assess a series plan', exact: true }).click();
  await page.getByLabel('Series objective').fill('Preserve our second-map river setup');
  await page.getByLabel('Win condition').fill('Enter river with vision and a safe reset');
  await page.getByLabel('Map priority').fill('Confirm entry before contesting');
  await page.getByLabel('Fallback plan').fill('Trade across the map when entry closes');
  await page.getByLabel('Required pick').selectOption(required);
  await page.getByLabel('Flexible pick').selectOption(flexible);
  await page.getByLabel('Action window').selectOption(window);
  await page.getByRole('button', { name: 'Compare legal branches' }).click();
}

async function checkCreateRecovery(browser, base, expect, checks) {
  const page = await browser.newPage();
  try {
    await page.goto(base);
    await page.getByLabel('Rehearsal scenario').selectOption('rehearsal-bo5-a');
    const bodies = [], ids = [];
    await page.route('**/v1/workspaces', async route => {
      bodies.push(route.request().postData());
      const response = await route.fetch();
      assert.equal(response.status(), 201);
      ids.push((await response.json()).workspace_id);
      if (ids.length === 1) await route.abort('connectionreset');
      else await route.fulfill({ response });
    });
    await page.getByRole('button', { name: 'Create synthetic series' }).click();
    await expect(page.getByRole('button', { name: 'Retry series creation' })).toBeVisible();
    await page.reload();
    await page.getByRole('button', { name: 'Retry series creation' }).click();
    await expect(page.getByRole('region', { name: 'Confirmed draft' })).toBeVisible();
    assert.equal(await page.evaluate(() => localStorage.getItem('rift-oracle.workspace.v1')), ids[0]);
    assert.equal(bodies[0], bodies[1]);
    assert.equal(ids[0], ids[1]);
    await page.getByRole('button', { name: 'New / Switch series', exact: true }).click();
    await page.getByLabel('Rehearsal scenario').selectOption('rehearsal-bo5-b');
    await page.getByRole('button', { name: 'Create synthetic series' }).click();
    await expect(page.getByRole('region', { name: 'Confirmed draft' })).toBeVisible();
    assert.notEqual(ids[2], ids[0]);
    await page.getByRole('button', { name: 'Assess a series plan', exact: true }).click();
    for (const label of ['Series objective', 'Win condition', 'Map priority', 'Fallback plan']) {
      await page.getByLabel(label).fill('Preserve river access');
    }
    await page.getByLabel('Required pick').selectOption('C24');
    const flexible = page.getByLabel('Flexible pick');
    await flexible.selectOption('C24');
    await page.getByRole('button', { name: 'Compare legal branches' }).press('Enter');
    await expect(flexible).toBeFocused();
    await expect(flexible).toHaveAttribute('aria-invalid', 'true');
    await expect(page.getByRole('alert')).toContainText('different flexible pick');
    await flexible.pressSequentially('Champion 28', { delay: 30 });
    await expect(flexible).toHaveValue('C28');
    await expect(page.getByRole('alert')).toHaveCount(0);
    await expect(page.getByLabel('Fallback plan')).toHaveValue('Preserve river access');
    await page.getByRole('button', { name: 'Compare legal branches' }).press('Enter');
    const comparison = page.getByRole('region', { name: 'Legal draft branches' });
    await expect(comparison.getByRole('article').first()).toContainText('Keeps C28');
    await expect(comparison.getByRole('article').last()).toContainText('Spends C28');
    await expect(comparison.getByText(/The fictional C07 river setup/)).toBeHidden();
    await expect(comparison).toContainText('locks all 20 picks and bans');
    await comparison.getByRole('button', { name: 'Return to manual draft' }).press('Enter');
    const grid = page.getByRole('group', { name: 'Draft champions' });
    await expect(grid).toBeVisible();
    const ws = base + '/v1/workspaces/' + ids[2] + '/snapshot';
    const returned = await (await page.request.get(ws)).json();
    assert.equal(returned.assessment.intent.flexible_pick, 'C28');
    assert.deepEqual(returned.series.teams.map(t => t.score), [0, 0]);
    assert.equal(returned.draft.actions.length, 0);
    await grid.getByRole('button').first().click();
    const confirmBan = page.getByRole('button', { name: 'Confirm ban', exact: true });
    await expect(confirmBan).toBeEnabled();
    await confirmBan.press('Enter');
    await expect.poll(async () => (await (await page.request.get(ws)).json()).draft.actions.length).toBe(1);
    checks.push('Keyboard corrects matching picks. C24/C28 manual comparison preserves intent, score and a legal first ban');
    checks.push('Dropped 201, tab reload and exact creation retry restore one workspace. Explicit creation gets another ID');
  } finally {
    await page.close();
  }
}

async function checkReplayDecision(page, expect, artifacts, readWorkspace, base) {
  async function seek(ms) {
    const state = await readWorkspace();
    const result = await page.request.post(base + '/v1/replay/sessions/' + state.replay.session_id + '/commands', {
      data: { schema_version: '1.0', workspace_id: state.workspace_id, context_ref: state.context_ref,
        expected_state_version: state.context.state_version, idempotency_key: crypto.randomUUID(), command: 'seek', cursor_game_ms: ms },
    });
    assert.equal(result.status(), 200);
    const loaded = page.waitForResponse(r => r.url().endsWith('/snapshot') && r.request().method() === 'GET');
    await page.getByRole('button', { name: 'Refresh workspace' }).click();
    await loaded;
    await expect(page.getByRole('status')).toHaveCount(0);
  }

  const decision = page.getByRole('region', { name: 'Current plan decision' });
  for (const [ms, stamp, reason, action] of [
    [540000, '0900', 'Wait for the selected pick', 'Acknowledge check'],
    [570000, '0930', 'allied setup evidence support this preparation option', 'Accept option'],
    [650000, '1050', 'Too late to finish', 'Acknowledge check'],
    [660000, '1100', 'River vision lost', 'Acknowledge check'],
  ]) {
    await seek(ms);
    for (const [width, height, theme] of [[1440, 900, 'light'], [360, 844, 'dark']]) {
      await page.setViewportSize({ width, height });
      if (await page.locator('html').getAttribute('data-theme') !== theme) await page.getByRole('button', { name: 'Dark theme' }).click();
      await expect(decision).toContainText(reason);
      if (action === 'Accept option') await expect(decision).toContainText('09:50');
      if (ms >= 650000) await expect(decision).toContainText('Trade across the map when entry closes');
      const button = decision.getByRole('button', { name: action, exact: true });
      await button.focus();
      await page.keyboard.press('Tab');
      await page.keyboard.press('Shift+Tab');
      await expect(button).toBeFocused();
      await page.evaluate(async () => { await document.fonts.ready; scrollTo(0, 0); });
      const box = await button.boundingBox();
      assert.ok(box && box.y >= 0 && box.y + box.height <= height, 'Decision action outside first viewport: ' + JSON.stringify(box));
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
      await page.screenshot({ path: path.join(artifacts, 'after-' + stamp + '-' + width + '-' + theme + '.png') });
    }
  }
  for (const [ms, status] of [[589999, 'OPEN'], [590000, 'OPEN'], [590001, 'CLOSED'],
    [600000, 'CLOSED'], [649000, 'CLOSED'], [650000, 'CLOSED']]) {
    await seek(ms);
    const snapshot = await readWorkspace();
    assert.equal(snapshot.timing_window.status, status);
    await expect(decision).toContainText(snapshot.timing_window.status_reason);
    await expect(decision.getByRole('button', { name: 'Accept option' })).toHaveCount(status === 'OPEN' ? 1 : 0);
  }
  await seek(570000);
  await decision.getByRole('button', { name: 'Accept option' }).press('Enter');
  await expect(decision).toContainText('Accepted');
  await seek(571000);
  await expect(decision).toContainText('Accepted');
  await expect(decision.getByRole('button', { name: 'Accept option' })).toHaveCount(0);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.getByRole('button', { name: 'Dark theme' }).click();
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
        await page.getByRole('button', { name: '2. Active Plan', exact: true }).click();
        await expect(page.getByRole('region', { name: 'Coach plan' })).toContainText('Draft priority unknown');
        await expect(page.getByRole('button', { name: 'Compare legal branches' })).toHaveCount(0);
        await page.getByRole('button', { name: 'New / Switch series', exact: true }).click();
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
      await page.getByRole('button', { name: 'Review full plan first', exact: true }).click();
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
  await checkCreateRecovery(browser, base, expect, checks);
  await checkFirstSelection({ browser, base, expect, artifacts, checks });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' });
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  try {
    await page.goto(base);
    for (const [fixture, expectedScores] of [
      ['connected-two-map-v1', [[1, 0], [2, 0]]],
      ['rehearsal-bo3-visible', [[1, 0], [1, 1], [2, 1]]],
      ['rehearsal-bo5-a', [[1, 0], [1, 1], [2, 1], [2, 2], [3, 2]]],
    ]) {
      if (fixture !== 'connected-two-map-v1') await page.getByRole('button', { name: 'New synthetic series' }).click();
      await page.getByLabel('Rehearsal scenario').selectOption(fixture);
      await page.getByRole('button', { name: 'Create synthetic series' }).click();
      if (fixture === 'rehearsal-bo3-visible') {
        await page.locator('.kr-series-roster summary').click();
        await page.getByRole('button', { name: 'Load fictional six' }).click();
        await page.getByRole('button', { name: 'Register roster and confirm five' }).click();
        await expect(page.getByText('Five have available picks')).toBeVisible();
      }
      if (fixture === 'rehearsal-bo5-a') await enterIntent(page, 'C24', 'C28', 'MANUAL');
      else await enterIntent(page);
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
        const selectPrimary = game === 1 && fixture === 'rehearsal-bo3-visible';
        if (selectPrimary) {
          await expect(branches.first()).toContainText(prior.assessment.patch.change);
          await expect(branches.last()).not.toContainText(prior.assessment.patch.change);
        }
        await branches.nth(selectPrimary ? 0 : 1).getByRole('button', { name: 'Lock all 20 actions' }).click();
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
        if (selectPrimary) {
          await checkReplayDecision(page, expect, artifacts, readWorkspace, base);
          checks.push('C07 clock decision, deadline, subsequent vision loss and keyboard actions at four cutoffs on desktop/light and mobile/dark');
        }
        if (game === 1 && fixture === 'connected-two-map-v1') {
          await page.getByRole('button', { name: 'Seek to 09:00' }).click();
          await expect(page.getByRole('button', { name: 'Accept option' })).toHaveCount(0);
          await expect(page.getByRole('button', { name: 'Acknowledge check' })).toBeVisible();
          await page.getByRole('button', { name: 'Seek to 11:00' }).click();
          await expect(page.getByRole('button', { name: 'Acknowledge check' })).toBeVisible();
          await expect(page.getByRole('button', { name: 'Accept option' })).toHaveCount(0);
        }
        if (fixture === 'rehearsal-bo5-a' && game === 1) {
          await page.getByRole('button', { name: 'Seek to 09:00' }).click();
          const decision = page.getByRole('region', { name: 'Current plan decision' });
          await expect(decision).toContainText('No scheduled window');
          await expect(decision).toContainText('Trade across the map when entry closes');
          await expect(decision.getByRole('button', { name: 'Accept option' })).toHaveCount(0);
        }
        if (selectPrimary) {
          await page.getByRole('button', { name: 'Seek to 20:00' }).click();
          await expect(page.locator('.replay-clock strong')).toHaveText('20:00');
          for (const view of ['1. Draft', '2. Active Plan', '4. Review & Carry', '3. Monitor & Replay']) {
            await page.getByRole('button', { name: view, exact: true }).click();
            await expect(page.getByText(/wins map 1/i)).toHaveCount(0);
            await expect(page.getByRole('button', { name: 'Confirm result & review' })).toHaveCount(0);
          }
        }
        await expect(page.getByRole('button', { name: 'Confirm result & review' })).toHaveCount(0);
        await page.getByRole('button', { name: 'Seek to 20:01' }).click();
        await expect(page.getByRole('button', { name: 'Confirm result & review' })).toBeVisible();
        const outcome = (await readWorkspace()).replay.outcome_preview;
        const preview = page.locator('.result-ready');
        await expect(preview).toContainText(prior.series.teams.find(team => team.team_id === outcome.winner_team_id).name + ' wins map ' + game);
        await expect(preview).toContainText('After confirmation ' + expectedScores[index].join('–'));
        await expect(preview).toContainText(outcome.event_id + ' disclosed at 20:01');
        assert.deepEqual((await readWorkspace()).series, prior.series);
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
          const expectedIntent = { ...confirmed.revision_comparison.proposed_intent };
          if (selectPrimary) {
            expectedIntent.flexible_pick = 'C40';
            await page.getByLabel('Reserve for the next draft').selectOption('C40');
          }
          await page.getByRole('button', { name: `Prepare map ${game + 1}` }).click();
          await expect(page.getByRole('button', { name: 'Review assessed branches' })).toBeVisible();
          const next = await readWorkspace();
          assert.deepEqual(next.assessment.intent, expectedIntent);
          if (selectPrimary) {
            assert.equal(next.plan.lifecycle, 'PROPOSED');
            assert.equal(next.active_series_plan.plan_version, confirmed.plan.plan_version);
            await page.getByRole('button', { name: '4. Review & Carry', exact: true }).click();
            await page.getByLabel('Map to review').selectOption(confirmed.review.map_id);
            const saved = page.getByRole('region', { name: 'Saved map reviews' });
            await expect(saved).toContainText('Aurora won map 1');
            await expect(saved).toContainText('Coach response · Accepted');
            await expect(saved).toContainText('Observed execution · Unknown');
            await expect(saved).toContainText(confirmed.context_ref.context_hash);
            assert.equal(confirmed.review.accepted_options, 1);
            await saved.getByRole('button', { name: 'Return to current draft' }).press('Enter');
            await expect(page.getByRole('button', { name: 'Review assessed branches' })).toBeVisible();
            assert.deepEqual(await readWorkspace(), next);
            checks.push('Chosen reserve enters proposed map 2. Reading and closing the original map 1 review preserves the entire draft');
          }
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
