import type { Locator, Page } from '@playwright/test';

/** Presses Tab until `target` has focus, as a keyboard user would. Fails when Tab never gets there. */
export async function tabTo(page: Page, target: Locator, maxPresses = 100): Promise<void> {
  for (let presses = 1; presses <= maxPresses; presses += 1) {
    await page.keyboard.press('Tab');
    if (await target.evaluate((element) => element === document.activeElement)) return;
  }
  throw new Error(`Tab did not reach the control after ${maxPresses} presses.`);
}
