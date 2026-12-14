import type { Locator, Page, Response } from '@playwright/test';
import { LibraryPage } from './library-page';

/** One book on the catalog (src/views.js, catalogPage: the book-card item). */
export class BookCard {
  readonly root: Locator;
  readonly availability: Locator;
  readonly borrowButton: Locator;

  constructor(root: Locator) {
    this.root = root;
    this.availability = root.getByTestId('availability');
    this.borrowButton = root.getByTestId('borrow-button');
  }
}

/** The catalog: `/`, with the search filters in the query string. */
export class CatalogPage extends LibraryPage {
  readonly resultsCount: Locator;
  readonly cards: Locator;
  readonly availability: Locator;

  constructor(page: Page) {
    super(page);
    this.resultsCount = page.getByTestId('results-count');
    this.cards = page.getByTestId('book-card');
    this.availability = this.cards.getByTestId('availability');
  }

  /** Opens the catalog, for example `goto({ q: 'Glass Garden' })` to show one book. */
  async goto(query: Record<string, string> = {}) {
    const search = new URLSearchParams(query).toString();
    await this.page.goto(search ? `/?${search}` : '/');
    await this.resultsCount.waitFor();
  }

  /** The card of the book with this exact title (its title link). */
  card(title: string): BookCard {
    const link = this.page.getByRole('link', { name: title, exact: true });
    return new BookCard(this.cards.filter({ has: link }).describe(`Book card: ${title}`));
  }

  /** Clicks the book's Borrow button. Resolves with the response of POST /api/loans. */
  async borrow(title: string): Promise<Response> {
    const response = this.waitForPost('/api/loans');
    await this.card(title).borrowButton.click();
    return response;
  }
}
