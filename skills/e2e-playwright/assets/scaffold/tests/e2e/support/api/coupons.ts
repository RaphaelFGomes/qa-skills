import type { APIRequestContext } from '@playwright/test';

/** A coupon as the API takes and returns it. PLACEHOLDER: the app's real fields. */
export type Coupon = { code: string; type: string; value: number; active: boolean };

/**
 * The coupons API, used to set up and clean up test data. PLACEHOLDER: the app's real endpoints.
 * Methods are named after the HTTP verb and the entity.
 */
export class CouponsApi {
  constructor(private readonly request: APIRequestContext) {}

  async postCoupon(coupon: Coupon): Promise<Coupon> {
    const res = await this.request.post<Coupon>('coupons', { data: coupon }); // throws on non-2xx
    return res.json();
  }

  async deleteCoupon(code: string): Promise<void> {
    const res = await this.request.delete(`coupons/${encodeURIComponent(code)}`, { failOnStatusCode: false });
    if (!res.ok() && res.status() !== 404) {
      throw new Error(`deleteCoupon(${code}) failed: ${res.status()} ${await res.text()}`);
    }
  }
}
