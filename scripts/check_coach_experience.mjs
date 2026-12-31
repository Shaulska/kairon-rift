// Local visual and behavioral checks. Requires an isolated development database.
import { checkStartup } from "./browser_theme.mjs";
import {createRequire} from "node:module";
import {mkdir} from "node:fs/promises";
import assert from "node:assert/strict";

const {chromium} = createRequire(new URL("../frontend/package.json", import.meta.url))("@playwright/test");
const origin = "http://127.0.0.1:" + (process.env.KAIRON_TEST_PORT || "8143");
const browser = await chromium.launch({executablePath: process.env.RIFT_BROWSER_EXECUTABLE});
const out = ".test-artifacts/coach";
await mkdir(out, {recursive: true});
try {
  // Practice as a coach. Keep this in a fresh context so backup checks use their own history.
  const errors = [];
  const coach = await browser.newPage({viewport:{width:1280,height:720}});
  coach.setDefaultTimeout(8000);
  coach.on("pageerror", e => errors.push(e.message));
  const ctl = name => coach.getByRole("button",{name,exact:true});
  const capture = async name => {
    await coach.evaluate(() => document.fonts.ready);
    await coach.screenshot({path:out + "/" + name + ".png"});
    assert.ok(await coach.evaluate(() => document.body.scrollWidth <= innerWidth), name);
  };
  await coach.goto(origin);
  await ctl("Start Game 2 practice").click();
  await ctl("Set starting five").waitFor();
  // Lazy images can still be decoding on the first paint.
  await coach.waitForFunction(() => {
    const firstRow = [...document.querySelectorAll(".dw-grid .champ-card")].slice(0, 8);
    return firstRow.length === 8 && firstRow.every(card => {
      const portrait = card.querySelector("img");
      return portrait ? portrait.complete && portrait.naturalWidth > 0 : !!card.querySelector(".champ-monogram");
    });
  });
  await capture("coach-laptop");
  const championGrid = coach.getByRole("group", {name:"Draft champions"});
  assert.ok(await championGrid.getByRole("button",{name:/, Available$/}).count());
  assert.equal(await championGrid.locator(".champ-card-detail").count(),0);
  await ctl("Unavailable").click();
  await championGrid.getByRole("button",{name:/, Unavailable$/}).first().waitFor();
  assert.equal(await championGrid.locator(".champ-card-lock").count(),10);
  await capture("coach-unavailable");
  await ctl("All").click();
  const roleLabels = coach.getByRole("checkbox", {name:"Show role names"});
  assert.equal(await roleLabels.isChecked(), false);
  await roleLabels.press("Space");
  assert.ok(await roleLabels.isChecked());
  const firstCard = await coach.locator(".dw-grid .champ-card").first().boundingBox();
  assert.ok(firstCard && firstCard.y + 50 < 680, "First portrait is below fold · " + JSON.stringify(firstCard));
  await ctl("4. Review").click();
  const review = coach.getByLabel("Map to review");
  const reviewURL = "**/reviews/*";
  await coach.route(reviewURL, r => r.fulfill({status:503, json:{error:{code:"BUSY"}}}), {times:1});
  await review.selectOption({label:"Map 1"});
  await ctl("Retry").click();
  await coach.locator(".kr-map-facts").getByText(/05:20/).waitFor();
  await coach.getByText(/Original result · FlyQuest/).waitFor();
  await coach.getByText("No starting five was confirmed for Map 1.").waitFor();
  await coach.getByText("Manual result · No automatic execution data.").waitFor();
  await capture("coach-opener");
  await coach.getByText("Saved snapshot and review cutoff").click();
  await coach.locator("details[open] time[datetime]").first().waitFor();
  await review.selectOption("");
  await coach.route(reviewURL, r => r.fulfill({status:404, json:{error:{code:"NOT_FOUND"}}}), {times:1});
  await review.selectOption({label:"Map 1"});
  await coach.getByText(/Summary only/).waitFor();
  await coach.locator(".kr-map-facts").getByText(/05:20/).waitFor();
  await coach.reload();
  await roleLabels.waitFor();
  assert.ok(await roleLabels.isChecked(), "Role names should persist across reload");
  await roleLabels.press("Space");
  await ctl("4. Review").click();
  await review.selectOption({label:"Map 1"});
  await coach.getByText(/Original result · FlyQuest/).waitFor();
  await ctl("1. Draft").click();
  await ctl("Set starting five").click();
  await ctl("Register 6-player preset for Map 2").click();
  await coach.getByText("Starting five ✓").waitFor();
  const popover = coach.getByTestId("roster-sub-popover");
  if (await popover.isVisible()) await popover.getByRole("button",{name:"Close"}).click();
  await ctl("Assess a series plan").click();
  await ctl("Compare legal branches").click();
  await coach.getByText(/covers neither target/).waitFor();
  assert.ok(await ctl("Lock Jayce · 20 actions").isDisabled());
  await capture("coach-conflict");
  await ctl("Change starters").click();
  await coach.getByLabel("TOP starter",{exact:true}).selectOption("P06");
  await popover.getByText(/Rumble, Jayce|Jayce, Rumble/).waitFor();
  assert.equal(await popover.locator(".kr-roster-sub-row [data-lane]").count(),5);
  await popover.getByText("Substitution preview").waitFor();
  const applySub = ctl("Apply substitution for Map 2");
  assert.ok(await applySub.evaluate(el => {
    const box = el.getBoundingClientRect();
    return el.contains(document.elementFromPoint(box.x+box.width/2, box.y+box.height/2));
  }), "Substitution confirmation is not reachable");
  await capture("coach-roles");
  await applySub.click();
  await ctl("Reassess with current five").waitFor();
  if (await popover.isVisible()) await popover.getByRole("button",{name:"Close"}).click();
  await ctl("Reassess with current five").click();
  const pools = coach.getByRole("region",{name:"Next game reserves"}).first();
  await pools.getByText(/153 open/).waitFor();
  const topRow = pools.getByRole("row").filter({hasText:"Bram"});
  await topRow.waitFor();
  assert.match(await topRow.getByRole("cell").first().innerText(), /Jayce/);
  assert.match(await topRow.getByRole("cell").last().innerText(), /Rumble/);
  assert.ok((await topRow.boundingBox()).y < 630, "Deciding role must stay above fold");
  assert.equal(await coach.evaluate(() => window.scrollY), 0, "Comparison scrolled the desktop shell");
  const roleMarks = pools.locator("tbody th .kr-role-mark");
  assert.deepEqual(await roleMarks.evaluateAll(nodes=>nodes.map(n=>n.dataset.lane)),
    ["TOP","JUNGLE","MIDDLE","BOTTOM","SUPPORT"]);
  assert.equal(await topRow.getByRole("rowheader",{name:/TOP.*Bram/}).count(),1);
  assert.equal(await pools.locator("tbody td[colspan='2']").count(),4);
  assert.equal(await roleMarks.first().getAttribute("title"),"Top");
  const namesVisible = () => roleMarks.evaluateAll(nodes => nodes.every(n =>
    getComputedStyle(n.querySelector(".kr-role-name")).clipPath === "none"));
  assert.equal(await namesVisible(), false);
  await checkStartup(coach, "dark");
  await checkStartup(coach, "stale");
  await capture("coach-compare");
  await checkStartup(coach, "dark");
  await capture("coach-compare-dark");
  await checkStartup(coach, "stale");
  await roleLabels.press("Space");
  assert.ok(await namesVisible());
  await capture("coach-compare-names");
  for (const width of [1440,1024,768,390,360,320]) {
    await coach.setViewportSize({width,height:844});
    const overflow = await pools.evaluate(el=>Math.max(document.documentElement.scrollWidth - innerWidth,
      el.scrollWidth - el.clientWidth, ...[...el.querySelectorAll("td, th")].map(c=>c.scrollWidth-c.clientWidth)));
    assert.ok(overflow <= 1, "Labeled comparison clips at " + width + "px by " + overflow);
  }
  await coach.setViewportSize({width:390,height:844});
  await ctl("Workspace").click();
  await roleLabels.uncheck();
  await ctl("Workspace").click();
  assert.equal(await namesVisible(), false);
  await pools.evaluate(el=>el.scrollIntoView({block:"start"}));
  await capture("coach-compare-phone");
  assert.ok(await pools.evaluate(el=>el.scrollWidth <= el.clientWidth + 1), "Reserve comparison clipped");
  await coach.setViewportSize({width:1280,height:720});
  await coach.getByText(/Stress test · FlyQuest/).click();
  await coach.getByLabel("Try another response").selectOption("Ornn");
  await coach.getByText(/Bram takes Ornn/).waitFor();
  await coach.locator(".kr-branch-check").evaluate(el => el.scrollIntoView({block:"center"}));
  await capture("coach-stress");
  const workspace = new URL(coach.url()).searchParams.get("workspace");
  const readCoach = async () => (await coach.request.get(origin + "/v1/workspaces/" + workspace + "/snapshot")).json();
  const ready = await readCoach();
  assert.equal(ready.draft.actions.length, 0);
  await ctl("Lock Jayce · 20 actions").click();
  const dialog = coach.getByRole("dialog",{name:"Lock branch"});
  assert.match(await dialog.innerText(), /Game 2 · Lock Jayce/);
  assert.match(await dialog.innerText(), /FlyQuest bans Rumble/);
  await coach.keyboard.press("Escape");
  assert.deepEqual(await readCoach(), ready);
  await ctl("Lock Jayce · 20 actions").click();
  await dialog.getByRole("button",{name:"Lock branch"}).click();
  await ctl("Activate plan").waitFor();
  const locked = await readCoach();
  assert.equal(locked.plan.lifecycle,"PROPOSED");
  assert.equal(locked.draft.actions.length,20);
  assert.equal(locked.draft.pool.filter(c=>c.available).length,143);
  await pools.getByText(/153 open/).waitFor();
  await pools.getByText(/Bram · Jayce locked/).waitFor();
  await capture("coach-locked");
  const askEntry = coach.locator("header").getByRole("button",{name:"Evidence Inspector",exact:true});
  await askEntry.click();
  await coach.locator("#strategic-agent-question:focus").waitFor();
  // Repeating the header action while part of the panel is visible must keep it open.
  await askEntry.click();
  await coach.locator("#strategic-agent-question:focus").waitFor();
  await ctl("Hide Q&A").click();
  await askEntry.click();
  await coach.locator("#strategic-agent-question:focus").waitFor();
  await coach.getByTestId("agent-chip-next-reserves").click();
  const response = coach.getByTestId("agent-answer-summary");
  await response.filter({hasText:"Game 3 if reached · Bram"}).waitFor();
  const kept = locked.assessment.branches.find(b=>b.branch_id==="substitute").next_pool;
  const bram = locked.roster.players.find(p=>p.player_id==="P06");
  const names = bram.champion_ids.filter(id=>kept.includes(id)).map(id=>locked.draft.pool.find(c=>c.champion_id===id).name);
  assert.ok((await response.innerText()).includes(names.join(", ")));
  assert.ok((await response.innerText()).includes(names.length + "/6"));
  await coach.waitForFunction(() => {
    const answer = document.querySelector('[data-testid="agent-answer-summary"]');
    const box = answer?.getBoundingClientRect();
    return answer === document.activeElement && box.top >= 0 && box.bottom <= innerHeight + 1;
  }, null, {timeout: 5000});
  await capture("coach-ask");
  await coach.getByRole("button",{name:/Use Map 1 note/}).click();
  assert.equal(await coach.getByLabel("Task role").inputValue(), "");
  assert.equal(await coach.getByLabel("Task phase").inputValue(), "");
  assert.equal(await coach.getByLabel("Share with players").isChecked(), false);
  await coach.getByLabel("Task role").selectOption("SUPPORT");
  await coach.getByLabel("Task phase").fill("Dragon");
  await coach.getByLabel("Task trigger").fill("Lanes can move");
  await coach.getByLabel("Task action").fill("Ward river");
  await coach.getByLabel("Task fallback").fill("Trade vision");
  await coach.locator(".kr-task-form").evaluate(el => el.scrollIntoView({block:"center"}));
  await capture("coach-task");
  await coach.getByLabel("Share with players").check();
  await ctl("Save role task").click();
  await coach.getByText(/Players will see 1 of 1/).waitFor();
  assert.equal((await readCoach()).plan.role_tasks[0].source_note_id, locked.carried_notes[0].note_id);
  await ctl("Activate plan").click();
  await coach.getByTestId("manual-map-log-panel").waitFor();
  await ctl("We Won").click();
  await ctl("Condition absent").click();
  await coach.getByTestId("review-notes-card").getByText(/Condition absent/).waitFor();
  await capture("coach-outcome");
  console.log("PASS · G1 retry and legacy facts, Kira → Bram, conditional comparison, stress test, cancel, lock, carry and manual task outcome");
  await coach.close();
  const page = await browser.newPage({viewport: {width: 1366, height: 768}});
  page.setDefaultTimeout(6000);
  // Use a local recognition double so this check never opens a microphone.
  await page.addInitScript(() => {
    window.SpeechRecognition = class {
      start() { window.dictation = this; }
      stop() {}
      abort() { this.aborted = true; }
    };
  });
  page.on("pageerror", e => errors.push(e.message));
  const button = name => page.getByRole("button", {name, exact: true});
  const snap = async name => {
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({path: out + "/" + name + ".png"});
    assert.equal(await page.evaluate(() => document.body.scrollWidth <= innerWidth), true, name);
  };
  await page.goto(origin);
  await button("Start Game 2 practice").waitFor();
  await snap("start");
  const checkFooter = async () => {
    const footer = page.locator(".main-content > .kr-product-footer:last-child");
    const notice = footer.locator(".legal-notice");
    assert.equal(await notice.innerText(), "Kairon Rift isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.");
    assert.deepEqual(await footer.locator("a").evaluateAll(links => links.map(a => a.getAttribute("href"))),
      ["/overview/", "/privacy/", "/terms/"]);
    assert.ok(await footer.evaluate(el => {
      const main = el.parentElement;
      const start = main.scrollTop;
      const top = el.getBoundingClientRect().top;
      try {
        main.scrollTop = main.scrollHeight;
        const box = el.getBoundingClientRect();
        const orb = document.querySelector(".kc-orb")?.getBoundingClientRect();
        const visible = [...el.querySelectorAll("a, .legal-notice")].every(node => {
          const r = node.getBoundingClientRect();
          return r.height >= node.scrollHeight - 1 && r.top >= main.getBoundingClientRect().top &&
            r.bottom <= innerHeight && (!orb || r.bottom <= orb.top || r.right <= orb.left);
        });
        return visible && Math.abs(top - box.top - (main.scrollTop - start)) <= 1 &&
          window.scrollY === 0 && main.parentElement.scrollTop === 0;
      } finally {
        main.scrollTop = start;
      }
    }), "The complete footer must scroll into view without moving the shell, with or without SubNav");
  };
  await checkFooter();
  // Regression WF-123: clicking Meta & Intel before opening a series must open Meta & patches, not Pro SoloQ & Scrims.
  await page.locator("aside button").filter({hasText: /^Intel$/}).click();
  await page.getByRole("heading", {name: "Meta", exact: true}).waitFor();
  const evidenceLayout = async () => page.locator(".kb").evaluate(el => {
    const { display, rowGap } = getComputedStyle(el);
    return { display, rowGap };
  });
  const firstVisit = await evidenceLayout();
  assert.equal(firstVisit.display, "grid");
  assert.ok(parseFloat(firstVisit.rowGap) >= 8);
  await checkFooter();
  await button("Lab").click();
  const offlineRuns = page.locator("#offline-runs");
  await offlineRuns.waitFor();
  assert.equal(await offlineRuns.evaluate(el => el.open), false);
  await button("Offline runs").click();
  await page.getByRole("combobox", {name: "Model", exact: true}).waitFor();
  await button("Intel").click();
  assert.deepEqual(await evidenceLayout(), firstVisit, "Research CSS changed the Meta layout");
  await page.locator("aside button").filter({hasText: /^Series$/}).click();
  await button("Start Game 2 practice").waitFor();
  assert(await button("Start Game 2 practice").evaluate(el => {
    const box = el.getBoundingClientRect();
    return el.contains(document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2));
  }), "practice button is clipped");
  await button("Start Game 2 practice").click();
  await button("Assess a series plan").waitFor();
  // Regression WF-123: Step 4 Review & Carry during Map 2 DRAFT must hide Draft workspace ([hidden] honored) and show ReviewPanel.
  await page.getByRole("button", {name: /^4\.\s*Review$/}).click();
  await page.getByRole("heading", {name: "Review", exact: true}).waitFor();
  assert.equal(await page.getByRole("searchbox", {name: "Search draft champions"}).isVisible(), false, "hidden draft leaked into review");
  await button("1. Draft").click();
  await button("Assess a series plan").waitFor();
  // Regression WF-123: clicking Evidence Inspector in topbar when below the fold scrolls to the panel instead of collapsing it off-screen.
  await page.locator("header").getByRole("button", {name: "Evidence Inspector", exact: true}).click();
  await page.waitForTimeout(350);
  assert.ok(await page.locator("#strategic-agent-panel").evaluate(el => el.getBoundingClientRect().top < innerHeight), "Evidence Inspector did not scroll into view");
  await page.evaluate(() => { const m = document.querySelector(".main-content"); if (m) m.scrollTop = 0; });
  const search = page.getByRole("searchbox", {name: "Search draft champions"});
  await page.getByTestId("carried-notes-banner").getByText(/Bot could not move/).waitFor();
  await snap("draft");
  await button("Create task").click();
  assert.equal(await page.getByLabel("Task phase").inputValue(), "");
  assert.equal(await page.getByLabel("Task role").inputValue(), "");
  await page.getByText(/Staff source · Map 1 review · 05:20/).first().waitFor();
  assert.equal(await page.getByLabel("Share with players").isChecked(), false);
  await button("1. Draft").click();
  await page.getByRole("searchbox",{name:"Search draft champions"}).waitFor();
  await search.fill("Rum");
  await button("Preview Rumble, Available").click();
  await page.getByText(/Server verified/).first().waitFor();
  await snap("preview");
  await page.locator(".kr-current-actor").filter({hasText:"FlyQuest to ban"}).waitFor();
  assert(await button("Confirm ban").evaluate(el => {
    const box = el.getBoundingClientRect();
    return el.contains(document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2));
  }), "confirm button is below the fold");
  await button("Confirm ban").click();
  await button("Undo last turn").waitFor();
  assert.equal(await search.inputValue(), "");
  await button("Preview practice draft").click();
  await button("Discard preview").waitFor();
  assert.equal(await page.locator(".kr-sim-slot").count(),10);
  await snap("role-preview");
  await button("Discard preview").click();
  await button("Undo last turn").waitFor();
  const identity = () => {
    const query = new URL(page.url()).searchParams;
    return {workspace: query.get("workspace"), map: query.get("map"), view: query.get("view") ?? "draft"};
  };
  const original = identity();
  assert.ok(original.workspace);
  const originalDraft = async () => (await (await page.request.get(
    origin + "/v1/workspaces/" + original.workspace + "/snapshot"
  )).json()).draft;
  const before = await originalDraft();
  assert.equal(before.actions.length, 1);
  assert.equal(before.actions[0].champion_id, "Rumble");
  await button("Preview practice draft").click();
  await button("Open practice copy · 19 new turns").click();
  const back = page.getByRole("link", {name: "Practice copy · Return to original"});
  await back.waitFor();
  assert.notEqual(identity().workspace, original.workspace);
  assert.deepEqual(await originalDraft(), before);
  await back.click();
  await button("Undo last turn").waitFor();
  assert.deepEqual(identity(), original);
  assert.deepEqual(await originalDraft(), before);
  await button("Undo last turn").click();
  await button("Undo turn").click();
  await button("Assess a series plan").waitFor();
  await checkStartup(page, "stale");
  await checkStartup(page);
  await page.locator(".kc-orb").press("Space");
  const agent = page.getByRole("complementary", {name: "Kairon Agent"});
  const editor = agent.locator("textarea");
  await editor.waitFor();
  const split = page.getByRole("separator", {name: "Resize Kairon Agent"});
  assert.equal(await split.getAttribute("aria-valuenow"), "360");
  await split.press("ArrowLeft");
  assert.equal(await split.getAttribute("aria-valuenow"), "376");
  assert.ok(await agent.evaluate(el => document.querySelector(".main-shell").getBoundingClientRect().right
    <= el.getBoundingClientRect().left));
  await editor.fill("Unsent");
  await button("Record voice instruction").click();
  await button("Discard").press("Enter");
  await page.evaluate(() => {
    if (!window.dictation.aborted) throw Error("Browser capture still active");
    window.dictation.onresult({results: [Object.assign([{transcript: "Open Meta", confidence: 1}], {isFinal: true})]});
  });
  assert.equal(await editor.inputValue(), "Unsent");
  assert.equal(await agent.locator(".kc-status").textContent(), "Interrupted");
  await page.keyboard.press("Escape");
  await snap("dark");
  await page.setViewportSize({width: 390, height: 844});
  const launcherSize = await page.locator(".kc-orb").boundingBox();
  assert.ok(launcherSize.width >= 44 && launcherSize.height >= 44);
  await page.locator(".kc-orb").press("Enter");
  const sheet = page.getByRole("dialog", {name: "Kairon Agent"});
  assert.equal(await sheet.locator("textarea").inputValue(), "Unsent");
  assert.ok(await page.locator(".main-shell").evaluate(el => el.inert));
  await page.keyboard.press("Escape");
  await sheet.waitFor({state: "hidden"});
  assert.ok(await page.locator(".kc-orb").evaluate(el => document.activeElement === el));
  await snap("phone");
  await page.locator(".kr-secondary-tools summary").click();
  assert.ok(await button("Export brief").isVisible());
  await button("Export brief").press("Escape");
  assert.equal(await button("Export brief").isVisible(),false);
  await page.setViewportSize({width: 1366, height: 768});
  await button("Assess a series plan").click();
  await button("Compare legal branches").waitFor();
  await page.waitForTimeout(150);
  // Regression WF-147: scrollIntoView inside .main-content must not scroll the desktop 100dvh shell/topbar off-screen.
  const shellScroll = await page.evaluate(() => ({
    winY: window.scrollY,
    shellTop: document.querySelector(".app-shell")?.scrollTop ?? 0,
    mainShellTop: document.querySelector(".main-shell")?.scrollTop ?? 0,
    barTop: document.querySelector("header.kr-global-bar")?.getBoundingClientRect().top ?? -1,
  }));
  assert.ok(shellScroll.winY === 0 && shellScroll.shellTop === 0 && shellScroll.mainShellTop === 0 && shellScroll.barTop >= 0,
    "Assess a series plan scrolled desktop header off-screen: " + JSON.stringify(shellScroll));
  await snap("intent");
  await page.locator('input[name="objective"]').fill("Reserve a second top pick for the next map");
  await button("1. Draft").click();
  await button("Assess a series plan").click();
  assert.equal(await page.locator('input[name="objective"]').inputValue(),"Reserve a second top pick for the next map");
  await button("Compare legal branches").click();
  await button("Return to manual draft").waitFor();
  assert.equal(await page.locator(".kr-spent .champ-portrait").count(),20);
  await snap("branches");
  await button("Jump to role tasks · 0 saved ↓").click();
  await page.getByRole("button", {name: /Use Map 1 note/}).click();
  assert.equal(await page.getByLabel("Task phase").inputValue(), "");
  assert.equal(await page.getByLabel("Task role").inputValue(), "");
  await page.getByText(/Staff source · Map 1 review · 05:20/).first().waitFor();
  assert.equal(await page.getByLabel("Task trigger").inputValue(), "");
  await page.getByLabel("Task role").selectOption("SUPPORT");
  await page.getByLabel("Task phase").fill("First dragon");
  await page.getByLabel("Task trigger").fill("Mid and bot can move");
  await page.getByLabel("Task action").fill("Enter river together");
  assert.equal(await page.getByLabel("Share with players").isChecked(), false);
  await page.getByLabel("Task fallback").fill("Give river and trade for a safe reset");
  await button("Save role task").click();
  await page.getByTestId("role-tasks-list").getByText(/Bot could not move/).waitFor();
  await page.locator("#role-tasks").getByText("1 task", {exact: true}).waitFor();
  await page.setViewportSize({width:390,height:844});
  await button("Jump to role tasks · 1 saved ↓").click();
  assert.ok(await page.locator("#role-tasks").evaluate(el=>el.getBoundingClientRect().top < innerHeight / 2));
  await snap("phone-tasks");
  await page.setViewportSize({width:1366,height:768});
  const oldId = identity().workspace;
  const read = async id => (await page.request.get(origin + "/v1/workspaces/" + id + "/snapshot")).json();
  const saved = await read(oldId);
  await button("Clear series").click();
  await snap("clear");
  await page.keyboard.press("Escape");
  await page.getByRole("dialog").waitFor({state:"hidden"});
  assert.deepEqual(await read(oldId), saved);
  await page.setViewportSize({width:390,height:844});
  await button("Workspace").click();
  await button("Clear series").click();
  await snap("phone-clear");
  await button("Back up & clear").click();
  await page.getByRole("link", {name:"Open backup"}).waitFor();
  const newId = identity().workspace;
  assert.notEqual(newId, oldId);
  const newState = await read(newId);
  assert.equal(newState.series.game_no, 1);
  assert.equal(newState.series.reset_from, oldId);
  assert.deepEqual(newState.series.teams.map(t=>t.score), [0,0]);
  await snap("phone-fresh");
  await button("Workspace").click();
  await button("Series backups").click();
  const openBackup = page.getByRole("dialog").getByRole("link").filter({hasText:"Backup"});
  await openBackup.waitFor();
  await snap("phone-history");
  await openBackup.click();
  await button("Restore series").waitFor();
  assert.equal(identity().workspace, oldId);
  await snap("phone-restore");
  await button("Restore series").click();
  await button("Cancel").click();
  await button("Restore series").click();
  await button("Restore & open").click();
  await page.getByText("Series restored",{exact:true}).waitFor();
  const restored = await read(oldId);
  const {originating_context_ref, ...planDetails} = saved.plan;
  const {originating_context_ref: restoredOrigin, ...restoredPlanDetails} = restored.plan;
  assert.deepEqual(restoredPlanDetails, planDetails);
  assert.deepEqual(restoredOrigin, saved.plan.lifecycle === "PROPOSED" ? restored.context_ref : originating_context_ref);
  assert.deepEqual(restored.draft, saved.draft);
  assert.deepEqual(restored.series.completed_maps, saved.series.completed_maps);
  assert.deepEqual(await read(newId), newState);
  assert.ok(restored.series.backup.restored_at);
  await page.setViewportSize({width:1366,height:768});
  await button("Series backups").click();
  await page.getByRole("dialog").getByRole("link").filter({hasText:"Restored"}).waitFor();
  await snap("history");
  await button("Close").click();

  // Simulate the hosted gate on loopback. Never submit a real credential.
  const login = await browser.newPage({viewport: {width: 390, height: 844}});
  login.setDefaultTimeout(6000);
  login.on("pageerror", e => errors.push(e.message));
  await login.route("**/v1/auth/me", route => route.fulfill({json:{
    authenticated:false, auth_mode:"HOSTED_TEAM", allowed_operations:[], principal:null
  }}));
  await login.goto(origin);
  const pw = login.locator('input[name="password"]');
  await pw.waitFor();
  const dummy = "Example*+=&-1234";
  await pw.fill(dummy);
  assert.equal(await pw.getAttribute("type"), "password");
  const show = login.getByRole("button", {name:"Show password"});
  await show.click();
  assert.equal(await pw.inputValue(), dummy);
  assert.equal(await pw.getAttribute("type"), "text");
  await login.getByText(dummy.length+" characters").waitFor();
  await login.keyboard.press("Escape");
  await show.waitFor();
  await show.click();
  await login.getByRole("button", {name:"Hide password"}).click();
  assert.equal(await pw.inputValue(), dummy);
  assert.equal(await pw.getAttribute("type"), "password");
  await show.click();
  await login.evaluate(() => window.dispatchEvent(new Event("blur")));
  await show.waitFor();
  await login.route("**/v1/auth/login", route => route.fulfill({status:401,json:{detail:"Test sign-in error"}}));
  await login.locator('[name="email"]').fill("example@example.test");
  await show.click();
  await login.getByRole("button",{name:"Sign in",exact:true}).click();
  await show.waitFor();
  assert.equal(await pw.getAttribute("type"), "password");
  await pw.fill("");
  assert.ok(await login.evaluate(()=>document.body.scrollWidth <= innerWidth));
  await login.screenshot({path:out + "/phone-login.png"});
  await login.getByRole("tab", {name:"Accept invite"}).click();
  await show.click();
  assert.equal(await login.locator('[name="ticket"]').getAttribute("type"), "password");
  await login.getByRole("tab", {name:"Sign in"}).click();
  await show.waitFor();
  for (const route of ["delayed-analysis", "retrospective"]) {
    await login.goto(origin + "/?workspace=" + route);
    await login.getByRole("heading",{name:"Local archive required"}).waitFor();
  }
  await login.getByRole("link",{name:"Timed Replay"}).click();
  await login.getByRole("heading",{name:"Timed Replay"}).waitFor();
  assert.equal(await login.locator('option[value="HISTORICAL"]').count(),0);
  assert.equal(await login.locator('a[href="?workspace=delayed-analysis"]').count(),0);
  await login.close();
  console.log("PASS · password visibility, reset, backup history, restore and role tasks");
  if (process.env.KAIRON_TEST_ARCHIVE === "1") {
    const archive = await browser.newPage({viewport: {width: 1366, height: 768}});
    archive.setDefaultTimeout(6000);
    archive.on("pageerror", e => errors.push(e.message));
    await archive.goto(origin);
    await archive.getByLabel("Choose home team from archive").selectOption("team-beta");
    await archive.getByLabel("Choose away team from archive").selectOption("team-alpha");
    const click = name => archive.getByRole("button", {name, exact: true}).click();
    await click("Create manual series");
    await archive.getByText("Team lineup · Map 1").click();
    for (const [role, pool] of Object.entries({
      TOP: "rumble, JAYCE",
      JUNGLE: "Vi",
      MIDDLE: "Ahri",
      BOTTOM: "Ashe",
      SUPPORT: "Leona"
    })) {
      await archive.getByLabel(role + " player alias").fill("Test_" + role);
      await archive.getByLabel(role + " champion pool").fill(pool);
    }
    await click("Register roster and confirm five");
    await archive.getByText("Starting five ✓").waitFor();
    await click("Role reserves");
    await archive.getByRole("region", {name: "Open role pools"}).getByText(/Rumble/).first().waitFor();
    await archive.getByText("2/2", {exact: true}).waitFor();
    await archive.getByText(/Team history · 36 maps/).waitFor();
    await archive.getByRole("heading",{name:"Role reserves"}).evaluate(el => el.scrollIntoView({block:"start"}));
    await archive.screenshot({path: out + "/roles.png"});
    await click("Scout opponent ↗");
    await archive.getByRole("region", {name: "Game preparation"}).waitFor();
    await archive.getByText(/No matching patch/).first().waitFor();
    await archive.getByRole("region",{name:"Game preparation"}).evaluate(el => el.scrollIntoView({block:"start"}));
    await archive.screenshot({path: out + "/evidence.png"});
    await archive.getByText("Availability at first team pick").click();
    await archive.getByText(/12\/12 when open/).first().waitFor();
    const access = archive.locator(".kr-access").first();
    await access.locator("summary").press("Enter");
    await access.getByText(/First overall/).waitFor();
    await archive.locator(".kr-access-list").evaluate(el => el.scrollIntoView({block:"center"}));
    await archive.screenshot({path:out + "/coach-access.png"});
    await archive.setViewportSize({width:360,height:800});
    assert.ok(await access.evaluate(el=>el.scrollWidth <= el.clientWidth + 1));
    await archive.setViewportSize({width:1366,height:768});
    await access.locator("summary").press("Enter");
    await archive.getByText("Test against the most recent Game 1").click();
    await click("Reveal actual picks");
    await archive.getByText(/in the earlier top five/).waitFor();
    await archive.screenshot({path: out + "/scouting.png"});
    if (await archive.getByRole("button", {name: "Open Q&A"}).isVisible()) await click("Open Q&A");
    await archive.getByTestId("agent-chip-scouting-profile").click();
    await archive.getByTestId("agent-answer-summary").filter({hasText: "No opponent finding"}).waitFor();
    await archive.getByText("Alpha · 36 archived maps before filters").waitFor();
    await archive.getByText("Attach Rumble observation").click();
    const finding = archive.getByRole("article", {name:"Game 1 · Rumble access"});
    assert.equal(await finding.getByLabel("Decision effect").inputValue(), "");
    await finding.getByLabel("Decision effect").selectOption("REOPENS");
    await finding.getByLabel("Plan assumption").fill("Prepare a top lane answer to the early pick");
    await finding.getByRole("button",{name:"Attach to plan assumption"}).click();
    await finding.getByText("Attached",{exact:true}).waitFor();
    await archive.getByTestId("agent-chip-scouting-profile").click();
    await archive.locator("#strategic-agent-panel .kr-next-step").filter({hasText:"Prepare a top lane answer"}).waitFor();
    await click("Test Rumble in plan");
    await archive.getByRole("button", {name: "Compare legal branches"}).waitFor();
    assert.equal(await archive.locator('select[name="required_pick"]').inputValue(),"Rumble");
    const linked = archive.getByRole("region",{name:"Attached scouting assumptions"});
    await linked.getByText(/Game 1 · Rumble picked 12\/12 overall/).waitFor();
    assert.match(await linked.innerText(), /12\/12.*first team pick · 12\/12/i);
    assert.equal(await linked.locator("time[datetime]").count(), 2);
    await linked.evaluate(el=>el.scrollIntoView({block:"start"}));
    await archive.screenshot({path:out + "/coach-evidence.png"});
    await archive.keyboard.press("Control+k");
    const palette = archive.getByRole("dialog",{name:"Command palette"});
    await palette.getByLabel("Filter views and actions").fill("Draft Forge");
    await archive.keyboard.press("Enter");
    const forge = archive.getByRole("region", {name:"Draft Forge workbench"});
    await forge.getByText("Series opponent history").waitFor();
    assert.equal(await forge.getByLabel("Scouting opponent team").inputValue(), "team-alpha");
    const mode = forge.getByRole("combobox",{name:"Opponent", exact:true});
    await mode.selectOption("NONE");
    await archive.keyboard.press("Escape");
    assert.equal(await mode.inputValue(),"WORKSPACE_SCOUTING");
    await mode.selectOption("NONE");
    await archive.getByRole("button",{name:"Use general meta",exact:true}).click();
    await forge.getByText("General meta · No opponent").waitFor();
    console.log("PASS · role reserves, sample, reveal, Q&A and shortlist handoff");
  }
  assert.deepEqual(errors, []);
  console.log("PASS · coach practice, preview, discard, undo, startup profiles, viewport and assessment");
} finally {
  await browser.close();
}
