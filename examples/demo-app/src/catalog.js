// Catalog search: filters, sorting and paging for GET /api/books and the catalog page.

export const SORTS = ['title', '-title', 'author', '-author', 'year', '-year'];
export const DEFAULT_PAGE_SIZE = 20;
export const MAX_PAGE_SIZE = 100;
const MAX_QUERY_LENGTH = 100;

function invalid(field, message) {
  return { ok: false, field, message };
}

function positiveInt(raw, fallback) {
  if (raw === null || raw === '') return fallback;
  return /^\d+$/.test(raw) ? Number(raw) : NaN;
}

/** Validates `page` (from 1) and `pageSize` (1 to 100, default 20). */
export function parsePaging(params) {
  const page = positiveInt(params.get('page'), 1);
  if (!Number.isInteger(page) || page < 1) return invalid('page', 'page must be a whole number from 1.');
  const pageSize = positiveInt(params.get('pageSize'), DEFAULT_PAGE_SIZE);
  if (!Number.isInteger(pageSize) || pageSize < 1 || pageSize > MAX_PAGE_SIZE) {
    return invalid('pageSize', `pageSize must be a whole number from 1 to ${MAX_PAGE_SIZE}.`);
  }
  return { ok: true, value: { page, pageSize } };
}

/**
 * Validates the catalog query parameters.
 * @param {URLSearchParams} params
 * @param {string[]} genres the genres the catalog knows
 */
export function parseCatalogQuery(params, genres) {
  const q = (params.get('q') ?? '').trim();
  if (q.length > MAX_QUERY_LENGTH) return invalid('q', `q must be at most ${MAX_QUERY_LENGTH} characters.`);

  const genre = params.get('genre') ?? '';
  if (genre && !genres.includes(genre)) return invalid('genre', `genre must be one of: ${genres.join(', ')}.`);

  const availableRaw = params.get('available') ?? '';
  if (availableRaw && !['true', 'false'].includes(availableRaw)) {
    return invalid('available', 'available must be true or false.');
  }

  const sort = params.get('sort') || 'title';
  if (!SORTS.includes(sort)) return invalid('sort', `sort must be one of: ${SORTS.join(', ')}.`);

  const paging = parsePaging(params);
  if (!paging.ok) return paging;

  return {
    ok: true,
    value: { q, genre, available: availableRaw === '' ? null : availableRaw === 'true', sort, ...paging.value },
  };
}

/** Books matching the filters. `availableOf(book)` returns the number of copies on the shelf. */
export function filterBooks(books, { q, genre, available }, availableOf) {
  const needle = q.toLowerCase();
  return books.filter((book) => {
    if (needle && !book.title.toLowerCase().includes(needle) && !book.author.toLowerCase().includes(needle)) {
      return false;
    }
    if (genre && book.genre !== genre) return false;
    if (available !== null && (availableOf(book) > 0) !== available) return false;
    return true;
  });
}

/** A sorted copy. Ties keep a stable order by id, so pages never overlap. */
export function sortBooks(books, sort) {
  const descending = sort.startsWith('-');
  const key = descending ? sort.slice(1) : sort;
  const byKey = (a, b) => (typeof a[key] === 'number'
    ? a[key] - b[key]
    : String(a[key]).localeCompare(String(b[key]), 'en', { sensitivity: 'base' }));
  return [...books].sort((a, b) => (descending ? -byKey(a, b) : byKey(a, b)) || a.id.localeCompare(b.id));
}

/** One page of items, with the paging metadata the API returns. */
export function paginate(items, page, pageSize) {
  const start = (page - 1) * pageSize;
  return { data: items.slice(start, start + pageSize), meta: { page, pageSize, total: items.length } };
}
