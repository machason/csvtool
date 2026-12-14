"""Load and write CSV files as a list of row dictionaries.

All values are returned/written as strings. Type coercion and blank handling
belong to cleaner.py; profiling belongs to inspector.py.
"""

import csv
from pathlib import Path


def _dedupe_columns(fieldnames):
    """Return (columns, mapping): mapping is {original header: final column}."""
    columns = []
    mapping = {}
    seen = {}
    for name in fieldnames:
        base = (name or "").strip() or "column"
        if base in seen:
            seen[base] += 1
            final = f"{base}_{seen[base]}"
        else:
            seen[base] = 1
            final = base
        mapping[name] = final
        columns.append(final)
    return columns, mapping


def load_csv(file_path):
    """Load a CSV file into {"columns": [...], "records": [{col: str, ...}]}.

    Detects the delimiter (comma, semicolon, tab, pipe) and strips a BOM.
    Duplicate or empty headers are renamed (id_2, column_1). Rows wider or
    narrower than the header are padded/truncated; the returned dict includes
    ragged_rows / ragged_cells so the caller can report them.

    Raises:
        FileNotFoundError: the path does not exist.
        ValueError: not a .csv, empty file, no header row, or undelimited.
    """
    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    if file_path.suffix.lower() != ".csv":
        raise ValueError("Only CSV files are supported.")

    with file_path.open(mode="r", encoding="utf-8-sig", newline="") as file:
        sample = file.read(65536)
        file.seek(0)
        if not sample.strip():
            raise ValueError("CSV file is empty.")

        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel

        reader = csv.reader(file, dialect=dialect)
        try:
            header = next(reader)
        except StopIteration:
            raise ValueError("CSV file has no headers.")

        columns, mapping = _dedupe_columns(header)
        width = len(columns)

        records = []
        ragged_rows = 0
        ragged_cells = 0
        for row in reader:
            if not row or all(cell.strip() == "" for cell in row):
                continue  # skip blank lines
            if len(row) != width:
                ragged_rows += 1
                ragged_cells += abs(len(row) - width)
            if len(row) < width:
                row = row + [""] * (width - len(row))
            else:
                row = row[:width]
            record = {col: row[idx] for idx, col in enumerate(columns)}
            records.append(record)

    return {"columns": columns, "records": records,
            "ragged_rows": ragged_rows, "ragged_cells": ragged_cells}


def write_csv(file_path, columns, records):
    """Write rows to a CSV file, mapping None to an empty field."""
    file_path = Path(file_path)
    file_path.parent.mkdir(parents=True, exist_ok=True)

    with file_path.open(mode="w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in records:
            writer.writerow({col: "" if row.get(col) is None else row.get(col)
                             for col in columns})