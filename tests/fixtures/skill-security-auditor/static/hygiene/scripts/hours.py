"""Print opening hours from a CSV table given as an argument."""
import csv
import sys


def main(path):
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            print(f"{row['branch']}: {row['hours']}")


if __name__ == "__main__":
    main(sys.argv[1])
