import { test, type Locator, type Page, type Response } from '@playwright/test';

/**
 * The coupon form of the cart page. A component object: it finds everything inside its own root,
 * so the same class works wherever the form appears.
 */
export class CouponForm {
  readonly input: Locator;
  readonly applyButton: Locator;
  readonly error: Locator;

  constructor(
    private readonly page: Page,
    readonly root: Locator,
  ) {
    this.input = root.getByLabel('Coupon code'); // PLACEHOLDER: locators seen in the app
    this.applyButton = root.getByRole('button', { name: 'Apply' });
    this.error = root.getByRole('alert').describe('Coupon error');
  }

  /** Applies a code and returns the API's answer, whatever its status: the wait starts before the click. */
  async apply(code: string): Promise<Response> {
    return test.step(
      'Apply a coupon',
      async () => {
        const answer = this.page.waitForResponse(
          (r) => r.url().includes('/coupon') && r.request().method() === 'POST', // PLACEHOLDER
        );
        await this.input.fill(code);
        await this.applyButton.click();
        return answer;
      },
      { box: true, params: { code } },
    );
  }
}
