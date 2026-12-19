import { test as base } from '@playwright/test';
import { CartPage } from './pages/cart-page';

type PageFixtures = {
  cartPage: CartPage;
};

/** One fixture per page object, so a test asks for the pages it drives. */
export const test = base.extend<PageFixtures>({
  cartPage: async ({ page }, use) => {
    await use(new CartPage(page));
  },
});
