import { test as base } from '@playwright/test';
import { CartsApi, type Cart, type CartSeed } from './api/carts';
import { newApiContext } from './api/client';
import { CouponsApi, type Coupon } from './api/coupons';
import { requireEnv } from './env';
import { uniqueId } from './unique';

/** What a spec seeds, read from its data file: `test.use({ seed: data.seed })`. */
export type Seed = {
  cart?: CartSeed;
  coupons?: Coupon[];
};

/** The coupons a test created. `code()` maps a data-file code to the one created for this test. */
export type SeededCoupons = {
  code(dataCode: string): string;
};

type DataOptions = {
  seed: Seed;
};

type DataFixtures = {
  /** A cart of the signed-in shopper, created before the test and deleted after it. */
  cart: Cart;
  /** The spec's seed coupons, created before the test and deleted after it. */
  coupons: SeededCoupons;
};

type WorkerFixtures = {
  /** The coupons API with the token that may change test data. One per worker. */
  couponsApi: CouponsApi;
};

/**
 * Test data, set up through the API. A test asks for the fixtures it needs; each one creates its
 * records first and deletes them after the test, even when the test fails.
 */
export const test = base.extend<DataOptions & DataFixtures, WorkerFixtures>({
  seed: [{}, { option: true }],

  couponsApi: [
    async ({}, use) => {
      const request = await newApiContext(requireEnv('API_TOKEN'));
      await use(new CouponsApi(request));
      await request.dispose();
    },
    { scope: 'worker' },
  ],

  coupons: async ({ seed, couponsApi }, use, testInfo) => {
    const created = new Map<string, string>();
    for (const coupon of seed.coupons ?? []) {
      const code = uniqueId(coupon.code, testInfo);
      await couponsApi.deleteCoupon(code); // a leftover from an aborted run
      await couponsApi.postCoupon({ ...coupon, code });
      created.set(coupon.code, code);
    }
    await use({ code: (dataCode) => created.get(dataCode) ?? dataCode }); // unseeded codes pass through
    for (const code of created.values()) await couponsApi.deleteCoupon(code);
  },

  cart: async ({ seed, page }, use) => {
    if (!seed.cart) throw new Error('This test needs a cart: add seed.cart to the spec data file.');
    const carts = new CartsApi(page.request);
    const cart = await carts.postCart(seed.cart);
    await use(cart);
    await carts.deleteCart(cart.id);
  },
});
