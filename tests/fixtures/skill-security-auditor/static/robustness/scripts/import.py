"""Import donation records (synthetic fixture: data for the auditor tests, never run)."""
import subprocess
import sys
import tempfile


def main():
    tool = sys.argv[1]
    records = sys.argv[2]
    subprocess.run([tool, "--import", records], check=False)
    scratch = tempfile.mktemp(suffix=".csv")
    try:
        subprocess.run(["catalogue-publish", scratch], check=True)
    except:
        pass


if __name__ == "__main__":
    main()
