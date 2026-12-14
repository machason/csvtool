"""Load and write CSV files as a list of row dictionaries.

All values are returned/written as strings. Type coercion and blank handling
belong to cleaner.py; profiling belongs to inspector.py.
"""

import csv
from pathlib import Path


def load_csv(file_path):
    """Load a CSV file into {"columns": [...], "records": [{col: str, ...}, ...]}.

    Raises:
        FileNotFoundError: the path does not exist.
        ValueError: the path is not a .csv file, or the file has no header row.
    """
    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    if file_path.suffix.lower() != ".csv":
        raise ValueError("Only CSV files are supported.")

    with file_path.open(mode="r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        if not reader.fieldnames:
            raise ValueError("CSV file has no headers.")

        columns = [name.strip() for name in reader.fieldnames]
        records = [
            {(name or "").strip(): (value if value is not None else "")
             for name, value in row.items()}
            for row in reader
        ]

    return {"columns": columns, "records": records}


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