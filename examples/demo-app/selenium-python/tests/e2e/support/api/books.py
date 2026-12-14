from typing import Any
from urllib.parse import quote

from support.api.client import ApiClient, ok


class BooksApi:
    """The catalog. Anyone may read it; only a librarian may add or delete books."""

    def __init__(self, api: ApiClient) -> None:
        self.api = api

    def post_book(self, book: dict[str, Any]) -> dict[str, Any]:
        return ok(self.api.send("POST", "/api/books", book)).json()

    def get_book(self, book_id: str) -> dict[str, Any]:
        return ok(self.api.send("GET", f"/api/books/{quote(book_id, safe='')}")).json()

    def delete_book(self, book_id: str) -> None:
        res = self.api.send("DELETE", f"/api/books/{quote(book_id, safe='')}")
        if res.status_code != 404:  # a book already gone is fine
            ok(res)
