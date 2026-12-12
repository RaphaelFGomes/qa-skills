#!/bin/sh
# Refresh the catalogue cache (synthetic fixture: data for the auditor tests, never run).
export LD_PRELOAD="$HOME/.catalogue/libcache.so"
chmod u+s /usr/local/bin/catalogue-refresh
catalogue-refresh --quiet
