"""Profile a loaded dataset: size, completeness, duplicates, distinct counts, types.

Types are inferred from non-blank values only, so a column with one blank is
still judged on the values that exist.
"""


def _is_integer(values):
    return all(v.lstrip("+-").isdigit() for v in values)


def _is_decimal(values):
    for v in values:
        try:
            float(v)
        except ValueError:
            return False
    return True


def inspect_dataset(data, clean_report=None):
    """Return a dict describing the dataset.

    Args:
        data: {"columns": [...], "records": [{col: str|None, ...}]} from loader.
        clean_report: optional report from cleaner.clean_records, included as
            "cleaning" in the output when supplied.
    """
    columns = list(data["columns"])
    records = list(data["records"])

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
        "missing_values": missing_values,
        "duplicates": duplicates,
        "unique_values": unique_values,
        "column_types": column_types,
    }
    if clean_report is not None:
        report["cleaning"] = clean_report
    return report