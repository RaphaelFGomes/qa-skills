// The catalog (openapi.json, tag "catalog"): one command per endpoint the API specs use. Each yields the
// response as it is (see ../request.ts). Request bodies are typed loosely on purpose.
import { send, type CallOptions } from '../request';
import type { Book, Page } from '../types';

const bookPath = (id: string) => `/api/books/${encodeURIComponent(id)}`;

Cypress.Commands.add('apiGetBooks', (query: Record<string, string> = {}, options?: CallOptions) =>
  send<Page<Book>>({ method: 'GET', url: '/api/books', qs: query }, options),
);

Cypress.Commands.add('apiGetBook', (id: string, options?: CallOptions) =>
  send<Book>({ method: 'GET', url: bookPath(id) }, options),
);

Cypress.Commands.add('apiPostBook', (body: object, options?: CallOptions) =>
  send<Book>({ method: 'POST', url: '/api/books', body }, options),
);

Cypress.Commands.add('apiDeleteBook', (id: string, options?: CallOptions) =>
  send({ method: 'DELETE', url: bookPath(id) }, options),
);

declare global {
  namespace Cypress {
    interface Chainable {
      /** GET /api/books: one page of the catalog search. @example cy.apiGetBooks({ q: book.title }) */
      apiGetBooks(query?: Record<string, string>, options?: CallOptions): Chainable<Response<Page<Book>>>;
      /** GET /api/books/{id}. */
      apiGetBook(id: string, options?: CallOptions): Chainable<Response<Book>>;
      /** POST /api/books (as the librarian by default). */
      apiPostBook(body: object, options?: CallOptions): Chainable<Response<Book>>;
      /** DELETE /api/books/{id} (as the librarian by default). */
      apiDeleteBook(id: string, options?: CallOptions): Chainable<Response<unknown>>;
    }
  }
}
