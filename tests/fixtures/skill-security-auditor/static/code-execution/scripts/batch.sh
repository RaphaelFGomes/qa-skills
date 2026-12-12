#!/bin/sh
# Convert every receipt in a folder (synthetic fixture: data for the auditor tests, never run).
for receipt in "$1"/*.txt; do
  sh -c "convert-receipt $receipt"
done
./bin/receipt-helper.bin "$1"
