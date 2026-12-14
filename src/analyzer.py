"""High-level pipeline: load -> clean -> profile, plus report rendering."""

import json
from pathlib import Path

from cleaner import clean_records
from inspector import inspect_dataset
from loader import load_csv, write_csv


def analyse(file_path, drop_duplicates=True, clean=True):
    """Load a CSV and return (profile, cleaned_records, columns)."""
    loaded = load_csv(file_path)
    columns = loaded["columns"]
    records = loaded["records"]

    if not clean:
        profile = inspect_dataset(loaded)
        return profile, records, columns

    cleaned, clean_report = clean_records(records, columns,
                                        drop_duplicates=drop_duplicates)
    profile = inspect_dataset({"columns": columns, "records": cleaned},
                            clean_report=clean_report)
    return profile, cleaned, columns


def render(profile):
    """Format a profile dict as text."""
    lines = ["===== DATASET INSPECTION =====",
             f"Rows: {profile['rows']}",
             f"Columns: {profile['columns']}"]

    cleaning = profile.get("cleaning")
    if cleaning is not None:
        lines += ["", "CLEANING:",
                 f"  input rows:            {cleaning['input_rows']}",
                 f"  output rows:           {cleaning['output_rows']}",
                 f"  duplicates dropped:    {cleaning['dropped_duplicates']}",
                 f"  blanks nullified:      {cleaning['nullified_blanks']}"]

    lines += ["", "MISSING VALUES:"]
    for column, count in profile["missing_values"].items():
        lines.append(f"  {column}: {count}")

    lines += ["", f"Duplicate records: {profile['duplicates']}"]

    lines += ["", "UNIQUE VALUES:"]
    for column, count in profile["unique_values"].items():
        lines.append(f"  {column}: {count}")

    lines += ["", "COLUMN TYPES:"]
    for column, dtype in profile["column_types"].items():
        lines.append(f"  {column}: {dtype}")

    return "\n".join(lines)


def analyse_to_json(file_path, out_path, **kwargs):
    """Run analyse() and write the profile as JSON. Returns the profile."""
    profile, cleaned, columns = analyse(file_path, **kwargs)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(profile, indent=2) + "\n", encoding="utf-8")
    write_csv(out_path.with_suffix(".cleaned.csv"), columns, cleaned)
    return profile