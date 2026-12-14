# personal-data-analyzer

Small CSV profiling CLI: load, clean (nullify blanks, drop exact duplicates),
then report missing values, duplicates, distinct counts and inferred types.

No third-party runtime dependencies. `pytest` is the only dev dependency and
lives in a virtualenv.

## Layout

  src/csvtool/loader.py      read/write CSV (auto-detects delimiter, fixes headers)
  src/csvtool/cleaner.py     nullify blanks, drop duplicates, optional row drops
  src/csvtool/inspector.py   profile a dataset
  src/csvtool/analyzer.py    load -> clean -> profile + JSON/CSV output helpers
  src/csvtool/__main__.py    CLI entry point (the csvtool command)
  src/csvtool/data/sample.csv  bundled sample used when no path is given
  tests/test_analyzer.py   64 tests
  data/cleaned/sample.csv  sample input (has two blanks)

## Install and run

    pip install .
    csvtool data.csv
    csvtool data.csv --export cleaned.csv
    csvtool data.csv --json report.json
    csvtool data.csv --json out.json --export out.csv --no-clean
    csvtool data.csv --strategy mean              # or "mode"
    csvtool data.csv --quiet --export out.csv     # one-line output for scripts

With no argument it analyses the bundled sample. Works from any directory.

For development (editable install, run straight from the source tree):

    pip install -e ".[dev]"
    pytest



### Identifier columns

Columns named like identifiers (`id`, `order_id`, `zip_code`, `phone`,
`postcode`, `account_no`, `dob`, …) are kept as text, so leading zeros and
formatting survive the round trip: `007` stays `007`, `A-01` stays `A-01`.
Real measures (`amount`, `age`, `score`, …) still convert to numbers.

To coerce an identifier anyway (you know the zeros don't matter):

    csvtool data.csv --force-coerce id

Pass a comma-separated list for several. The skipped identifiers appear in
`coercion_skipped` in the report.

Input handling: the delimiter is auto-detected (comma, semicolon, tab,
pipe) so semicolon- or tab-separated exports work without flags. Duplicate
headers are renamed (`id_2`) and rows wider or narrower than the header are
padded/truncated, with the counts reported as WARNING and in `ragged_rows`.
Rows are all read into memory, so a file is fine up to roughly 100k rows
(200k x 7 columns: about 5s end to end).

Command name is `csvtool` (package name `csvtool`, import as `csvtool.analyse`
etc. in Python).

Cleaning order: nullify blanks -> drop exact duplicates -> coerce numeric
columns to numbers (a column is coerced only if all non-blank values are
numeric) -> impute remaining gaps. Default strategy is median for numeric
columns and mode for text columns; --strategy overrides the numeric one.
Export writes imputed data by default; use --no-clean for the raw values.

### Per-column rules

Per-column control via a JSON file and `--rules FILE.json`:

    {
      "default": {"impute": true, "strategy": "median"},
      "Age":     {"strategy": "mean"},
      "Price":   {"impute": false},
      "id":      {"drop_if_missing": true},
      "Notes":   {"coerce": false, "impute": false}
    }

Each column accepts `coerce` (bool), `impute` (bool),
`drop_if_missing` (bool) and `strategy` (median|mean|mode). `"default"` is
the fallback for any column not listed; a bare string like `"Age": "mean"`
is shorthand for `{"strategy": "mean"}`. Unknown columns in the file are
ignored.

`drop_if_missing` drops any row where that column is blank (whitespace
counts as blank). It runs after
duplicate removal, so duplicates are counted on the full data. Use
`{"default": {"impute": false}}` together with it when you want rows dropped
rather than filled.

Example: `--rules /tmp/rules.json --export out.csv` keeps Price unfilled
while still imputing Age with the mean, and coerces nothing else.

With `drop_if_missing` the report gains `rows_dropped_missing`, and
`output_rows` now means the final row count, so `input_rows =
output_rows + rows_dropped_missing + dropped_duplicates` holds. The export is
shorter. For example, dropping rows where `id` or `Age` is blank
removes the id-less row and Sarah's blank Age, leaving 8 of 9 rows:

    CLEANING:
      input rows:            9
      output rows:           9        # after dedupe, before row filtering
      duplicates dropped:    0
      blanks nullified:      2
      rows_dropped_missing:  1        # rows dropped by drop_if_missing

    Rows: 8 (9 input - 1 dropped). With both id and Age set to drop, only
    one row actually qualifies in this sample: the id-less row also has a
    blank Age, so it is removed once, not twice. A CSV with separate
    offenders in the two columns would drop 2.

    Exported 8 rows to out.csv (5 columns)

`--json` writes the profile. `--export` writes the cleaned dataset as CSV and
is independent of `--json` (use both, or either). `--no-clean` profiles the
raw data without nullifying blanks or dropping duplicates.

The report includes per-column summary statistics (count/mean/median/min/max)
for fully numeric columns; blanks are excluded from those calculations.

## Test

    pytest

## Verified (2026-12-14)

  49 passed
  default run exits 0, prints the report including summary statistics
  --export writes the cleaned CSV independently of --json
  duplicates dropped on export (3-row dup file -> 2 rows)
  imputation fills numeric gaps (median/mean) and text gaps (mode)
  --strategy mean and --strategy mode both run
  whole-number columns stay ints in exported CSV, .5 medians stay float
  per-column rules override strategy / imputation / coercion
  "default" fallback and string shorthand work
  rules file loaded through analyse(), missing file raises
  drop_if_missing removes rows and counts them in rows_dropped_missing
  drop rules compose with dedupe and with per-column imputation off
  missing file -> error on stderr, exit 1
  non-CSV extension -> error on stderr, exit 1
  --json writes valid JSON plus the cleaned CSV