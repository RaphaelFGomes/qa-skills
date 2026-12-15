// Payload and response types of the Demo Library API (openapi.json, components.schemas). An account and a loan
// are typed once, in the UI specs' commands, and re-exported from there (types only: nothing of those files runs
// in the API specs).
import type { Member, MemberSeed } from '../commands/accounts';
import type { Loan } from '../commands/loans';

export type { Loan, Member, MemberSeed };

/** A book (schema Book). `available` counts the copies on the shelf now. */
export type Book = {
  id: string;
  isbn: string;
  title: string;
  author: string;
  genre: string;
  year: number;
  pages: number | null;
  copies: number;
  available: number;
};

/** The body of POST /api/books (schema BookInput), stored fully assembled in the fixtures. */
export type BookInput = {
  isbn: string;
  title: string;
  author: string;
  genre: string;
  year: number;
  pages?: number | null;
  copies: number;
};

/** One page of a list (schemas BookPage, LoanPage and PageMeta). */
export type Page<T> = { data: T[]; meta: { page: number; pageSize: number; total: number } };

/** The answer of POST /api/auth/login (schema LoginResponse). */
export type Login = { token: string; member: Member };

/** The signed-in member's unpaid fines (schema Fines). */
export type Fines = { outstanding: number; blockedAt: number; blocked: boolean };

/** The answer of POST /api/members/me/fines/pay. */
export type FinesPayment = { paid: number; outstanding: number };
