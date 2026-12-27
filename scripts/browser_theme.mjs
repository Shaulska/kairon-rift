// SPDX-License-Identifier: AGPL-3.0-only
import { createRequire } from 'node:module';

const { expect } = createRequire(new URL('../frontend/package.json', import.meta.url))('@playwright/test');
const toggle = page => page.getByRole('button', { name: 'Dark theme', exact: true });

export async function expectTheme(page, theme) {
  await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
  await expect(toggle(page)).toHaveAttribute('aria-pressed', String(theme === 'dark'));
}

export async function setTheme(page, theme) {
  if (await page.locator('html').getAttribute('data-theme') !== theme) await toggle(page).click();
  await expectTheme(page, theme);
}
