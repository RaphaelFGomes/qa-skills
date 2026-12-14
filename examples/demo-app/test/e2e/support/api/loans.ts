import type { APIRequestContext } from '@playwright/test';

/** A loan, as the API returns it (openapi.json, schema Loan). */
export type Loan = {
  id: string;
  book: { id: string; title: string | null; author: string | null };
  memberId: string;
  borrowedOn: string;
  dueOn: string;
  renewals: number;
  renewalsLeft: number;
  returnedOn: string | null;
  fine: number;
  status: 'active' | 'returned';
  overdue: boolean;
  overdueDays: number;
};

/** The loans endpoints (openapi.json, tags "loans" and "test hooks"). */
export class LoansApi {
  private readonly request: APIRequestContext;

  constructor(request: APIRequestContext) {
    this.request = request;
  }

  /**
   * GET /api/loans, every page: the member's own loans, or everyone's for a librarian. Active loans
   * unless `query` sets `status`.
   */
  async getLoans(query: Record<string, string> = {}): Promise<Loan[]> {
    const loans: Loan[] = [];
    for (let page = 1; ; page += 1) {
      const params: Record<string, string | number> = { ...query, page, pageSize: 100 };
      const { data, meta } = await (await this.request.get('/api/loans', { params })).json();
      loans.push(...data);
      if (page * meta.pageSize >= meta.total) return loans;
    }
  }

  /** POST /api/loans */
  async postLoan(bookId: string): Promise<Loan> {
    return (await this.request.post('/api/loans', { data: { bookId } })).json();
  }

  /** POST /api/loans/{id}/renew */
  async postLoanRenew(loanId: string): Promise<Loan> {
    return (await this.request.post(`/api/loans/${encodeURIComponent(loanId)}/renew`)).json();
  }

  /** POST /api/loans/{id}/return */
  async postLoanReturn(loanId: string): Promise<Loan> {
    return (await this.request.post(`/api/loans/${encodeURIComponent(loanId)}/return`)).json();
  }

  /** POST /api/test/loans/{id}/age (DEMO_TEST_MODE=1): moves the loan `days` into the past. */
  async postTestLoanAge(loanId: string, days: number): Promise<Loan> {
    return (await this.request.post(`/api/test/loans/${encodeURIComponent(loanId)}/age`, { data: { days } })).json();
  }
}
