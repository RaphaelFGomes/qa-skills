"""JSON over HTTP to the Demo Library API, described in openapi.json."""

import requests

from support.env import base_url


class ApiClient:
    """Calls the API with a bearer token, or as a signed-out visitor when there is none."""

    def __init__(self, token: str | None = None) -> None:
        self.base_url = base_url()
        self.http = requests.Session()
        if token:
            self.http.headers["Authorization"] = f"Bearer {token}"

    def send(self, method: str, path: str, json: object | None = None) -> requests.Response:
        return self.http.request(method, f"{self.base_url}{path}", json=json, timeout=30)


def ok(res: requests.Response) -> requests.Response:
    """The response, or an error that carries the API's own code and message."""
    if not res.ok:
        message = f"{res.request.method} {res.url} answered {res.status_code}: {res.text}"
        raise requests.HTTPError(message, response=res)
    return res
