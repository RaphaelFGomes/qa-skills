import type { Locator, Page, Response } from '@playwright/test';
import { LibraryPage } from './library-page';

/** A book's page: `/books/{id}` (src/views.js, bookPage). */
export class BookPage extends LibraryPage {
  readonly title: Locator;
  readonly availability: Locator;
  readonly borrowButton: Locator;

  constructor(page: Page) {
    super(page);
    const detail = page.getByTestId('book-detail');
    this.title = detail.getByTestId('book-title');
    this.availability = detail.getByTestId('availability');
    this.borrowButton = detail.getByTestId('borrow-button');
  }

  async goto(bookId: string) {
    await this.page.goto(`/books/${encodeURIComponent(bookId)}`);
    await this.title.waitFor();
  }

  /** Clicks Borrow. Resolves with the response of POST /api/loans. */
  async borrow(): Promise<Response> {
    const response = this.waitForPost('/api/loans');
    await this.borrowButton.click();
    return response;
  }
}
