import type { APIRequestContext } from '@playwright/test';

/** What a new cart holds, ready to send. PLACEHOLDER: the app's real fields. */
export type CartSeed = { items: { sku: string; quantity: number }[] };

/** A cart as the API returns it. */
export type Cart = { id: string };

/**
 * The signed-in shopper's own cart API. It takes the page's request context, which shares the
 * browser's session cookies, so the cart belongs to the user the browser is signed in as.
 * PLACEHOLDER: the app's real endpoints.
 */
export class CartsApi {
  constructor(private readonly request: APIRequestContext) {}

  async postCart(cart: CartSeed): Promise<Cart> {
    const res = await this.request.post<Cart>('/api/carts', { data: cart, failOnStatusCode: true });
    return res.json();
  }

  async deleteCart(id: string): Promise<void> {
    const res = await this.request.delete(`/api/carts/${encodeURIComponent(id)}`);
    if (!res.ok() && res.status() !== 404) {
      throw new Error(`deleteCart(${id}) failed: ${res.status()} ${await res.text()}`);
    }
  }
}
