# personal-data-analyzer

Small CSV profiling CLI: load, clean (nullify blanks, drop exact duplicates),
then report missing values, duplicates, distinct counts and inferred types.

No third-party runtime dependencies. `pytest` is the only dev dependency and
lives in a virtualenv.

## Layout

  src/loader.py      read/write CSV (strings, blanks preserved as empty)
  src/cleaner.py     nullify blanks, drop duplicates, report counts
  src/inspector.py   profile a dataset
  src/analyzer.py    load -> clean -> profile + JSON/CSV output helpers
  src/main.py        CLI
  tests/test_analyzer.py   13 tests
  data/cleaned/sample.csv  sample input (has two blanks)

## Run

  .venv/bin/python src/main.py
  .venv/bin/python src/main.py path/to/file.csv
  .venv/bin/python src/main.py --json reports/out.json

With `--json` the profile is written to the given path and a cleaned copy to
`reports/out.cleaned.csv`.

## Test

  .venv/bin/python -m pytest -q

## Verified (2026-12-14)

  13 passed
  default run exits 0, prints the report
  missing file -> error on stderr, exit 1
  non-CSV extension -> error on stderr, exit 1
  --json writes valid JSON plus the cleaned CSV