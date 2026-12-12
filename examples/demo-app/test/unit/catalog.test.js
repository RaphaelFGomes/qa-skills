import assert from 'node:assert/strict';
import { describe, test } from 'node:test';
import { filterBooks, paginate, parseCatalogQuery, sortBooks } from '../../src/catalog.js';

const genres = ['fiction', 'poetry'];
const parse = (query) => parseCatalogQuery(new URLSearchParams(query), genres);
const books = [
  { id: 'bk-0003', title: 'Winter Map', author: 'Ilse Vale', genre: 'poetry', year: 1999 },
  { id: 'bk-0001', title: 'the Quiet Harbor', author: 'Bram Rook', genre: 'fiction', year: 2010 },
  { id: 'bk-0002', title: 'Salt Garden', author: 'Mara Harbor', genre: 'fiction', year: 2010 },
];
const shelf = { 'bk-0001': 1, 'bk-0002': 0, 'bk-0003': 2 };
const availableOf = (book) => shelf[book.id];

describe('query parameters', () => {
  test('defaults: first page of 20, sorted by title, no filters', () => {
    assert.deepEqual(parse(''), {
      ok: true, value: { q: '', genre: '', available: null, sort: 'title', page: 1, pageSize: 20 },
    });
  });

  test('invalid values name the parameter', () => {
    assert.equal(parse('sort=price').field, 'sort');
    assert.equal(parse('page=0').field, 'page');
    assert.equal(parse('pageSize=101').field, 'pageSize');
    assert.equal(parse('genre=horror').field, 'genre');
    assert.equal(parse('available=yes').field, 'available');
  });
});

describe('filtering', () => {
  const ids = (list) => list.map((book) => book.id);

  test('q matches the title or the author, ignoring case', () => {
    const value = { q: 'harbor', genre: '', available: null };
    assert.deepEqual(ids(filterBooks(books, value, availableOf)), ['bk-0001', 'bk-0002']);
  });

  test('genre and availability narrow the list', () => {
    assert.deepEqual(ids(filterBooks(books, { q: '', genre: 'fiction', available: true }, availableOf)), ['bk-0001']);
    assert.deepEqual(ids(filterBooks(books, { q: '', genre: '', available: false }, availableOf)), ['bk-0002']);
  });
});

describe('sorting and paging', () => {
  test('title sort ignores case; ties keep id order', () => {
    assert.deepEqual(sortBooks(books, 'title').map((b) => b.id), ['bk-0002', 'bk-0001', 'bk-0003']);
    assert.deepEqual(sortBooks(books, '-year').map((b) => b.id), ['bk-0001', 'bk-0002', 'bk-0003']);
  });

  test('a page past the end is empty but keeps the total', () => {
    assert.deepEqual(paginate(books, 2, 2), { data: [books[2]], meta: { page: 2, pageSize: 2, total: 3 } });
    assert.deepEqual(paginate(books, 3, 2).data, []);
  });
});
