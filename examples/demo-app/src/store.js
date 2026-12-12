// In-memory data: the catalog from data/books.json, the accounts, and the loans.
import { readFileSync } from 'node:fs';
import { hashPassword } from './auth.js';
import { addDays, dueDate, fineFor, LOAN_DAYS } from './loans.js';

const pad = (n, width = 4) => String(n).padStart(width, '0');

export function createStore({ booksFile, memberPassword, librarianPassword, loadMembers = 0 }) {
  const seed = JSON.parse(readFileSync(booksFile, 'utf8'));
  let books;
  let members;
  let loans;
  let next;

  function addAccount({ name, email, role, password }) {
    const id = `mb-${pad(next.member++)}`;
    const member = { id, name, email: email.toLowerCase(), role, fines: 0, ...hashPassword(password) };
    members.set(id, member);
    return member;
  }

  function reset() {
    books = new Map(seed.books.map((book) => [book.id, { ...book }]));
    members = new Map();
    loans = new Map();
    next = { book: seed.books.length + 1, member: 1, loan: 1 };
    addAccount({ name: 'Library Staff', email: 'librarian@library.test', role: 'librarian', password: librarianPassword });
    for (const [index, name] of ['Ada Reader', 'Ben Reader', 'Cleo Reader'].entries()) {
      addAccount({ name, email: `member-${index + 1}@library.test`, role: 'member', password: memberPassword });
    }
    for (let n = 1; n <= loadMembers; n += 1) {
      addAccount({ name: `Load Member ${pad(n, 3)}`, email: `load-member-${pad(n, 3)}@library.test`,
        role: 'member', password: memberPassword });
    }
  }

  reset();

  const isActive = (loan) => loan.returnedOn === null;

  return {
    genres: seed.genres,
    reset,

    books: () => [...books.values()],
    book: (id) => books.get(id) ?? null,
    bookByIsbn: (isbn) => [...books.values()].find((book) => book.isbn === isbn) ?? null,
    available(book) {
      let onLoan = 0;
      for (const loan of loans.values()) if (loan.bookId === book.id && isActive(loan)) onLoan += 1;
      return book.copies - onLoan;
    },
    addBook(data) {
      const book = { id: `bk-${pad(next.book++)}`, ...data };
      books.set(book.id, book);
      return book;
    },
    updateBook(id, changes) {
      const book = { ...books.get(id), ...changes, id };
      books.set(id, book);
      return book;
    },
    deleteBook: (id) => books.delete(id),

    member: (id) => members.get(id) ?? null,
    memberByEmail: (email) => [...members.values()].find((m) => m.email === String(email).toLowerCase()) ?? null,
    addMember: ({ name, email, password }) => addAccount({ name, email, password, role: 'member' }),
    deleteMember: (id) => members.delete(id),

    loan: (id) => loans.get(id) ?? null,
    loansOf: (memberId) => [...loans.values()].filter((loan) => loan.memberId === memberId),
    activeLoansOf: (memberId) => [...loans.values()].filter((loan) => loan.memberId === memberId && isActive(loan)),
    allLoans: () => [...loans.values()],
    addLoan({ bookId, memberId, today }) {
      const loan = { id: `ln-${pad(next.loan++)}`, bookId, memberId, borrowedOn: today, dueOn: dueDate(today),
        renewals: 0, returnedOn: null, fine: 0 };
      loans.set(loan.id, loan);
      return loan;
    },
    renewLoan(loan) {
      loan.dueOn = addDays(loan.dueOn, LOAN_DAYS);
      loan.renewals += 1;
      return loan;
    },
    returnLoan(loan, today) {
      loan.returnedOn = today;
      loan.fine = fineFor(loan, today);
      members.get(loan.memberId).fines += loan.fine;
      return loan;
    },
    /** Test hook: moves a loan `days` into the past, as if it had been borrowed earlier. */
    ageLoan(loan, days) {
      loan.borrowedOn = addDays(loan.borrowedOn, -days);
      loan.dueOn = addDays(loan.dueOn, -days);
      return loan;
    },
    payFines(memberId) {
      const member = members.get(memberId);
      const paid = member.fines;
      member.fines = 0;
      return paid;
    },
  };
}
