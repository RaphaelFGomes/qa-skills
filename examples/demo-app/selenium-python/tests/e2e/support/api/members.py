from typing import Any
from urllib.parse import quote

from support.api.client import ApiClient, ok


class MembersApi:
    """Member accounts. Only a librarian may create or delete them."""

    def __init__(self, api: ApiClient) -> None:
        self.api = api

    def post_member(self, member: dict[str, str]) -> dict[str, Any]:
        return ok(self.api.send("POST", "/api/members", member)).json()

    def delete_member(self, member_id: str) -> None:
        res = self.api.send("DELETE", f"/api/members/{quote(member_id, safe='')}")
        if res.status_code != 404:  # a member already gone is fine
            ok(res)
