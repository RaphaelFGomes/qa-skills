// The books a spec creates for itself (POST /api/books, as the librarian), so that their copies are known.
import type { Book, BookInput } from '../types';
import { listLoans } from './loans';

/** The books a spec created, by title. */
export type BooksByTitle = Record<string, Book>;

/** The book titled `title` among those the spec created. */
export function seeded(books: BooksByTitle, title: string): Book {
  const book = books[title];
  if (!book) throw new Error(`The spec created no book titled '${title}': add it to seedBooks.`);
  return book;
}

/**
 * Deletes the books with these titles and ISBNs. A book with copies on loan can't be deleted: run it after
 * cleanupMembers, which returns the spec's members' loans, and any copy still out (a borrow the API should have
 * refused) is returned by the librarian first, who may return any loan. Safe when nothing exists.
 */
export function cleanupBooks(books: readonly BookInput[]): void {
  for (const { title, isbn } of books) {
    cy.apiGetBooks({ q: title, pageSize: '100' }, { expected: [200] }).then((found) => {
      for (const book of found.body.data.filter((candidate) => candidate.isbn === isbn)) {
        if (book.available < book.copies) {
          listLoans({ status: 'active' }).then((loans) => {
            for (const loan of loans.filter((candidate) => candidate.book.id === book.id)) {
              cy.apiPostLoanReturn(loan.id, { expected: [200] });
            }
          });
        }
        cy.apiDeleteBook(book.id, { expected: [204, 404] });
      }
    });
  }
}

/** Creates the books as the librarian, in order, and yields them as the API returned them, by title. Fails loudly. */
export function seedBooks(books: readonly BookInput[]): Cypress.Chainable<BooksByTitle> {
  const created: BooksByTitle = {};
  for (const book of books) {
    cy.apiPostBook(book, { expected: [201] }).then((response) => {
      created[book.title] = response.body;
    });
  }
  return cy.wrap(created, { log: false });
}
