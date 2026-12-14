"""Signing in through the API, and handing the session to a browser."""

from selenium.webdriver.remote.webdriver import WebDriver

from support.api.client import ApiClient, ok
from support.env import base_url


def log_in(email: str, password: str) -> str:
    """Signs in through the API and returns the session token.

    The API takes the token as a bearer token; the pages read the same token from the sid cookie.
    """
    res = ok(ApiClient().send("POST", "/api/auth/login", {"email": email, "password": password}))
    return res.json()["token"]


def sign_in(driver: WebDriver, token: str) -> None:
    """Gives this browser the session, so every page it opens next is signed in."""
    driver.get(f"{base_url()}/")  # the cookie can only be set on its own domain
    driver.add_cookie({"name": "sid", "value": token, "path": "/", "httpOnly": True, "sameSite": "Lax"})
