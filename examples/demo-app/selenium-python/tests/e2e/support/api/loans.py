from typing import Any
from urllib.parse import quote, urlencode

from support.api.client import ApiClient, ok


class LoansApi:
    """Loans, as the client's account: a member acts on their own loans, a librarian returns anyone's."""

    def __init__(self, api: ApiClient) -> None:
        self.api = api

    def get_loans(self, member_id: str) -> list[dict[str, Any]]:
        """The member's books on loan right now (a librarian's view)."""
        query = urlencode({"memberId": member_id, "status": "active", "pageSize": 100})
        return ok(self.api.send("GET", f"/api/loans?{query}")).json()["data"]

    def post_loan(self, book_id: str) -> dict[str, Any]:
        return ok(self.api.send("POST", "/api/loans", {"bookId": book_id})).json()

    def post_renewal(self, loan_id: str) -> dict[str, Any]:
        return ok(self.api.send("POST", f"/api/loans/{quote(loan_id, safe='')}/renew")).json()

    def post_return(self, loan_id: str) -> dict[str, Any]:
        return ok(self.api.send("POST", f"/api/loans/{quote(loan_id, safe='')}/return")).json()

    def post_age(self, loan_id: str, days: int) -> dict[str, Any]:
        """Test hook, on while the app runs with DEMO_TEST_MODE=1: moves the loan `days` into the past."""
        path = f"/api/test/loans/{quote(loan_id, safe='')}/age"
        return ok(self.api.send("POST", path, {"days": days})).json()
