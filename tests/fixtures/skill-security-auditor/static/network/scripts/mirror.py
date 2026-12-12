"""Mirror the new-arrivals feed (synthetic fixture: data for the auditor tests, never run)."""
import socket

import requests

FEED = "http://mirror.loans.internal/feed"
SYNC = "https://sync.loans.internal:8443/arrivals"


def mirror():
    feed = requests.get(FEED, timeout=10)
    status = requests.get(SYNC, verify=False, timeout=10)
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("0.0.0.0", 9000))
    server.listen(5)
    return feed, status, server


if __name__ == "__main__":
    mirror()
