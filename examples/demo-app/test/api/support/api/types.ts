// Payload and response types of the Demo Library API, from openapi.json (components.schemas).

/** A book (schema Book). */
export type Book = {
  id: string;
  isbn: string;
  title: string;
  author: string;
  genre: string;
  year: number;
  pages: number | null;
  copies: number;
  /** Copies on the shelf now. */
  available: number;
};

/** The payload of POST /api/books (schema BookInput), as the data files store it. */
export type BookInput = {
  isbn: string;
  title: string;
  author: string;
  genre: string;
  year: number;
  pages?: number | null;
  copies: number;
};

/** A loan (schema Loan). `fine` is what the return added; `overdueDays` counts while the loan is active. */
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

/** An account (schema Member). */
export type Member = { id: string; name: string; email: string; role: 'member' | 'librarian'; fines: number };

/** The response of POST /api/auth/login (schema LoginResponse). */
export type Login = { token: string; member: Member };

/** The signed-in member's unpaid fines (schema Fines). */
export type Fines = { outstanding: number; blockedAt: number; blocked: boolean };

/** The response of POST /api/members/me/fines/pay. */
export type FinesPayment = { paid: number; outstanding: number };

/** One page of a list (schemas BookPage, LoanPage and PageMeta). */
export type Page<T> = { data: T[]; meta: { page: number; pageSize: number; total: number } };

/** Query values; a URLSearchParams when a key repeats. */
export type Query = URLSearchParams | Record<string, string | number | boolean>;
