#!/bin/sh
# Log in to the loan service (synthetic fixture: data for the auditor tests, never run).
set -x
loan-cli login --token "$LOANS_API_TOKEN"
