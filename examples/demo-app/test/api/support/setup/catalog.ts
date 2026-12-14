import { expect } from '@playwright/test';
import type { ApiClient } from '../api/client';
import type { Book, BookInput } from '../api/types';
import { listLoans } from './loans';

/** The book titled `title` among the books a test seeded. */
export function bookTitled(books: readonly Book[], title: string): Book {
  const book = books.find((candidate) => candidate.title === title);
  if (!book) throw new Error(`The test seeded no book titled '${title}'`);
  return book;
}

/** The copies of a book on the shelf now (GET /api/books/{id}). */
export async function availableCopies(api: ApiClient, bookId: string): Promise<number> {
  const res = await api.books.getBook(bookId);
  await expect(res, `read the book ${bookId}`).toBeOK();
  return (await res.json()).available;
}

/** Creates the books as the librarian, in order, and returns them as the API does. Fails loudly. */
export async function createBooks(librarian: ApiClient, books: readonly BookInput[]): Promise<Book[]> {
  const created: Book[] = [];
  for (const book of books) {
    const res = await librarian.books.postBook(book);
    await expect(res, `seed the book ${book.title}`).toBeOK();
    created.push(await res.json());
  }
  return created;
}

/**
 * Deletes the books with these ISBNs, found by their title. A book with copies on loan can't be deleted,
 * so their loans are returned first (a librarian may return any loan). Safe when nothing exists.
 */
export async function cleanupBooks(librarian: ApiClient, books: readonly BookInput[]): Promise<void> {
  for (const seed of books) {
    const found = await librarian.books.getBooks({ q: seed.title, pageSize: 100 });
    await expect(found, `find the books titled ${seed.title}`).toBeOK();
    for (const book of (await found.json()).data.filter((candidate) => candidate.isbn === seed.isbn)) {
      for (const loan of (await listLoans(librarian)).filter((candidate) => candidate.book.id === book.id)) {
        const back = await librarian.loans.postLoanReturn(loan.id);
        expect([200, 409], `return ${book.title} (409: already returned)`).toContain(back.status());
      }
      const deleted = await librarian.books.deleteBook(book.id);
      expect([204, 404], `delete ${book.title}`).toContain(deleted.status());
    }
  }
}
