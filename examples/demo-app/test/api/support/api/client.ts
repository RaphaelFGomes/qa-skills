import type { APIRequestContext } from '@playwright/test';
import { AccountsApi } from './accounts';
import { BooksApi } from './books';
import { FinesApi } from './fines';
import { LoansApi } from './loans';
import { TestHooksApi } from './test-hooks';

/**
 * The one HTTP layer of the API tests: every request a test or a setup helper sends goes through here.
 * Methods return the response as it is and never throw on an error status, so tests can assert on it.
 */
export class ApiClient {
  readonly accounts: AccountsApi;
  readonly books: BooksApi;
  readonly loans: LoansApi;
  readonly fines: FinesApi;
  readonly testHooks: TestHooksApi;

  constructor(request: APIRequestContext) {
    this.accounts = new AccountsApi(request);
    this.books = new BooksApi(request);
    this.loans = new LoansApi(request);
    this.fines = new FinesApi(request);
    this.testHooks = new TestHooksApi(request);
  }
}
