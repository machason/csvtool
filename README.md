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
  tests/test_analyzer.py   21 tests
  data/cleaned/sample.csv  sample input (has two blanks)

## Run

  .venv/bin/python src/main.py
  .venv/bin/python src/main.py path/to/file.csv
  .venv/bin/python src/main.py --json reports/out.json
  .venv/bin/python src/main.py --export reports/cleaned.csv
  .venv/bin/python src/main.py --json out.json --export out.csv --no-clean
  .venv/bin/python src/main.py --strategy mean          # or "mode"

Cleaning order: nullify blanks -> drop exact duplicates -> coerce numeric
columns to numbers (a column is coerced only if all non-blank values are
numeric) -> impute remaining gaps. Default strategy is median for numeric
columns and mode for text columns; --strategy overrides the numeric one.
Export writes imputed data by default; use --no-clean for the raw values.

`--json` writes the profile. `--export` writes the cleaned dataset as CSV and
is independent of `--json` (use both, or either). `--no-clean` profiles the
raw data without nullifying blanks or dropping duplicates.

The report includes per-column summary statistics (count/mean/median/min/max)
for fully numeric columns; blanks are excluded from those calculations.

## Test

  .venv/bin/python -m pytest -q

## Verified (2026-12-14)

  31 passed
  default run exits 0, prints the report including summary statistics
  --export writes the cleaned CSV independently of --json
  duplicates dropped on export (3-row dup file -> 2 rows)
  imputation fills numeric gaps (median/mean) and text gaps (mode)
  --strategy mean and --strategy mode both run
  whole-number columns stay ints in exported CSV, .5 medians stay float
  missing file -> error on stderr, exit 1
  non-CSV extension -> error on stderr, exit 1
  --json writes valid JSON plus the cleaned CSV