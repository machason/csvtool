"""Clean rows: normalise blanks, drop exact duplicates, and report what changed."""

MISSING = None


def _normalise(value):
    """Map None and whitespace-only strings to None; strip everything else."""
    if value is None:
        return None
    text = str(value).strip()
    return text if text != "" else None


def clean_records(records, columns, drop_duplicates=True):
    """Return (cleaned_records, report).

    - Blanks (None or whitespace-only) become None.
    - With drop_duplicates=True, rows identical across all columns keep the
      first occurrence and are counted in report["dropped_duplicates"].
    """
    cleaned = []
    seen = set()
    dropped_duplicates = 0
    nullified_blanks = 0

    for row in records:
        normalised = {}
        for column in columns:
            original = row.get(column)
            if original is None:
                normalised[column] = None
                continue
            text = str(original).strip()
            if text == "":
                normalised[column] = None
                nullified_blanks += 1
            else:
                normalised[column] = text

        if drop_duplicates:
            key = tuple(normalised[column] for column in columns)
            if key in seen:
                dropped_duplicates += 1
                continue
            seen.add(key)

        cleaned.append(normalised)

    report = {
        "input_rows": len(records),
        "output_rows": len(cleaned),
        "dropped_duplicates": dropped_duplicates,
        "nullified_blanks": nullified_blanks,
 

    }

    return cleaned, report

 
from statistics import median


def clean_dataset(data, numeric_fill_columns=None):
    """
    Clean a dataset by removing duplicate records
    and optionally filling missing numeric values.

    The original dataset is not modified.
    """

    columns = data["columns"]

    # Create a copy of the records
    records = [row.copy() for row in data["records"]]

    # Step 1: Remove exact duplicate records
    unique_records = []
    seen = set()
    duplicates_removed = 0

    for row in records:
        record_tuple = tuple(row.get(column) for column in columns)

        if record_tuple in seen:
            duplicates_removed += 1
        else:
            seen.add(record_tuple)
            unique_records.append(row)

    records = unique_records

    # Step 2: Fill selected missing numeric values
    imputed_values = {}

    if numeric_fill_columns:
        for column in numeric_fill_columns:

            if column not in columns:
                raise ValueError(f"Column not found: {column}")

            valid_values = []

            for row in records:
                value = row.get(column, "")

                if value is not None and value.strip() != "":
                    try:
                        valid_values.append(float(value))
                    except ValueError:
                        raise ValueError(
                            f"Column '{column}' contains non-numeric data."
                        )

            if not valid_values:
                raise ValueError(
                    f"Cannot calculate median for '{column}'."
                )

            column_median = median(valid_values)
            filled_count = 0

            for row in records:
                value = row.get(column, "")

                if value is None or value.strip() == "":
                    row[column] = str(column_median)
                    filled_count += 1

            imputed_values[column] = {
                "median": column_median,
                "filled": filled_count
            }

    return {
        "columns": columns,
        "records": records,
        "duplicates_removed": duplicates_removed,
        "imputed_values": imputed_values
    }
   
