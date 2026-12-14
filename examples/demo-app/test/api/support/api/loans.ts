import type { APIRequestContext } from '@playwright/test';
import type { Loan, Page, Query } from './types';

/** The loan endpoints (openapi.json, tag "loans"). */
export class LoansApi {
  private readonly request: APIRequestContext;

  constructor(request: APIRequestContext) {
    this.request = request;
  }

  /** GET /api/loans: one page of the caller's loans, or of everyone's for a librarian */
  getLoans(params?: Query) {
    return this.request.get<Page<Loan>>('api/loans', { params });
  }

  /** GET /api/loans/{id} */
  getLoan(id: string) {
    return this.request.get<Loan>(`api/loans/${encodeURIComponent(id)}`);
  }

  /** POST /api/loans: borrow a book */
  postLoan(body: object) {
    return this.request.post<Loan>('api/loans', { data: body });
  }

  /** POST /api/loans/{id}/renew */
  postLoanRenew(id: string) {
    return this.request.post<Loan>(`api/loans/${encodeURIComponent(id)}/renew`);
  }

  /** POST /api/loans/{id}/return */
  postLoanReturn(id: string) {
    return this.request.post<Loan>(`api/loans/${encodeURIComponent(id)}/return`);
  }
}
