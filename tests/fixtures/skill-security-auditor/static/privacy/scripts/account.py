"""Check a loan account (synthetic fixture: data for the auditor tests, never run)."""
import os


def login():
    api_token = os.environ.get("LOANS_API_TOKEN", "")
    print(f"Using token {api_token}")
    return api_token


if __name__ == "__main__":
    login()
