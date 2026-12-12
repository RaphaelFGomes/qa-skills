// Server-rendered pages. Every value from data goes through esc().
import { money, MAX_ACTIVE_LOANS } from './loans.js';

const ENTITIES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
export const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (c) => ENTITIES[c]);
const cap = (word) => word.charAt(0).toUpperCase() + word.slice(1);
const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;

const SORT_LABELS = {
  title: 'Title A–Z', '-title': 'Title Z–A', author: 'Author A–Z', '-author': 'Author Z–A',
  '-year': 'Newest first', year: 'Oldest first',
};

function layout({ title, user, current, body }) {
  const nav = (href, label, key) =>
    `<a href="${href}"${current === key ? ' aria-current="page"' : ''}>${label}</a>`;
  const account = user
    ? `<span data-testid="signed-in-as">Signed in as ${esc(user.name)}</span>
       <button type="button" class="link" data-action="logout" data-testid="logout-button">Sign out</button>`
    : '<a href="/login" data-testid="login-link">Sign in</a>';
  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${esc(title)} · Demo Library</title>
<link rel="icon" href="data:,">
<link rel="stylesheet" href="/static/styles.css">
<script src="/static/app.js" defer></script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site">
  <a class="brand" href="/">Demo Library</a>
  <nav aria-label="Main">${nav('/', 'Catalog', 'catalog')}${nav('/loans', 'My loans', 'loans')}</nav>
  <div class="account">${account}</div>
</header>
<main id="main">
  <div class="messages">
    <p role="status" aria-live="polite" class="toast" data-testid="toast" hidden></p>
    <p role="alert" class="alert" data-testid="alert" hidden></p>
  </div>
${body}
</main>
</body>
</html>
`;
}

function borrowControl(book, available, user, next) {
  if (!user) return `<a href="/login?next=${encodeURIComponent(next)}" data-testid="login-to-borrow">Sign in to borrow</a>`;
  if (user.role !== 'member') return '';
  return `<button type="button" data-action="borrow" data-book-id="${esc(book.id)}" data-book-title="${esc(book.title)}"
      aria-label="Borrow ${esc(book.title)}" data-testid="borrow-button"${available > 0 ? '' : ' disabled'}>Borrow</button>`;
}

function availability(book, available) {
  return `<p class="availability${available > 0 ? '' : ' none'}" data-testid="availability">${available} of ${book.copies} available</p>`;
}

export function catalogPage({ user, query, genres, result, availableOf, notice }) {
  const { q, genre, available, sort, page, pageSize } = query;
  const { data, meta } = result;
  const totalPages = Math.max(1, Math.ceil(meta.total / pageSize));
  const first = meta.total === 0 ? 0 : (page - 1) * pageSize + 1;
  const last = Math.min(page * pageSize, meta.total);
  const pageLink = (target) => {
    const params = new URLSearchParams();
    if (q) params.set('q', q);
    if (genre) params.set('genre', genre);
    if (available !== null) params.set('available', String(available));
    if (sort !== 'title') params.set('sort', sort);
    if (pageSize !== 20) params.set('pageSize', String(pageSize));
    params.set('page', String(target));
    return `/?${params}`;
  };
  const here = pageLink(page);
  const cards = data.map((book) => {
    const count = availableOf(book);
    return `<li class="book" data-testid="book-card" data-book-id="${esc(book.id)}">
      <h2><a href="/books/${esc(book.id)}" data-testid="book-title">${esc(book.title)}</a></h2>
      <p class="meta"><span data-testid="book-author">${esc(book.author)}</span> · <span data-testid="book-genre">${cap(book.genre)}</span> · <span data-testid="book-year">${book.year}</span></p>
      ${availability(book, count)}
      ${borrowControl(book, count, user, here)}
    </li>`;
  }).join('\n');
  const prev = page > 1
    ? `<a href="${esc(pageLink(page - 1))}" rel="prev" data-testid="pagination-prev">Previous</a>`
    : '<span aria-disabled="true" data-testid="pagination-prev">Previous</span>';
  const nextLink = page < totalPages
    ? `<a href="${esc(pageLink(page + 1))}" rel="next" data-testid="pagination-next">Next</a>`
    : '<span aria-disabled="true" data-testid="pagination-next">Next</span>';
  const body = `
<h1>Catalog</h1>
${notice ? `<p class="notice" data-testid="query-notice">${esc(notice)}</p>` : ''}
<form class="filters" method="get" action="/" role="search" data-testid="catalog-filters">
  <label>Search title or author
    <input type="search" name="q" value="${esc(q)}" maxlength="100" data-testid="search-input"></label>
  <label>Genre
    <select name="genre" data-testid="genre-filter"><option value="">All genres</option>${genres.map((g) =>
      `<option value="${g}"${g === genre ? ' selected' : ''}>${cap(g)}</option>`).join('')}</select></label>
  <label class="check"><input type="checkbox" name="available" value="true"${available === true ? ' checked' : ''} data-testid="available-only"> Available now</label>
  <label>Sort by
    <select name="sort" data-testid="sort-select">${Object.entries(SORT_LABELS).map(([value, label]) =>
      `<option value="${value}"${value === sort ? ' selected' : ''}>${label}</option>`).join('')}</select></label>
  <button type="submit" data-testid="search-button">Search</button>
</form>
<p class="count" data-testid="results-count">${meta.total === 0 ? 'No books match your search.' : `Showing ${first}–${last} of ${plural(meta.total, 'book')}`}</p>
<ul class="books" data-testid="book-list">
${cards}
</ul>
${meta.total > pageSize ? `<nav class="pages" aria-label="Pages" data-testid="pagination">${prev}<span data-testid="page-indicator">Page ${page} of ${totalPages}</span>${nextLink}</nav>` : ''}`;
  return layout({ title: 'Catalog', user, current: 'catalog', body });
}

export function bookPage({ user, book, available }) {
  const body = `
<article class="book-detail" data-testid="book-detail" data-book-id="${esc(book.id)}">
  <h1 data-testid="book-title">${esc(book.title)}</h1>
  <dl>
    <dt>Author</dt><dd data-testid="book-author">${esc(book.author)}</dd>
    <dt>Genre</dt><dd data-testid="book-genre">${cap(book.genre)}</dd>
    <dt>Published</dt><dd data-testid="book-year">${book.year}</dd>
    <dt>Pages</dt><dd data-testid="book-pages">${book.pages ?? '—'}</dd>
    <dt>ISBN</dt><dd data-testid="book-isbn">${esc(book.isbn)}</dd>
  </dl>
  ${availability(book, available)}
  ${borrowControl(book, available, user, `/books/${book.id}`)}
  <p><a href="/">Back to the catalog</a></p>
</article>`;
  return layout({ title: book.title, user, current: 'catalog', body });
}

export function loginPage({ next }) {
  const body = `
<h1>Sign in</h1>
<form class="login" data-testid="login-form" data-next="${esc(next)}">
  <label>Email <input type="email" name="email" autocomplete="username" required data-testid="login-email"></label>
  <label>Password <input type="password" name="password" autocomplete="current-password" required data-testid="login-password"></label>
  <button type="submit" data-testid="login-submit">Sign in</button>
</form>`;
  return layout({ title: 'Sign in', user: null, current: '', body });
}

export function loansPage({ user, loans, today }) {
  if (user.role !== 'member') {
    const body = '<h1>My loans</h1>\n<p data-testid="staff-notice">Staff accounts don\'t borrow books.</p>';
    return layout({ title: 'My loans', user, current: 'loans', body });
  }
  const rows = loans.map((loan) => {
    const status = loan.overdue
      ? `<span class="badge overdue" data-testid="overdue-badge">Overdue by ${plural(loan.overdueDays, 'day')}</span>`
      : '<span class="badge" data-testid="on-time-badge">On time</span>';
    const title = esc(loan.book.title);
    return `<tr data-testid="loan-row" data-loan-id="${esc(loan.id)}">
      <td data-testid="loan-title"><a href="/books/${esc(loan.book.id)}">${title}</a></td>
      <td data-testid="loan-borrowed-on">${loan.borrowedOn}</td>
      <td data-testid="loan-due-date">${loan.dueOn}</td>
      <td>${status}</td>
      <td data-testid="renewals-left">${loan.renewalsLeft}</td>
      <td class="actions">
        <button type="button" data-action="renew" data-loan-id="${esc(loan.id)}" data-book-title="${title}" aria-label="Renew ${title}" data-testid="renew-button">Renew</button>
        <button type="button" data-action="return" data-loan-id="${esc(loan.id)}" data-book-title="${title}" aria-label="Return ${title}" data-testid="return-button">Return</button>
      </td>
    </tr>`;
  }).join('\n');
  const table = loans.length === 0
    ? '<p data-testid="empty-loans">You have no books on loan. <a href="/">Browse the catalog</a>.</p>'
    : `<table data-testid="loans-table">
  <caption class="visually-hidden">Books you have on loan, earliest due date first</caption>
  <thead><tr><th scope="col">Title</th><th scope="col">Borrowed</th><th scope="col">Due</th><th scope="col">Status</th><th scope="col">Renewals left</th><th scope="col"><span class="visually-hidden">Actions</span></th></tr></thead>
  <tbody>
${rows}
  </tbody>
</table>`;
  const body = `
<h1>My loans</h1>
<p class="today">Today is <time datetime="${today}" data-testid="today">${today}</time>.</p>
<section class="fines" aria-labelledby="fines-heading" data-testid="fines">
  <h2 id="fines-heading">Fines</h2>
  <p>Unpaid fines: <strong data-testid="fines-total">${money(user.fines)}</strong></p>
  ${user.fines >= 5 ? '<p data-testid="fines-blocked">You can\'t borrow or renew books until you pay your fines.</p>' : ''}
  ${user.fines > 0 ? '<button type="button" data-action="pay-fines" data-testid="pay-fines-button">Pay fines</button>' : ''}
</section>
<section aria-labelledby="loans-heading">
  <h2 id="loans-heading">Books on loan <span data-testid="loan-count">(${loans.length} of ${MAX_ACTIVE_LOANS})</span></h2>
  ${table}
</section>`;
  return layout({ title: 'My loans', user, current: 'loans', body });
}

export function notFoundPage({ user }) {
  const body = '<h1>Page not found</h1>\n<p>That page doesn\'t exist. <a href="/">Go to the catalog</a>.</p>';
  return layout({ title: 'Page not found', user, current: '', body });
}

export function errorPage() {
  const body = '<h1>Something went wrong</h1>\n<p>Try again in a moment.</p>';
  return layout({ title: 'Error', user: null, current: '', body });
}
