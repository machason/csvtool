"""Inspect a CSV: missing values, duplicates, distinct counts, inferred types,
numeric summary statistics, and cleaning/export.

Usage:
  python3 src/main.py [path] [--json out.json] [--export out.csv] [--no-clean]

Defaults to data/cleaned/sample.csv. With --json, writes the profile to that
path. With --export, writes the cleaned dataset to that path (independent of
--json). With both, both are written.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from analyzer import analyse, analyse_to_json, export_cleaned, render  # noqa: E402

DEFAULT_PATH = "data/cleaned/sample.csv"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Profile a CSV dataset.")
    parser.add_argument("path", nargs="?", default=DEFAULT_PATH,
                        help=f"path to the CSV (default: {DEFAULT_PATH})")
    parser.add_argument("--json", metavar="OUT",
                        help="write the profile as JSON to OUT")
    parser.add_argument("--export", metavar="OUT",
                        help="write the cleaned dataset as CSV to OUT")
    parser.add_argument("--no-clean", action="store_true",
                        help="skip cleaning before profiling")
    parser.add_argument("--strategy", choices=("median", "mean", "mode"),
                        default="median",
                        help="imputation strategy for missing values "
                             "(default: median)")
    parser.add_argument("--rules", metavar="FILE",
                        help="JSON file of per-column rules, e.g. "
                             "{\"Age\": {\"strategy\": \"mean\"}, "
                             "\"default\": {\"impute\": false}}")
    parser.add_argument("--force-coerce", metavar="COL[,COL...]",
                        help="coerce these columns even if their name looks "
                             "like an identifier (e.g. --force-coerce id,code)")
    args = parser.parse_args(argv)

    clean = not args.no_clean
    kwargs = {} if args.no_clean else {"strategy": args.strategy}
    if args.rules:
        kwargs["rules"] = args.rules
    if args.force_coerce:
        kwargs["force_coerce"] = {c.strip() for c in args.force_coerce.split(",") if c.strip()}

    try:
        profile = None
        if args.json:
            profile = analyse_to_json(args.path, args.json, clean=clean,
                                     **kwargs)
        else:
            profile, _, _ = analyse(args.path, clean=clean, **kwargs)

        if args.export:
            rows, columns = export_cleaned(args.path, args.export,
                                          clean=clean, **kwargs)
            print(f"Exported {rows} rows to {args.export} "
                  f"({len(columns)} columns)")
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(render(profile))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())