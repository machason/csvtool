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