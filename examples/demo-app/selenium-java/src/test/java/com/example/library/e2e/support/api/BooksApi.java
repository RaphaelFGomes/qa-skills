package com.example.library.e2e.support.api;

import java.util.HashMap;
import java.util.Map;
import tools.jackson.databind.JsonNode;

/** The catalog API, read without signing in. */
public final class BooksApi {
    private static final int PAGE_SIZE = 100;

    /** GET /api/books, every page: the number of copies of each book in the catalog, by book id. */
    public Map<String, Integer> getCopiesById() {
        Map<String, Integer> copies = new HashMap<>();
        for (int page = 1; ; page++) {
            JsonNode books = ApiClient.expect(
                    ApiClient.anonymous().send("GET", "/api/books?pageSize=" + PAGE_SIZE + "&page=" + page, null),
                    200, "getBooks(page " + page + ")");
            books.required("data").values()
                    .forEach(book -> copies.put(book.required("id").asString(), book.required("copies").asInt()));
            if (books.required("data").isEmpty() || copies.size() >= books.at("/meta/total").asInt()) {
                return copies;
            }
        }
    }
}
