import type { APIRequestContext } from '@playwright/test';
import type { Fines, FinesPayment } from './types';

/** The signed-in member's fines (openapi.json, tag "loans", paths /api/members/me/fines). */
export class FinesApi {
  private readonly request: APIRequestContext;

  constructor(request: APIRequestContext) {
    this.request = request;
  }

  /** GET /api/members/me/fines */
  getMyFines() {
    return this.request.get<Fines>('api/members/me/fines');
  }

  /** POST /api/members/me/fines/pay */
  postMyFinesPay() {
    return this.request.post<FinesPayment>('api/members/me/fines/pay');
  }
}
