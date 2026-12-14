"""Profile a loaded dataset: size, completeness, duplicates, distinct counts,
types, and summary statistics for numeric columns.

Types are inferred from non-blank values only, so a column with one blank is
still judged on the values that exist.
"""

from statistics import mean, median


def _is_integer(values):
    return all(v.lstrip("+-").isdigit() for v in values)


def _is_decimal(values):
    for v in values:
        try:
            float(v)
        except ValueError:
            return False
    return True


def _numeric_values(values):
    """Parse non-blank strings as floats; returns None if not all numeric."""
    parsed = []
    for v in values:
        try:
            parsed.append(float(v))
        except ValueError:
            return None
    return parsed


def summarize_numeric(values):
    """Mean/median/min/max for a list of non-blank numeric strings.

    Returns {"count", "mean", "median", "min", "max"} with None fields when
    there is not enough data, or None if the values are not numeric.
    """
    parsed = _numeric_values(values)
    if parsed is None:
        return None
    if not parsed:
        return {"count": 0, "mean": None, "median": None, "min": None, "max": None}
    return {
        "count": len(parsed),
        "mean": mean(parsed),
        "median": median(parsed),
        "min": min(parsed),
        "max": max(parsed),
    }


def inspect_dataset(data, clean_report=None):
    """Return a dict describing the dataset.

    Args:
        data: {"columns": [...], "records": [{col: str|None, ...}]} from loader.
        clean_report: optional report from cleaner.clean_records, included as
            "cleaning" in the output when supplied.
    """
    columns = list(data["columns"])
    records = list(data["records"])
    ragged_rows = data.get("ragged_rows", 0)
    ragged_cells = data.get("ragged_cells", 0)

    # Work from a normalised view so missing counting and type inference agree.
    normalised = [
        {col: (None if row.get(col) is None or str(row.get(col)).strip() == ""
               else str(row.get(col)).strip())
         for col in columns}
        for row in records
    ]

    missing_values = {}
    unique_values = {}
    column_types = {}
    summary_stats = {}

    for column in columns:
        values = [row[column] for row in normalised if row[column] is not None]
        missing_values[column] = len(records) - len(values)

        unique_values[column] = len(set(values)) if values else 0

        if not values:
            column_types[column] = "Empty"
        elif _is_integer(values):
            column_types[column] = "Integer"
        elif _is_decimal(values):
            column_types[column] = "Decimal"
        else:
            column_types[column] = "Text"

        stats = summarize_numeric(values)
        # Only report stats for columns that are fully numeric; Text columns
        # return None. Integer/Decimal columns get real numbers.
        if stats is not None and values:
            summary_stats[column] = stats

    seen = set()
    duplicates = 0
    for row in normalised:
        key = tuple(row[col] for col in columns)
        if key in seen:
            duplicates += 1
        else:
            seen.add(key)

    report = {
        "rows": len(records),
        "columns": len(columns),
        "ragged_rows": ragged_rows,
        "ragged_cells": ragged_cells,
        "missing_values": missing_values,
        "duplicates": duplicates,
        "unique_values": unique_values,
        "column_types": column_types,
        "summary_stats": summary_stats,
    }
    if clean_report is not None:
        report["cleaning"] = clean_report
    return report