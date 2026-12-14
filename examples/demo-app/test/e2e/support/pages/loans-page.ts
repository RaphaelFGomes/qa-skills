import type { Locator, Page, Response } from '@playwright/test';
import { LibraryPage } from './library-page';

/** One row of My loans (src/views.js, loansPage: the loan-row item). */
export class LoanRow {
  readonly root: Locator;
  readonly dueDate: Locator;
  readonly renewalsLeft: Locator;
  readonly overdueBadge: Locator;
  readonly onTimeBadge: Locator;
  readonly renewButton: Locator;
  readonly returnButton: Locator;

  constructor(root: Locator) {
    this.root = root;
    this.dueDate = root.getByTestId('loan-due-date');
    this.renewalsLeft = root.getByTestId('renewals-left');
    this.overdueBadge = root.getByTestId('overdue-badge');
    this.onTimeBadge = root.getByTestId('on-time-badge');
    this.renewButton = root.getByTestId('renew-button');
    this.returnButton = root.getByTestId('return-button');
  }
}

/** My loans: `/loans`, a member's books on loan and unpaid fines. */
export class LoansPage extends LibraryPage {
  readonly finesTotal: Locator;
  readonly payFinesButton: Locator;
  readonly emptyMessage: Locator;
  readonly rows: Locator;
  readonly titles: Locator;
  readonly dueDates: Locator;
  readonly renewalsLeft: Locator;

  constructor(page: Page) {
    super(page);
    this.finesTotal = page.getByTestId('fines-total').describe('Unpaid fines');
    this.payFinesButton = page.getByTestId('pay-fines-button');
    this.emptyMessage = page.getByTestId('empty-loans');
    this.rows = page.getByTestId('loan-row');
    this.titles = this.rows.getByTestId('loan-title');
    this.dueDates = this.rows.getByTestId('loan-due-date');
    this.renewalsLeft = this.rows.getByTestId('renewals-left');
  }

  async goto() {
    await this.page.goto('/loans');
    await this.finesTotal.waitFor();
  }

  /** The row of the book with this exact title (its title link). */
  row(title: string): LoanRow {
    const link = this.page.getByRole('link', { name: title, exact: true });
    return new LoanRow(this.rows.filter({ has: link }).describe(`Loan: ${title}`));
  }

  /** Clicks Renew on the book's row. Resolves with the response of POST /api/loans/{id}/renew. */
  async renew(title: string): Promise<Response> {
    const response = this.waitForPost(/^\/api\/loans\/[^/]+\/renew$/);
    await this.row(title).renewButton.click();
    return response;
  }

  /** Clicks Return on the book's row. Resolves with the response of POST /api/loans/{id}/return. */
  async returnBook(title: string): Promise<Response> {
    const response = this.waitForPost(/^\/api\/loans\/[^/]+\/return$/);
    await this.row(title).returnButton.click();
    return response;
  }

  /** Clicks Pay fines. Resolves with the response of POST /api/members/me/fines/pay. */
  async payFines(): Promise<Response> {
    const response = this.waitForPost('/api/members/me/fines/pay');
    await this.payFinesButton.click();
    return response;
  }
}
