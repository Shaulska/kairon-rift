// Local visual and behavioral checks. Requires an isolated development database.
import {createRequire} from "node:module";
import {mkdir} from "node:fs/promises";
import assert from "node:assert/strict";

const {chromium} = createRequire(new URL("../frontend/package.json", import.meta.url))("@playwright/test");
const origin = "http://127.0.0.1:" + (process.env.KAIRON_TEST_PORT || "8143");
const browser = await chromium.launch({executablePath: process.env.RIFT_BROWSER_EXECUTABLE});
const out = ".test-artifacts/coach";
await mkdir(out, {recursive: true});
try {
  const page = await browser.newPage({viewport: {width: 1366, height: 768}});
  page.setDefaultTimeout(6000);
  const errors = [];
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
  // Regression WF-123: clicking Meta & Intel before opening a series must open Meta & patches, not Pro SoloQ & Scrims.
  await page.locator("aside button").filter({hasText: /^Meta & Intel$/}).click();
  await page.getByRole("heading", {name: "Meta & patches", exact: true}).waitFor();
  await page.locator("aside button").filter({hasText: /^Match Series$/}).click();
  await button("Start Game 2 practice").waitFor();
  assert(await button("Start Game 2 practice").evaluate(el => {
    const box = el.getBoundingClientRect();
    return el.contains(document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2));
  }), "practice button is clipped");
  await button("Start Game 2 practice").click();
  await button("Assess a series plan").waitFor();
  // Regression WF-123: Step 4 Review & Carry during Map 2 DRAFT must hide Draft workspace ([hidden] honored) and show ReviewPanel.
  await page.getByRole("button", {name: /4\.\s*Review & Carry/}).click();
  await page.getByRole("heading", {name: "Series review", exact: true}).waitFor();
  assert.equal(await page.getByRole("searchbox", {name: "Search draft champions"}).isVisible(), false, "hidden draft leaked into review");
  await button("1. Draft").click();
  await button("Assess a series plan").waitFor();
  // Regression WF-123: clicking Ask Kairon in topbar when below the fold scrolls to the panel instead of collapsing it off-screen.
  await page.locator("header").getByRole("button", {name: "Ask Kairon", exact: true}).click();
  await page.waitForTimeout(350);
  assert.ok(await page.locator("#strategic-agent-panel").evaluate(el => el.getBoundingClientRect().top < innerHeight), "Ask Kairon did not scroll into view");
  await page.evaluate(() => { const m = document.querySelector(".main-content"); if (m) m.scrollTop = 0; });
  const search = page.getByRole("searchbox", {name: "Search draft champions"});
  await page.getByTestId("carried-notes-banner").getByText(/Bot could not move/).waitFor();
  await snap("draft");
  await button("Create task").click();
  assert.equal(await page.getByLabel("Task phase").inputValue(), "Map 1 review · 05:20");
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
  page.once("dialog", dialog => dialog.accept());
  await button("Undo last turn").click();
  await button("Assess a series plan").waitFor();
  const theme = button("Dark theme");
  const verifyTheme = async (value) => {
    assert.equal(await theme.innerText(), "");
    assert.equal(await theme.locator("svg").count(), 1);
    assert.equal(await theme.getAttribute("aria-pressed"), String(value === "dark"));
    assert.equal(await page.locator("html").getAttribute("data-theme"), value);
  };
  await verifyTheme("light");
  await theme.click();
  await verifyTheme("dark");
  await theme.press("Space");
  await verifyTheme("light");
  await theme.click();
  await verifyTheme("dark");
  await snap("dark");
  await page.setViewportSize({width: 390, height: 844});
  const themeSize = await theme.boundingBox();
  assert.ok(themeSize.width >= 44 && themeSize.height >= 44);
  await snap("phone");
  await page.setViewportSize({width: 1366, height: 768});
  await button("Assess a series plan").click();
  await button("Compare legal branches").waitFor();
  await snap("intent");
  await page.locator('input[name="objective"]').fill("Reserve a second top pick for the next map");
  await button("1. Draft").click();
  await button("Assess a series plan").click();
  assert.equal(await page.locator('input[name="objective"]').inputValue(),"Reserve a second top pick for the next map");
  await button("Compare legal branches").click();
  await button("Return to manual draft").waitFor();
  assert.equal(await page.locator(".kr-spent .champ-portrait").count(),20);
  await snap("branches");
  await page.getByRole("button", {name: /Use Map 1 note/}).click();
  assert.equal(await page.getByLabel("Task phase").inputValue(), "Map 1 review · 05:20");
  assert.match(await page.getByLabel("Task trigger").inputValue(), /Bot could not move/);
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
    await archive.getByText("Test against the most recent Game 1").click();
    await click("Reveal actual picks");
    await archive.getByText(/in the earlier top five/).waitFor();
    await archive.screenshot({path: out + "/scouting.png"});
    if (await archive.getByRole("button", {name: "Open Q&A"}).isVisible()) await click("Open Q&A");
    await archive.getByTestId("agent-chip-scouting-profile").click();
    await archive.getByTestId("agent-answer-summary").filter({hasText: "No opponent finding"}).waitFor();
    await archive.getByText("Alpha · 36 archived maps before filters").waitFor();
    const finding = archive.locator(".scouting-finding").first();
    await finding.getByLabel("Plan assumption").fill("Prepare a top lane answer to the early pick");
    await finding.getByRole("button",{name:"Attach to plan assumption"}).click();
    await finding.getByText("Attached",{exact:true}).waitFor();
    await archive.getByTestId("agent-chip-scouting-profile").click();
    await archive.locator("#strategic-agent-panel .kr-next-step").filter({hasText:"Prepare a top lane answer"}).waitFor();
    await click("Test Rumble in plan");
    await archive.getByRole("button", {name: "Compare legal branches"}).waitFor();
    assert.equal(await archive.locator('select[name="required_pick"]').inputValue(),"Rumble");
    console.log("PASS · role reserves, sample, reveal, Q&A and shortlist handoff");
  }
  assert.deepEqual(errors, []);
  console.log("PASS · coach practice, preview, discard, undo, themes, viewport and assessment");
} finally {
  await browser.close();
}
