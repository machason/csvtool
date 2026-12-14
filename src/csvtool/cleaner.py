"""Clean rows: nullify blanks, coerce numeric columns, drop exact duplicates,
and optionally impute missing values.

Pipeline order matters and is fixed: nullify blanks -> drop duplicates ->
coerce numeric columns -> impute remaining gaps. Coercion runs after duplicate
removal so a duplicate can't mask a parse failure.
"""

MISSING = None


def _normalise(value):
    """Map None and whitespace-only strings to None; strip everything else."""
    if value is None:
        return None
    text = str(value).strip()
    return text if text != "" else None


def _parse_number(value):
    """Return a float, or None if the value is not numeric."""
    if value is None:
        return None
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return None


def _is_numeric_column(values):
    """True if every non-blank value parses as a number and at least one exists."""
    parsed = [_parse_number(v) for v in values]
    if not any(p is not None for p in parsed):
        return False
    return all(p is not None for p in parsed)


def clean_records(records, columns, drop_duplicates=True):
    """Return (cleaned_records, report).

    - Blanks (None or whitespace-only) become None and are counted.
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


def _resolve_rules(rules, columns, strategy):
    """Normalise a per-column rules mapping into {column: settings}.

    settings keys: coerce (bool), impute (bool), strategy (str|None).
    Missing entries fall back to the global defaults: coerce=True,
    impute=True, strategy=<given strategy>.

    rules may be:
      None                                   -> global defaults
      {"Age": {"strategy": "mean"}, ...}
      {"default": {"coerce": False}, ...}    -> "default" is the fallback
      {"Age": "mean"}                        -> shorthand for strategy
    """
    resolved = {}
    rules = rules or {}
    fallback = rules.get("default") or {}
    if isinstance(fallback, str):
        fallback = {"strategy": fallback}

    for column in columns:
        entry = rules.get(column, fallback)
        if isinstance(entry, str):
            entry = {"strategy": entry}
        entry = dict(entry or {})

        coerce = entry.get("coerce")
        if coerce is None:
            coerce = True

        impute = entry.get("impute")
        if impute is None:
            impute = True

        drop_if_missing = entry.get("drop_if_missing")
        if drop_if_missing is None:
            drop_if_missing = False

        column_strategy = entry.get("strategy", strategy)
        if entry.get("strategy") is None:
            column_strategy = None

        resolved[column] = {"coerce": coerce, "impute": impute,
                           "drop_if_missing": drop_if_missing,
                           "strategy": column_strategy}

    return resolved


def _is_blank(value):
    """True for None and whitespace-only strings."""
    return value is None or (isinstance(value, str) and value.strip() == "")


def drop_rows_with_missing(records, columns, drop_columns):
    """Drop rows where any column in drop_columns is blank.

    Returns (kept_rows, dropped_count). Rows are copied, the input is not
    modified. Columns in drop_columns that do not exist are ignored.
    """
    drop_columns = [c for c in drop_columns if c in columns]
    if not drop_columns:
        return [dict(row) for row in records], 0

    kept, dropped = [], 0
    for row in records:
        if any(_is_blank(row.get(column)) for column in drop_columns):
            dropped += 1
            continue
        kept.append(dict(row))
    return kept, dropped


# Column names that look like identifiers rather than measurements.
# These are kept as text so leading zeros ("007"), dashes ("A-01") and
# similar formatting survive the round trip.
IDENTITY_PATTERNS = (
    "id", "ids", "uuid", "guid", "key", "code", "postcode", "zip",
    "zipcode", "phone", "mobile", "account", "iban", "swift", "isin",
    "reg", "reg_no", "reference", "ref", "sku", "isbn", "vat",
    "ssn", "pin", "employee_no", "student_no", "dob", "date",
)


def is_identifier_column(column):
    """True if the column name looks like an identifier rather than a measure."""
    name = (column or "").strip().lower()
    if not name:
        return False
    # exact matches first: "date" is never a measure to coerce
    if name in IDENTITY_PATTERNS:
        return True
    # then suffix/prefix style: "order_id", "user_code", "zip_code"
    if any(name == f"{base}_{suffix}" or name == f"{prefix}_{base}"
           for base in ("id", "code", "no", "number")
           for suffix in ("", "no") for prefix in ("",)):
        pass
    tokens = name.replace("-", "_").replace(" ", "_").split("_")
    if any(token in IDENTITY_PATTERNS for token in tokens):
        return True
    # "zipcode" without underscore, "phonenumber"
    if any(name.startswith(base) or name.endswith(base)
           for base in ("zipcode", "postcode", "phonenumber", "accountno")):
        return True
    return False


def coerce_numeric(records, columns, rules=None, strategy=None,
                   force_coerce=None):
    """Convert numeric string columns to int/float, in place on copies.

    A column is coerced only if every non-blank value parses as a number, so
    "32, Mary" in a column never half-converts. Blank cells stay None.
    Per-column control: rules[col]["coerce"] = False skips that column.

    Returns (records, report) where report maps column -> {"converted": n} and
    report["_skipped"] lists columns left as text (including disabled ones).
    """
    settings = _resolve_rules(rules, columns, strategy or "median")
    out = [dict(row) for row in records]
    report = {}
    skipped = []
    text_kept = []

    for column in columns:
        if not settings[column]["coerce"]:
            skipped.append(column)
            continue
        # Identifier-like columns keep their original text: coercing "007" to
        # 7 destroys leading zeros (postcodes, account numbers, ids). Only an
        # explicit opt-in can override this.
        if (is_identifier_column(column)
                and not (force_coerce and column in force_coerce)):
            text_kept.append(column)
            continue

        values = [row.get(column) for row in out]
        present = [v for v in values if v is not None]
        if not _is_numeric_column(present):
            if present:
                skipped.append(column)
            continue

        converted = 0
        for row in out:
            value = row.get(column)
            if value is None:
                continue
            number = _parse_number(value)
            if number is not None:
                # keep whole numbers as ints so exported CSV stays tidy
                row[column] = int(number) if number.is_integer() else number
                converted += 1
        report[column] = {"converted": converted}

    report["_skipped"] = skipped
    if text_kept:
        report["_text_kept"] = text_kept
        # identifiers are skipped by policy, not by data, so surface them
        # in the same place as genuinely non-numeric columns
        skipped.extend(text_kept)
    return out, report


def _mode(values):
    """Most common value; ties go to the first encountered. None if empty."""
    best, best_count = None, 0
    counts = {}
    for v in values:
        if v is None:
            continue
        counts[v] = counts.get(v, 0) + 1
        if counts[v] > best_count:
            best, best_count = v, counts[v]
    return best


def impute_missing(records, columns, strategy="median", rules=None):
    """Fill None cells in place on copies.

    Per-column rules override the global strategy: rules[col]["strategy"] picks
    median/mean/mode for that column, and rules[col]["impute"] = False skips it.
    Numeric columns use the numeric strategy; text columns always use the mode.

    Columns that are entirely blank are left empty (no value to estimate from).
    Returns (records, report); report maps column -> {"filled": n,
    "strategy": ..., "value": ...}.
    """
    settings = _resolve_rules(rules, columns, strategy)
    out = [dict(row) for row in records]
    report = {}

    for column in columns:
        if not settings[column]["impute"]:
            continue

        blanks = [i for i, row in enumerate(out) if row.get(column) is None]
        if not blanks:
            continue

        present = [row.get(column) for row in out if row.get(column) is not None]
        if not present:
            continue  # entirely blank: nothing to estimate from

        present = [str(v) for v in present]
        numeric = _is_numeric_column(present)
        column_strategy = settings[column]["strategy"] or strategy
        fill_value = None
        used = column_strategy

        if column_strategy == "mode" or not numeric:
            fill_value = _mode(present)
            used = "mode"
        else:
            numbers = [float(v) for v in present]
            if column_strategy == "mean":
                fill_value = sum(numbers) / len(numbers)
            else:
                ordered = sorted(numbers)
                n = len(ordered)
                fill_value = (ordered[n // 2] if n % 2
                              else (ordered[n // 2 - 1] + ordered[n // 2]) / 2)
            # keep integer-valued fills as ints so the export stays tidy
            if float(fill_value).is_integer():
                fill_value = int(fill_value)
            used = "mean" if column_strategy == "mean" else "median"

        for i in blanks:
            out[i][column] = fill_value

        report[column] = {"filled": len(blanks), "strategy": used,
                          "value": fill_value}

    return out, report


def clean_dataset(data, numeric_fill_columns=None, strategy="median"):
    """Clean a dataset: drop duplicates, coerce numerics, impute.

    Kept for backwards compatibility. numeric_fill_columns, if given, restricts
    imputation to those columns; otherwise every column with gaps is imputed.
    """
    columns = data["columns"]
    records = [dict(row) for row in data["records"]]

    cleaned, report = clean_records(records, columns, drop_duplicates=True)
    cleaned, coerced = coerce_numeric(cleaned, columns)
    report["coerced"] = {k: v for k, v in coerced.items() if not k.startswith("_")}
    report["coercion_skipped"] = coerced.get("_skipped", [])

    targets = numeric_fill_columns or columns
    imputed_records, imputed = impute_missing(cleaned, [c for c in targets
                                                      if c in columns],
                                             strategy=strategy)
    report["imputed"] = imputed

    return {
        "columns": columns,
        "records": imputed_records,
        "duplicates_removed": report["dropped_duplicates"],
        "nullified_blanks": report["nullified_blanks"],
        "imputed_values": imputed,
    }


def clean_all(records, columns, drop_duplicates=True, coerce=True,
              impute=True, strategy="median", rules=None,
              force_coerce=None):
    """Full clean: nullify -> dedupe -> coerce -> impute.

    Per-column control via rules: {column: {"coerce": bool, "impute": bool,
    "strategy": "median"|"mean"|"mode"}, "default": {...}}.

    Returns (cleaned_records, report).
    """
    settings = _resolve_rules(rules, columns, strategy)
    input_rows = len(records)
    cleaned, report = clean_records(records, columns,
                                   drop_duplicates=drop_duplicates)

    report["input_rows"] = input_rows

    # Row filtering: drop rows with a missing key column. Runs after dedupe
    # so duplicates are counted on the full data, not the survivors.
    drop_columns = [c for c in columns if settings[c]["drop_if_missing"]]
    if drop_columns:
        cleaned, dropped_rows = drop_rows_with_missing(cleaned, columns,
                                                      drop_columns)
        report["rows_dropped_missing"] = dropped_rows
        report["output_rows"] = len(cleaned)
    else:
        report["rows_dropped_missing"] = 0

    if coerce:
        cleaned, coerced = coerce_numeric(cleaned, columns,
                                         rules=rules, strategy=strategy,
                                         force_coerce=force_coerce)
        report["coerced"] = {k: v for k, v in coerced.items()
                            if not k.startswith("_")}
        report["coercion_skipped"] = coerced.get("_skipped", [])

    if impute:
        cleaned, imputed = impute_missing(cleaned, columns,
                                         strategy=strategy, rules=rules)
        report["imputed"] = imputed

    report["rules"] = {c: dict(settings[c]) for c in columns}
    return cleaned, report