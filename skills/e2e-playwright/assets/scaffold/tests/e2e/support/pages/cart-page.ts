import { test, type Locator, type Page } from '@playwright/test';
import { CouponForm } from '../components/coupon-form';

/** The cart page: its locators and user-level actions. Assertions stay in the specs. */
export class CartPage {
  readonly couponForm: CouponForm;
  readonly total: Locator;

  constructor(private readonly page: Page) {
    // Assign in the constructor: since 1.65 a field initializer cannot read `this.page`.
    this.couponForm = new CouponForm(page, page.getByRole('region', { name: 'Coupon' })); // PLACEHOLDER
    this.total = page.getByTestId('cart-total').describe('Cart total'); // PLACEHOLDER
  }

  async goto(cartId: string): Promise<void> {
    await test.step(
      'Open the cart',
      async () => {
        await this.page.goto(`/cart/${encodeURIComponent(cartId)}`); // PLACEHOLDER: the app's route
        await this.total.waitFor();
      },
      { box: true, params: { cartId } },
    );
  }
}
