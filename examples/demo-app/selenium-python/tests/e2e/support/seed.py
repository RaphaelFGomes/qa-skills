"""Each test's own members, books and loans, created through the API and deleted again afterwards."""

from dataclasses import dataclass, field
from typing import Any

from support import unique
from support.api.books import BooksApi
from support.api.client import ApiClient
from support.api.loans import LoansApi
from support.api.members import MembersApi
from support.env import required
from support.sessions import log_in


@dataclass(frozen=True)
class Member:
    """A member one test created for itself, signed in through the API."""

    id: str
    email: str
    token: str = field(repr=False)  # the session: bearer token for the API, sid cookie for the pages
    loans: LoansApi = field(repr=False)


class Seed:
    """Creates what one test needs through the API, and deletes all of it in `clean_up`.

    Each email gets a +tag and each book a new ISBN (support/unique.py), so tests running in parallel
    against the same app never share a record, and an aborted run leaves nothing a later run trips on.
    """

    def __init__(self) -> None:
        librarian = ApiClient(required("API_TOKEN_LIBRARIAN"))
        self.members_api = MembersApi(librarian)
        self.books_api = BooksApi(librarian)
        self.desk = LoansApi(librarian)  # a librarian may return any member's loan
        self.member_ids: list[str] = []
        self.book_ids: list[str] = []

    def member(self, payload: dict[str, str]) -> Member:
        """A new member whose password is DEMO_MEMBER_PASSWORD, signed in through the API."""
        email = unique.email(payload["email"])
        password = required("DEMO_MEMBER_PASSWORD")
        created = self.members_api.post_member({**payload, "email": email, "password": password})
        self.member_ids.append(created["id"])
        token = log_in(email, password)
        return Member(id=created["id"], email=email, token=token, loans=LoansApi(ApiClient(token)))

    def book(self, payload: dict[str, Any]) -> dict[str, Any]:
        """A new book in the catalog, every copy on the shelf."""
        created = self.books_api.post_book({**payload, "isbn": unique.isbn()})
        self.book_ids.append(created["id"])
        return created

    def loan(
        self, member: Member, book: dict[str, Any], renewals: int = 0, age_days: int = 0
    ) -> dict[str, Any]:
        """Borrows the book as the member, renews the loan `renewals` times, then moves it `age_days` back."""
        loan = member.loans.post_loan(book["id"])
        for _ in range(renewals):
            loan = member.loans.post_renewal(loan["id"])
        if age_days:
            loan = member.loans.post_age(loan["id"], age_days)
        return loan

    def return_loan(self, member: Member, loan: dict[str, Any]) -> dict[str, Any]:
        """Returns the loan as the member. A late return adds its fine."""
        return member.loans.post_return(loan["id"])

    def clean_up(self) -> None:
        """Returns the members' loans, then deletes the members, then the books."""
        for member_id in self.member_ids:
            for loan in self.desk.get_loans(member_id):
                self.desk.post_return(loan["id"])
            self.members_api.delete_member(member_id)
        for book_id in self.book_ids:
            self.books_api.delete_book(book_id)
