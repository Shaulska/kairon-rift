// Run with the loopback URL of a fictional, activated map containing an audited undo.
// Only read the fixture. Link navigation must not issue a workspace command.
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const { chromium, expect } = createRequire(new URL("../../frontend/package.json", import.meta.url))("@playwright/test");
const url = new URL(process.argv[2]);
assert.equal(url.hostname, "127.0.0.1");
const workspace = url.searchParams.get("workspace");
assert.ok(workspace);
const browser = await chromium.launch();
try {
  const page = await browser.newPage({ reducedMotion: "reduce" });
  const writes = [];
  await page.route("**/*", route => {
    const request = route.request();
    if (new URL(request.url()).origin !== url.origin) return route.abort();
    if (request.method() === "GET") return route.continue();
    writes.push(request.method());
    return route.abort();
  });
  const snapshot = async () => {
    const response = await page.request.get(url.origin + "/v1/workspaces/" + encodeURIComponent(workspace) + "/snapshot");
    assert.equal(response.status(), 200);
    return response.json();
  };
  const initial = await snapshot();
  const entries = initial.staff_action_history;
  const correction = entries.find(row => row.kind === "DRAFT_CORRECTION" && row.decision_state === "CORRECTED");
  const parent = entries.find(row => row.action_id === correction?.parent_action_id);
  assert.equal(parent?.decision_state, "CONFIRMED");
  for (const view of ["strategy", "review"]) {
    url.searchParams.set("view", view);
    await page.goto(url.href);
    const history = page.locator(".kr-staff-history");
    await history.locator("summary").first().press("Enter");
    const link = history.getByRole("link", { name: "Corrects " + parent.action_id, exact: true });
    const id = "staff-action-" + parent.action_id;
    await expect(link).toHaveAttribute("href", "#" + id);
    await link.press("Enter");
    const target = history.locator("li:target");
    await expect(target).toHaveAttribute("id", id);
    await expect(target).toBeFocused();
    await expect(target).toBeInViewport();
    await expect(target).toContainText(parent.summary);
    assert.deepEqual(await snapshot(), initial);
  }
  assert.deepEqual(writes, []);
  console.log("PASS Plan and Review correction links, keyboard focus and unchanged snapshot");
} finally {
  await browser.close();
}
