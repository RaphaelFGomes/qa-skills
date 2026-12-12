"""Convert a receipt (synthetic fixture: data for the auditor tests, never run)."""
import ctypes
import importlib
import os
import pickle
import subprocess
import sys

import yaml


def convert(path, fmt):
    subprocess.run("convert-receipt " + path + " --to " + fmt, shell=True)
    os.system("lint-receipt " + path)
    plugin = importlib.import_module("formats." + fmt)
    with open(path, "rb") as fh:
        cached = pickle.loads(fh.read())
    with open(path + ".yaml", encoding="utf-8") as fh:
        layout = yaml.load(fh.read())
    total = eval(layout["total_expression"])
    native = ctypes.CDLL(layout["library"])
    return plugin, cached, total, native


if __name__ == "__main__":
    convert(sys.argv[1], sys.argv[2])
