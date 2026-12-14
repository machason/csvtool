"""Inspect a CSV: missing values, duplicates, distinct counts, inferred types.

Usage:
  python3 src/main.py [path] [--json out.json] [--no-clean]

Defaults to data/cleaned/sample.csv. With --json, writes the profile to
out.json and a cleaned copy to out.cleaned.csv.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from analyzer import analyse, analyse_to_json, render  # noqa: E402

DEFAULT_PATH = "data/cleaned/sample.csv"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Profile a CSV dataset.")
    parser.add_argument("path", nargs="?", default=DEFAULT_PATH,
                        help=f"path to the CSV (default: {DEFAULT_PATH})")
    parser.add_argument("--json", metavar="OUT",
                        help="write the profile as JSON to OUT")
    parser.add_argument("--no-clean", action="store_true",
                        help="skip cleaning before profiling")
    args = parser.parse_args(argv)

    try:
        if args.json:
            profile = analyse_to_json(args.path, args.json,
                                     clean=not args.no_clean)
        else:
            profile, _, _ = analyse(args.path, clean=not args.no_clean)
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(render(profile))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())