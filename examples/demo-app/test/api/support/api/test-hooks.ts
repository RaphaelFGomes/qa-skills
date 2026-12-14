import type { APIRequestContext } from '@playwright/test';
import type { Loan } from './types';

/**
 * The test hooks (openapi.json, tag "test hooks"), there only when the app runs with DEMO_TEST_MODE=1.
 * POST /api/test/reset is left out on purpose: it wipes the data of every test running in parallel.
 */
export class TestHooksApi {
  private readonly request: APIRequestContext;

  constructor(request: APIRequestContext) {
    this.request = request;
  }

  /** POST /api/test/loans/{id}/age: moves the loan `days` into the past, as if it had been borrowed then */
  postTestLoanAge(id: string, body: object) {
    return this.request.post<Loan>(`api/test/loans/${encodeURIComponent(id)}/age`, { data: body });
  }
}
