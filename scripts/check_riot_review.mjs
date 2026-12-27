// SPDX-License-Identifier: AGPL-3.0-only
// Anonymous public routes only. No live credentials, player data or changes.
import { expectTheme, setTheme } from "./browser_theme.mjs";
import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
import { createRequire } from "node:module";
import path from "node:path";
const { chromium, expect } = createRequire(new URL("../frontend/package.json", import.meta.url))("@playwright/test");
const base = new URL(process.argv[2]).origin;
assert.equal(new URL(base).protocol, "https:");
const local = new URL(base).hostname === "127.0.0.1";
const folder = process.argv[3] ?? ".test-artifacts/riot-review";
await mkdir(folder, { recursive: true });
const browser = await chromium.launch({ executablePath: process.env.RIFT_BROWSER_EXECUTABLE });
const errors = [];
try {
  const page = await browser.newPage({ ignoreHTTPSErrors: local, reducedMotion: "reduce" });
  page.setDefaultTimeout(10000);
  page.on("pageerror", error => errors.push(error.name));
  page.on("response", response => {
    if (response.status() >= 400) errors.push([response.status(), new URL(response.url()).pathname]);
  });
  page.on("request", request => {
    const { origin, pathname } = new URL(request.url());
    if (origin !== base || (pathname.startsWith("/v1/") && new URL(page.url()).pathname !== "/")) {
      errors.push("Unexpected external or workspace request " + pathname);
    }
  });
  const link = name => page.getByRole("link", { name, exact: true });
  const button = name => page.getByRole("button", { name, exact: true });
  const notice = "Kairon Rift isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.";
  const access = page.getByRole("navigation", { name: "Workspace access" });
  const pages = { overview: "Product tour", privacy: "Privacy Policy", terms: "Terms of Service" };
  async function checkLayout(name, size, theme) {
    await page.setViewportSize({ width: size, height: 900 });
    await setTheme(page, theme);
    await page.evaluate(() => document.fonts.ready);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    assert.ok(overflow <= 1, [name, size, theme, overflow].join(" "));
    if (size === 1440 || size === 360) {
      await page.screenshot({ fullPage: true, path: path.join(folder, [name, size, theme].join("-") + ".png") });
    }
  }
  await page.goto(base + "/");
  await expectTheme(page, "dark");
  await expect(page.getByRole("heading", { name: "Clash & 5-Stack", exact: true })).toBeVisible();
  await expect(page.locator(".clash-risk").first()).toHaveText("Critical gap");
  await expect(button("Team sign-in")).toBeVisible();
  await expect(button("Meta & Intel")).toBeVisible();
  await button("Meta & Intel").click();
  await expect(page.getByRole("heading", { name: "Meta & patches", exact: true }).first()).toBeVisible();
  await expect(page.locator(".kb").first()).toBeVisible();
  assert.deepEqual(errors, []);
  console.log("PASS anonymous Free Tier, Clash & 5-Stack, Meta and Team sign-in");
  await page.goto(base + "/?signin=1");
  await expect(button("Sign in")).toBeEnabled();
  for (const [slug, title] of Object.entries(pages)) await expect(link(title)).toHaveAttribute("href", "/" + slug + "/");
  for (const width of [1440, 360, 320]) {
    for (const theme of ["light", "dark"]) await checkLayout("login", width, theme);
  }
  for (const name of ["Accept invite", "Recover & Reset", "Sign in"]) {
    await page.getByRole("tab", { name, exact: true }).click();
    await expect(link("Terms of Service")).toBeVisible();
  }
  await link("Product tour").focus();
  await page.keyboard.press("Enter");
  for (const [slug, title] of Object.entries(pages)) {
    const url = base + "/" + slug + "/";
    if (slug !== "overview") await page.getByRole("navigation", { name: "Product information" }).getByText(title, { exact: true }).click();
    await expect(page).toHaveURL(url);
    await page.reload();
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    for (const host of [access, ...(slug === "overview" ? [page.locator(".kr-intro")] : [])]) {
      await expect(host.getByRole("link", { name: "Open Free Clash & Meta Workspace", exact: true })).toHaveAttribute("href", "/");
      await expect(host.getByRole("link", { name: "Team sign-in", exact: true })).toHaveAttribute("href", "/?signin=1");
    }
    await expect(page.locator("main a[href^='mailto:']")).toHaveCount(1);
    await expect(page.locator("main a[href^='mailto:']")).toHaveAttribute("href", "mailto:support@kairon-rift.com");
    await expect(page.locator(".legal-notice")).toHaveText(notice);
    for (const width of [1440, 820, 390, 360, 320]) {
      for (const theme of ["light", "dark"]) await checkLayout(slug, width, theme);
    }
    await page.setViewportSize({ width: 1280, height: 850 });
    await page.evaluate(() => { document.documentElement.style.zoom = "200%"; });
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await page.evaluate(() => { document.documentElement.style.zoom = ""; });
    if (slug === "overview") {
      await expect(page.locator("#practice")).toContainText("Fictional data");
      await expect(page.locator(".kr-week strong")).toHaveText("6");
      const follow = page.locator("#practice summary");
      await follow.press("Enter");
      await expect(page.locator("#practice details p")).toBeVisible();
      await button("Azir").press("Space");
      await expect(button("Azir")).toHaveAttribute("aria-pressed", "true");
      await expect(page.locator(".kr-week strong")).toHaveText("1");
      await expect(page.locator("#practice details p")).toBeHidden();
      await button("Orianna").click();
      await expect(page.locator(".kr-week strong")).toHaveText("6");
    }
    console.log("PASS", slug, "direct load, keyboard navigation, both themes and reflow");
  }
  await access.getByRole("link", { name: "Team sign-in", exact: true }).click();
  await expect(page).toHaveURL(base + "/?signin=1");
  await expect(button("Sign in")).toBeVisible();
  assert.equal((await page.request.get(base + "/v1/soloq/signals")).status(), 401);
  const noJS = await browser.newPage({ javaScriptEnabled: false, ignoreHTTPSErrors: local });
  noJS.on("request", request => {
    const url = new URL(request.url());
    if (url.origin !== base || url.pathname.startsWith("/v1/")) errors.push("Unexpected JS-free request " + url.pathname);
  });
  noJS.on("response", response => {
    if (response.status() >= 400) errors.push([response.status(), new URL(response.url()).pathname]);
  });
  for (const slug of Object.keys(pages)) {
    await noJS.goto(base + "/" + slug + "/");
    await expect(noJS.locator("main h1")).toBeVisible();
    await expect(noJS.locator("main h1")).toHaveCSS("color", "rgb(248, 250, 252)");
    await expect(noJS.locator("main a[href^='mailto:']")).toBeVisible();
    await expect(noJS.locator("main a[href^='mailto:']")).toHaveCount(1);
    await expect(noJS.locator("main a[href^='mailto:']")).toHaveAttribute("href", "mailto:support@kairon-rift.com");
    await expect(noJS.locator("p.legal-notice")).toHaveText(notice);
  }
  assert.deepEqual(errors, []);
  console.log("PASS anonymous access, recovery tabs, no third-party requests, JS-free text, no page errors");
} finally {
  await browser.close();
}
