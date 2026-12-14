"""High-level pipeline: load -> clean -> profile, plus report rendering."""

import json
from pathlib import Path

from .cleaner import clean_all
from .inspector import inspect_dataset
from .loader import load_csv, write_csv


def load_rules(path):
    """Read a per-column rules JSON file. Returns the rules dict."""
    if not path:
        return None
    import json as _json
    with open(path, encoding="utf-8") as handle:
        return _json.load(handle)


def analyse(file_path, drop_duplicates=True, coerce=True, impute=True,
            strategy="median", rules=None, clean=True, force_coerce=None):
    """Load a CSV and return (profile, cleaned_records, columns).

    With clean=False the raw loaded data is profiled untouched.
    `rules` is a per-column dict (see cleaner._resolve_rules) or a path to a
    JSON file containing one.
    """
    if isinstance(rules, (str, Path)):
        rules = load_rules(rules)

    loaded = load_csv(file_path)
    columns = loaded["columns"]
    records = loaded["records"]

    if not clean:
        profile = inspect_dataset(loaded)
        return profile, records, columns

    cleaned, clean_report = clean_all(
        records, columns,
        drop_duplicates=drop_duplicates,
        coerce=coerce,
        impute=impute,
        strategy=strategy,
        rules=rules,
        force_coerce=force_coerce,
    )
    profile = inspect_dataset({"columns": columns, "records": cleaned},
                            clean_report=clean_report)
    return profile, cleaned, columns


def render(profile):
    """Format a profile dict as text."""
    lines = ["===== DATASET INSPECTION =====",
             f"Rows: {profile['rows']}",
             f"Columns: {profile['columns']}"]
    if profile.get("ragged_rows"):
        lines.append(f"WARNING: {profile['ragged_rows']} row(s) wider/narrower "
                     f"than the header ({profile['ragged_cells']} cell(s) "
                     f"lost or padded)")

    cleaning = profile.get("cleaning")
    if cleaning is not None:
        lines += ["", "CLEANING:",
                 f"  input rows:            {cleaning['input_rows']}",
                 f"  output rows:           {cleaning['output_rows']}",
                 f"  duplicates dropped:    {cleaning['dropped_duplicates']}",
                 f"  blanks nullified:      {cleaning['nullified_blanks']}",
                 f"  rows dropped (missing):{cleaning['rows_dropped_missing']:>6}"]

        imputed = cleaning.get("imputed") or {}
        if imputed:
            lines += ["", "IMPUTED:"]
            for column, info in imputed.items():
                lines.append(f"  {column}: {info['filled']} blank(s) filled "
                             f"with {info['strategy']} = {info['value']}")

        coerced = cleaning.get("coerced") or {}
        if coerced:
            lines += ["", "COERCED TO NUMBER:"]
            for column, info in coerced.items():
                lines.append(f"  {column}: {info['converted']} value(s)")

    lines += ["", "MISSING VALUES:"]
    for column, count in profile["missing_values"].items():
        lines.append(f"  {column}: {count}")

    lines += ["", f"Duplicate records: {profile['duplicates']}"]

    lines += ["", "UNIQUE VALUES:"]
    for column, count in profile["unique_values"].items():
        lines.append(f"  {column}: {count}")

    stats = profile.get("summary_stats") or {}
    if stats:
        lines += ["", "SUMMARY STATISTICS (numeric columns):"]
        for column, s in stats.items():
            lines.append(f"  {column}:")
            lines.append(f"    count: {s['count']}")
            lines.append(f"    mean:   {s['mean']:.4f}")
            lines.append(f"    median: {s['median']:.4f}")
            lines.append(f"    min:    {s['min']:.4f}")
            lines.append(f"    max:    {s['max']:.4f}")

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


def export_cleaned(file_path, out_path, **kwargs):
    """Write the cleaned dataset to out_path. Returns (rows_written, columns)."""
    profile, cleaned, columns = analyse(file_path, **kwargs)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    write_csv(out_path, columns, cleaned)
    return len(cleaned), columns