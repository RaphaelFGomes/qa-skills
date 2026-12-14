"""Load test of the Demo Library API for REQ-001's performance requirements.

REQ-001 (docs/requirements/REQ-001-borrow-renew-return.md), Non-functional: catalog search answers
in under 300 ms at the 95th percentile with 50 members searching at the same time, with no errors;
borrowing, renewing and returning answer in under 500 ms at the 95th percentile under the same load.

Each simulated user is one of the load-test members the app creates in test mode (DEMO_TEST_MODE=1),
load-member-001@library.test to load-member-050@library.test. It signs in once, then searches the
catalog and, one task in four, borrows a book with a copy on the shelf, renews the loan and returns
the book. A member can hold at most 3 loans and never two copies of one book, so every journey
returns what it borrows.

Paths, parameters and bodies come from openapi.json; search words and genres from data/books.json,
the seed the app loads. The host comes from --host, the password from DEMO_MEMBER_PASSWORD.
Run it in one process: each process numbers its members from 001.
"""

import itertools
import json
import math
import os
import random
from pathlib import Path
from urllib.parse import urlencode

from locust import FastHttpUser, between, tag, task
from locust.exception import StopUser

# The credential comes from the environment, never from this file.
PASSWORD = os.environ.get("DEMO_MEMBER_PASSWORD")
# How many load-test members exist: the same variable and default as server.js.
MEMBERS = int(os.environ.get("DEMO_LOAD_MEMBERS", "50"))

_SEED = json.loads((Path(__file__).resolve().parents[2] / "data" / "books.json").read_text(encoding="utf-8"))
GENRES = _SEED["genres"]
# Words of four letters or more from the titles, and the authors' last names.
TERMS = sorted(
    {word.strip(".,:;!?'\"").lower() for book in _SEED["books"] for word in book["title"].split() if len(word) >= 4}
    | {book["author"].split()[-1].lower() for book in _SEED["books"]}
)
SORTS = ("title", "-title", "author", "-author", "year", "-year")  # openapi.json, GET /api/books
PAGES = math.ceil(len(_SEED["books"]) / 20)  # 20 books per page, the API's default pageSize

# The searches the catalog page offers; each search picks one at random.
SEARCHES = (
    lambda: {"q": random.choice(TERMS)},
    lambda: {"genre": random.choice(GENRES), "sort": random.choice(SORTS)},
    lambda: {"available": "true", "sort": random.choice(SORTS)},
    lambda: {"page": random.randint(1, PAGES)},
)

_member_numbers = itertools.count(1)


def error_code(resp):
    """The API's error code, from {"error": {"code": ...}}, or None."""
    try:
        return resp.json()["error"]["code"]
    except (TypeError, ValueError, KeyError):
        return None


def fail(resp):
    """Fail an unexpected answer, named by its status and error code so that failures group.

    A connection error has no status: Locust then records its own message.
    """
    if resp.status_code:
        resp.failure(f"HTTP {resp.status_code} {error_code(resp) or '(no error code)'}")


class LibraryMember(FastHttpUser):
    """A signed-in member: searches the catalog, and borrows, renews and returns books."""

    # `host` is not set here: pass --host for the environment (CI: http://127.0.0.1:3000).
    wait_time = between(1, 3)  # think time between tasks, in seconds

    def on_start(self):
        number = next(_member_numbers)
        if number > MEMBERS:
            raise RuntimeError(f"Only {MEMBERS} load-test members exist: run at most {MEMBERS} users, in one process.")
        if not PASSWORD:
            raise RuntimeError("DEMO_MEMBER_PASSWORD is not set, so the load-test members cannot sign in.")
        self.token = None
        self.loans = {}  # book id -> loan id, for the books this member has on loan
        credentials = {"email": f"load-member-{number:03d}@library.test", "password": PASSWORD}
        with self.client.post("/api/auth/login", json=credentials, name="/api/auth/login",
                              catch_response=True) as resp:
            if resp.status_code != 200:
                fail(resp)
            else:
                try:
                    self.token = resp.json()["token"]
                except (TypeError, ValueError, KeyError):
                    resp.failure("HTTP 200 without a token")
        if not self.token:
            raise StopUser()

    def _auth(self):
        # A new dict for every request: some Locust releases add headers to the dict they are given.
        return {"Authorization": f"Bearer {self.token}"}

    @tag("search")
    @task(3)
    def search_catalog(self):
        """A catalog search: by a word, by genre, available books only, or a page of the catalog."""
        query = urlencode(random.choice(SEARCHES)())
        with self.client.get(f"/api/books?{query}", headers=self._auth(), name="/api/books",
                             catch_response=True) as resp:
            if resp.status_code != 200:
                fail(resp)

    @tag("loans")
    @task(1)
    def borrow_renew_return(self):
        """Borrow a book with a copy on the shelf, renew the loan, then return the book."""
        for book_id, loan_id in list(self.loans.items()):  # a return that failed before: try it again
            self._return(book_id, loan_id, retry=True)
        book_id = self._book_on_the_shelf()
        loan_id = self._borrow(book_id) if book_id else None
        if loan_id:
            self._renew(loan_id)
            self._return(book_id, loan_id)

    def _book_on_the_shelf(self):
        """A random book with a copy on the shelf, in a random genre, that this member doesn't have."""
        query = urlencode({"available": "true", "genre": random.choice(GENRES)})
        with self.client.get(f"/api/books?{query}", headers=self._auth(), name="/api/books",
                             catch_response=True) as resp:
            if resp.status_code != 200:
                fail(resp)
                return None
            try:
                ids = [book["id"] for book in resp.json()["data"]]
            except (TypeError, ValueError, KeyError):
                resp.failure("HTTP 200 without a list of books")
                return None
        ids = [book_id for book_id in ids if book_id not in self.loans]
        return random.choice(ids) if ids else None

    def _borrow(self, book_id):
        with self.client.post("/api/loans", json={"bookId": book_id}, headers=self._auth(),
                              name="/api/loans", catch_response=True) as resp:
            if resp.status_code == 409 and error_code(resp) == "NO_COPIES_AVAILABLE":
                resp.success()  # another member took the last copy since the search: expected, not an error
                return None
            if resp.status_code != 201:
                fail(resp)
                return None
            try:
                loan_id = resp.json()["id"]
            except (TypeError, ValueError, KeyError):
                resp.failure("HTTP 201 without a loan id")
                return None
        self.loans[book_id] = loan_id
        return loan_id

    def _renew(self, loan_id):
        with self.client.post(f"/api/loans/{loan_id}/renew", headers=self._auth(),
                              name="/api/loans/{id}/renew", catch_response=True) as resp:
            if resp.status_code != 200:
                fail(resp)

    def _return(self, book_id, loan_id, retry=False):
        with self.client.post(f"/api/loans/{loan_id}/return", headers=self._auth(),
                              name="/api/loans/{id}/return", catch_response=True) as resp:
            if resp.status_code == 200:
                del self.loans[book_id]
            elif retry and resp.status_code == 409 and error_code(resp) == "LOAN_NOT_ACTIVE":
                resp.success()  # the earlier attempt went through after all
                del self.loans[book_id]
            else:
                fail(resp)  # still on loan: the next journey tries again
