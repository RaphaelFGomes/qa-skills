"""Identifiers no other test uses. Tests run in parallel against one app, and emails and ISBNs must be
unique there, so each record a test creates gets its own."""

import secrets


def email(address: str) -> str:
    """The address with a random +tag, for example e2e-reader+3f9a1c2e@library.test."""
    local, domain = address.split("@")
    return f"{local}+{secrets.token_hex(4)}@{domain}"


def isbn() -> str:
    """A valid ISBN-13 that starts with 979 (every seeded book starts with 978), then nine random digits."""
    body = f"979{secrets.randbelow(10**9):09d}"
    check = -sum(int(digit) * (3 if i % 2 else 1) for i, digit in enumerate(body)) % 10
    return f"{body}{check}"
