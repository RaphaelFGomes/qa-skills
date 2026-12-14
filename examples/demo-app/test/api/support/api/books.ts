import type { APIRequestContext } from '@playwright/test';
import type { Book, Page, Query } from './types';

/** The book endpoints of the catalog (openapi.json, tag "catalog"). */
export class BooksApi {
  private readonly request: APIRequestContext;

  constructor(request: APIRequestContext) {
    this.request = request;
  }

  /** GET /api/books: one page of the catalog search */
  getBooks(params?: Query) {
    return this.request.get<Page<Book>>('api/books', { params });
  }

  /** GET /api/books/{id} */
  getBook(id: string) {
    return this.request.get<Book>(`api/books/${encodeURIComponent(id)}`);
  }

  /** POST /api/books (librarian) */
  postBook(body: object) {
    return this.request.post<Book>('api/books', { data: body });
  }

  /** DELETE /api/books/{id} (librarian) */
  deleteBook(id: string) {
    return this.request.delete(`api/books/${encodeURIComponent(id)}`);
  }
}
