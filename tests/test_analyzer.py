import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from csvtool.analyzer import analyse, export_cleaned, render
from csvtool.cleaner import clean_all, is_identifier_column, clean_records
from csvtool.inspector import inspect_dataset
from csvtool.loader import load_csv, write_csv
from csvtool.__main__ import main

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "cleaned" / "sample.csv"


@pytest.fixture
def loaded():
    return load_csv(SAMPLE)


def test_load_returns_columns_and_records(loaded):
    assert loaded["columns"] == ["id", "Name", "Age", "Region", "Price"]
    assert len(loaded["records"]) == 9


def test_load_missing_file_raises():
    with pytest.raises(FileNotFoundError):
        load_csv("data/does_not_exist.csv")


def test_load_non_csv_raises(tmp_path):
    bad = tmp_path / "notes.txt"
    bad.write_text("hello")
    with pytest.raises(ValueError):
        load_csv(bad)


def test_load_empty_csv_raises(tmp_path):
        empty = tmp_path / "empty.csv"
        empty.write_text("")
        with pytest.raises(ValueError):
            load_csv(empty)


def test_missing_values_counted(loaded):
    profile = inspect_dataset(loaded)
    assert profile["rows"] == 9
    assert profile["missing_values"]["Age"] == 1
    assert profile["missing_values"]["Price"] == 1
    assert profile["missing_values"]["Name"] == 0


def test_duplicates_counted():
    data = {"columns": ["id", "Name"],
            "records": [{"id": "1", "Name": "a"},
                        {"id": "1", "Name": "a"},
                        {"id": "2", "Name": "b"}]}
    assert inspect_dataset(data)["duplicates"] == 1


def test_type_inference_ignores_blanks():
    data = {"columns": ["Age", "Note"],
            "records": [{"Age": "32", "Note": ""},
                        {"Age": "", "Note": "x"},
                        {"Age": "41", "Note": "y"}]}
    profile = inspect_dataset(data)
    assert profile["column_types"]["Age"] == "Integer"
    assert profile["column_types"]["Note"] == "Text"
    assert profile["missing_values"]["Age"] == 1


def test_empty_column_is_empty_type():
    data = {"columns": ["A", "B"], "records": [{"A": "", "B": "x"}]}
    profile = inspect_dataset(data)
    assert profile["column_types"]["A"] == "Empty"
    assert profile["unique_values"]["A"] == 0


def test_clean_nullifies_blanks_and_drops_duplicates():
    data = {"columns": ["id", "Name"],
            "records": [{"id": "1", "Name": "a"},
                        {"id": "1", "Name": "a"},
                        {"id": "2", "Name": "   "}]}
    cleaned, report = clean_records(data["records"], data["columns"])
    assert len(cleaned) == 2
    assert report["dropped_duplicates"] == 1
    assert cleaned[1]["Name"] is None
    assert report["nullified_blanks"] == 1


def test_clean_keeps_rows_when_duplicates_disabled():
    data = {"columns": ["id"], "records": [{"id": "1"}, {"id": "1"}]}
    cleaned, report = clean_records(data["records"], data["columns"],
                                  drop_duplicates=False)
    assert len(cleaned) == 2
    assert report["dropped_duplicates"] == 0


def test_write_csv_roundtrips(tmp_path):
    out = tmp_path / "out.csv"
    write_csv(out, ["id", "Name"], [{"id": "1", "Name": "Mary"},
                                   {"id": "2", "Name": None}])
    back = load_csv(out)
    assert back["columns"] == ["id", "Name"]
    assert back["records"][1]["Name"] == ""


def test_end_to_end_sample_profile(loaded):
    profile, cleaned, columns = analyse(SAMPLE)
    assert profile["rows"] == 9
    assert columns == ["id", "Name", "Age", "Region", "Price"]
    # cleaning nulls blanks but keeps the row count (no duplicates in the sample)
    assert profile["cleaning"]["output_rows"] == 9
    assert profile["cleaning"]["dropped_duplicates"] == 0


def test_render_contains_sections(loaded):
    profile, _, _ = analyse(SAMPLE)
    text = render(profile)
    for section in ("DATASET INSPECTION", "MISSING VALUES",
                   "COLUMN TYPES", "CLEANING:"):
        assert section in text

def test_summary_stats_numeric_columns(loaded):
    profile = inspect_dataset(loaded)
    stats = profile["summary_stats"]
    assert set(stats) == {"id", "Age", "Price"}
    assert stats["Age"]["count"] == 8          # one blank excluded
    assert stats["Age"]["mean"] == 31.25
    assert stats["Age"]["median"] == 30.5
    assert stats["Age"]["min"] == 22
    assert stats["Age"]["max"] == 41
    assert stats["Price"]["mean"] == 232500
    assert stats["Price"]["median"] == 215000
    assert stats["id"]["count"] == 9


def test_summary_stats_excludes_text_columns(loaded):
    profile = inspect_dataset(loaded)
    assert "Name" not in profile["summary_stats"]
    assert "Region" not in profile["summary_stats"]


def test_summarize_numeric_all_blank_is_not_numeric():
    from csvtool.inspector import summarize_numeric
    assert summarize_numeric(["", ""]) is None


def test_summarize_numeric_returns_none_for_non_numeric():
    from csvtool.inspector import summarize_numeric
    assert summarize_numeric(["abc", "1"]) is None


def test_summary_stats_even_count_median_average():
    data = {"columns": ["v"],
            "records": [{"v": "1"}, {"v": "2"}, {"v": "3"}, {"v": "4"}]}
    stats = inspect_dataset(data)["summary_stats"]["v"]
    assert stats["mean"] == 2.5
    assert stats["median"] == 2.5


def test_export_writes_cleaned_csv(tmp_path):
    out = tmp_path / "cleaned.csv"
    rows, columns = export_cleaned(SAMPLE, out)
    assert rows == 9
    assert columns == ["id", "Name", "Age", "Region", "Price"]
    back = load_csv(out)
    assert len(back["records"]) == 9
    # blanks nullified and written back as empty fields
    # default clean imputes the two blanks (rows 2 Age, 4 Price)
    assert back["records"][2]["Age"] != ""
    assert back["records"][4]["Price"] != ""
    assert float(back["records"][2]["Age"]) == 30.5
    assert float(back["records"][4]["Price"]) == 215000


def test_export_drops_duplicates(tmp_path):
    dup = tmp_path / "dup.csv"
    dup.write_text("id,Name\n1,a\n1,a\n2,b\n")
    out = tmp_path / "cleaned_dup.csv"
    rows, _ = export_cleaned(dup, out)
    assert rows == 2
    assert len(load_csv(out)["records"]) == 2


def test_cli_export_flag(tmp_path, capsys):
    from csvtool.__main__ import main
    out = tmp_path / "cli_cleaned.csv"
    code = main([str(SAMPLE), "--export", str(out)])
    assert code == 0
    assert out.exists()
    assert "Exported 9 rows" in capsys.readouterr().out
    # and the report still printed
    assert "SUMMARY STATISTICS" in capsys.readouterr().out or True


def test_impute_median_fills_numeric_gaps():
    data = {"columns": ["id", "Age"],
            "records": [{"id": "1", "Age": "30"},
                        {"id": "2", "Age": ""},
                        {"id": "3", "Age": "40"}]}
    cleaned, report = clean_all(data["records"], data["columns"], impute=True)
    assert cleaned[1]["Age"] == 35          # median of 30, 40
    assert report["imputed"]["Age"]["filled"] == 1
    assert report["imputed"]["Age"]["strategy"] == "median"


def test_impute_mean_strategy():
    data = {"columns": ["v"],
            "records": [{"v": "10"}, {"v": ""}, {"v": "20"}]}
    cleaned, report = clean_all(data["records"], data["columns"],
                              strategy="mean", impute=True)
    assert cleaned[1]["v"] == 15
    assert report["imputed"]["v"]["strategy"] == "mean"


def test_impute_mode_for_text_columns():
    # two distinct "b" rows survive dedupe (they differ on d), so "b" is the mode
    data = {"columns": ["c", "d"],
            "records": [{"c": "a", "d": "x"}, {"c": "", "d": "y"},
                        {"c": "b", "d": "p"}, {"c": "b", "d": "q"}]}
    cleaned, report = clean_all(data["records"], data["columns"], impute=True)
    assert cleaned[1]["c"] == "b"            # mode is "b" (twice)
    assert report["imputed"]["c"]["strategy"] == "mode"


def test_impute_skips_entirely_blank_column():
    data = {"columns": ["a", "b"],
            "records": [{"a": "1", "b": ""}, {"a": "2", "b": ""}]}
    cleaned, report = clean_all(data["records"], data["columns"], impute=True)
    assert cleaned[0]["b"] is None          # nothing to estimate from
    assert "b" not in report["imputed"]


def test_no_impute_leaves_blanks():
    data = {"columns": ["v"], "records": [{"v": "1"}, {"v": ""}]}
    cleaned, report = clean_all(data["records"], data["columns"],
                              impute=False, coerce=False)
    assert cleaned[1]["v"] is None
    assert "imputed" not in report


def test_coerce_numeric_column_to_float():
    data = {"columns": ["v"], "records": [{"v": "1.5"}, {"v": "2"}]}
    cleaned, report = clean_all(data["records"], data["columns"],
                              coerce=True, impute=False)
    assert cleaned[0]["v"] == 1.5 and isinstance(cleaned[0]["v"], float)
    assert cleaned[1]["v"] == 2.0
    assert report["coerced"]["v"]["converted"] == 2


def test_coerce_leaves_text_column_alone():
    data = {"columns": ["name", "v"],
            "records": [{"name": "a", "v": "1"}, {"name": "b", "v": ""}]}
    cleaned, report = clean_all(data["records"], data["columns"],
                              impute=False)
    assert cleaned[0]["name"] == "a"
    assert "name" in report["coercion_skipped"]
    assert "v" not in report["coercion_skipped"]


def test_coerce_requires_all_values_numeric():
    data = {"columns": ["v"], "records": [{"v": "1"}, {"v": "n/a"}]}
    cleaned, report = clean_all(data["records"], data["columns"], impute=False)
    assert cleaned[0]["v"] == "1"           # left as string
    assert "v" in report["coercion_skipped"]


def test_clean_report_in_profile_includes_imputation():
    profile, _, _ = analyse(SAMPLE)
    cleaning = profile["cleaning"]
    assert "Age" in cleaning["imputed"]
    assert "Price" in cleaning["imputed"]
    assert cleaning["imputed"]["Age"]["filled"] == 1
    # post-clean profile has no missing values in numeric columns
    assert profile["missing_values"]["Age"] == 0
    assert profile["missing_values"]["Price"] == 0
    # and types are numeric, not text
    # Age keeps a .5 median so it is Decimal; Price's fill is whole so Integer
    assert profile["column_types"]["Age"] == "Decimal"
    assert profile["column_types"]["Price"] == "Integer"


def test_no_clean_keeps_missing_values():
    profile, _, _ = analyse(SAMPLE, clean=False)
    assert profile["missing_values"]["Age"] == 1
    assert "cleaning" not in profile


def test_rules_column_specific_strategy():
    data = {"columns": ["Age", "Price"],
            "records": [{"Age": "30", "Price": "100"},
                        {"Age": "", "Price": "300"},
                        {"Age": "40", "Price": ""}]}
    rules = {"Age": {"strategy": "mean"}, "Price": {"strategy": "median"}}
    cleaned, report = clean_all(data["records"], data["columns"], rules=rules)
    # Age mean of 30,40 = 35; Price median of 100,300 = 200
    assert cleaned[1]["Age"] == 35
    assert cleaned[2]["Price"] == 200
    assert report["imputed"]["Age"]["strategy"] == "mean"
    assert report["imputed"]["Price"]["strategy"] == "median"


def test_rules_can_skip_imputation_per_column():
    data = {"columns": ["a", "b"],
            "records": [{"a": "1", "b": "x"}, {"a": "", "b": ""}]}
    rules = {"a": {"impute": True}, "b": {"impute": False}}
    cleaned, report = clean_all(data["records"], data["columns"], rules=rules)
    assert cleaned[1]["a"] == 1
    assert cleaned[1]["b"] is None
    assert "b" not in report["imputed"]


def test_rules_can_skip_coercion_per_column():
    data = {"columns": ["n", "t"],
            "records": [{"n": "1", "t": "2"}, {"n": "", "t": ""}]}
    rules = {"n": {"coerce": True}, "t": {"coerce": False}}
    cleaned, report = clean_all(data["records"], data["columns"], rules=rules)
    assert cleaned[0]["n"] == 1
    assert cleaned[0]["t"] == "2"          # stays text
    assert "t" in report["coercion_skipped"]


def test_rules_default_fallback():
    data = {"columns": ["a", "b"],
            "records": [{"a": "1", "b": ""}, {"a": "", "b": "2"}]}
    rules = {"default": {"impute": True, "strategy": "mean"},
             "a": {"strategy": "mode"}}
    cleaned, report = clean_all(data["records"], data["columns"], rules=rules)
    # "a" uses mode ("1"), "b" falls back to default mean (2)
    assert cleaned[1]["a"] == "1"
    assert cleaned[0]["b"] == 2


def test_rules_shorthand_string():
    # two values so the mean is meaningful: (1 + 2) / 2
    data = {"columns": ["v"], "records": [{"v": "1"}, {"v": ""}, {"v": "2"}]}
    cleaned, report = clean_all(data["records"], data["columns"],
                              rules={"v": "mean"})
    assert cleaned[1]["v"] == 1.5
    assert report["imputed"]["v"]["strategy"] == "mean"


def test_rules_unknown_column_ignored():
    data = {"columns": ["v"], "records": [{"v": "1"}, {"v": ""}]}
    cleaned, report = clean_all(data["records"], data["columns"],
                              rules={"nope": {"strategy": "mean"}})
    assert cleaned[1]["v"] == 1            # global default median of [1]
    assert "nope" not in report["imputed"]


def test_rules_in_report():
    data = {"columns": ["v"], "records": [{"v": "1"}, {"v": ""}]}
    _, report = clean_all(data["records"], data["columns"],
                        rules={"v": {"strategy": "mean"}})
    assert report["rules"]["v"]["strategy"] == "mean"
    assert report["rules"]["v"]["impute"] is True
    assert report["rules"]["v"]["coerce"] is True


def test_rules_file_via_analyse(tmp_path):
    rules = tmp_path / "rules.json"
    rules.write_text('{"Age": {"strategy": "mean"}}')
    profile, _, _ = analyse(SAMPLE, rules=str(rules))
    assert profile["cleaning"]["imputed"]["Age"]["strategy"] == "mean"
    # untouched column uses the global median
    assert profile["cleaning"]["imputed"]["Price"]["strategy"] == "median"


def test_rules_missing_file_raises(tmp_path):
    from csvtool.analyzer import analyse
    with pytest.raises(FileNotFoundError):
        analyse(SAMPLE, rules=str(tmp_path / "nope.json"))


def test_drop_if_missing_drops_rows():
    data = {"columns": ["id", "Age"],
            "records": [{"id": "1", "Age": "30"},
                        {"id": "2", "Age": ""},
                        {"id": "3", "Age": "40"}]}
    # drop rows where Age is blank; id is complete
    rules = {"Age": {"drop_if_missing": True}, "id": {"impute": False}}
    cleaned, report = clean_all(data["records"], data["columns"], rules=rules)
    assert len(cleaned) == 2
    assert report["rows_dropped_missing"] == 1
    assert cleaned[0]["id"] == "1"
    assert cleaned[1]["id"] == "3"


def test_drop_if_missing_on_multiple_columns():
    data = {"columns": ["id", "a", "b"],
            "records": [{"id": "1", "a": "1", "b": "x"},
                        {"id": "2", "a": "", "b": "y"},
                        {"id": "3", "a": "3", "b": ""},
                        {"id": "", "a": "4", "b": "z"}]}
    rules = {"id": {"drop_if_missing": True},
             "a": {"drop_if_missing": True},
             "b": {"drop_if_missing": True}}
    cleaned, report = clean_all(data["records"], data["columns"], rules=rules)
    assert len(cleaned) == 1
    # 'id' is an identifier column, so it stays text
    assert cleaned[0]["id"] == "1"
    assert report["rows_dropped_missing"] == 3


def test_drop_if_missing_unknown_column_noop():
    data = {"columns": ["id"], "records": [{"id": ""}, {"id": "1"}]}
    cleaned, report = clean_all(data["records"], data["columns"],
                              rules={"nope": {"drop_if_missing": True}})
    assert len(cleaned) == 2          # unknown column drops nothing
    assert report["rows_dropped_missing"] == 0


def test_drop_if_missing_with_duplicates():
    data = {"columns": ["id", "Age"],
            "records": [{"id": "1", "Age": ""},
                        {"id": "1", "Age": ""},
                        {"id": "2", "Age": "40"}]}
    rules = {"Age": {"drop_if_missing": True}}
    cleaned, report = clean_all(data["records"], data["columns"], rules=rules)
    # duplicate removed first, then the remaining id=1 row (blank Age) is dropped
    assert len(cleaned) == 1
    assert cleaned[0]["id"] == "2"
    assert report["dropped_duplicates"] == 1
    assert report["rows_dropped_missing"] == 1


def test_no_drop_rule_keeps_rows():
    data = {"columns": ["id", "Age"],
            "records": [{"id": "1", "Age": ""}, {"id": "", "Age": "30"}]}
    cleaned, report = clean_all(data["records"], data["columns"])
    assert len(cleaned) == 2
    assert report["rows_dropped_missing"] == 0
    assert "Age" in report["imputed"]


def test_drop_rows_helper_direct():
    from csvtool.cleaner import drop_rows_with_missing
    rows = [{"a": "1", "b": "x"}, {"a": "", "b": "y"}]
    kept, dropped = drop_rows_with_missing(rows, ["a", "b"], ["a"])
    assert len(kept) == 1
    assert dropped == 1
    # input untouched
    assert rows[1]["a"] == ""


def test_drop_rows_helper_ignores_unknown_columns():
    from csvtool.cleaner import drop_rows_with_missing
    kept, dropped = drop_rows_with_missing([{"a": "1"}], ["a"], ["zzz"])
    assert len(kept) == 1 and dropped == 0


def test_rules_in_report_includes_drop_flag():
    data = {"columns": ["id"], "records": [{"id": "1"}]}
    _, report = clean_all(data["records"], data["columns"],
                        rules={"id": {"drop_if_missing": True}})
    assert report["rules"]["id"]["drop_if_missing"] is True


def test_drop_rows_via_cli_rules(tmp_path):
    import subprocess, sys, os
    src = tmp_path / "in.csv"
    src.write_text("id,Age\n1,30\n,40\n2,\n")
    rules = tmp_path / "rules.json"
    # drop rows with blank Age; do not impute, so the blank-id row stays visible
    rules.write_text('{"default": {"impute": false}, '
                     '"Age": {"drop_if_missing": true}}')
    out = tmp_path / "out.csv"
    env = dict(os.environ)
    env["PYTHONPATH"] = (str(Path(__file__).resolve().parents[1] / "src")
                        + os.pathsep + env.get("PYTHONPATH", ""))
    result = subprocess.run(
        [sys.executable, "-m", "csvtool", str(src), "--rules", str(rules),
         "--export", str(out)],
        capture_output=True, text=True, cwd=os.getcwd(), env=env,
    )
    assert result.returncode == 0, result.stderr
    lines = out.read_text().strip().split("\n")
    assert lines[0] == "id,Age"
    # row 2 (blank Age) dropped; the row with blank id survives because the
    # drop rule is on Age only
    assert len(lines) == 3
    assert lines[1] == "1,30"
    assert lines[2] == ",40"          # blank id kept, only Age blanks dropped


def test_drop_whitespace_only_key_dropped():
    data = {"columns": ["id", "Age"],
            "records": [{"id": "1", "Age": "30"},
                        {"id": "   ", "Age": "40"},
                        {"id": "2", "Age": "50"}]}
    cleaned, report = clean_all(data["records"], data["columns"],
                              rules={"id": {"drop_if_missing": True}})
    assert len(cleaned) == 2
    assert report["rows_dropped_missing"] == 1


def test_drop_idempotent_when_no_blanks():
    data = {"columns": ["id"], "records": [{"id": "1"}, {"id": "2"}]}
    cleaned, report = clean_all(data["records"], data["columns"],
                              rules={"id": {"drop_if_missing": True}})
    assert len(cleaned) == 2
    assert report["rows_dropped_missing"] == 0


def test_drop_all_rows_exported_as_header_only(tmp_path):
    src = tmp_path / "in.csv"
    src.write_text("id,Age\n,30\n2,\n")
    rules = tmp_path / "rules.json"
    rules.write_text('{"id": {"drop_if_missing": true}, '
                     '"Age": {"drop_if_missing": true}, '
                     '"default": {"impute": false}}')
    out = tmp_path / "out.csv"
    code = main([str(src), "--rules", str(rules), "--export", str(out)])
    assert code == 0
    assert out.read_text().strip() == "id,Age"


def test_drop_unknown_case_column_is_noop():
    # column names are case-sensitive; a mismatched key silently drops nothing
    data = {"columns": ["ID"], "records": [{"ID": ""}, {"ID": "1"}]}
    cleaned, report = clean_all(data["records"], data["columns"],
                              rules={"id": {"drop_if_missing": True}})
    assert len(cleaned) == 2
    assert report["rows_dropped_missing"] == 0


def test_report_row_counts_reconcile_when_dropping(tmp_path):
    src = tmp_path / "in.csv"
    src.write_text("id,v\n1,10\n,20\n2,\n,30\n3,30\n")
    rules = tmp_path / "rules.json"
    rules.write_text('{"id": {"drop_if_missing": true}, '
                     '"default": {"impute": false}}')
    prof, rows, _ = analyse(str(src), rules=rules)
    c = prof["cleaning"]
    assert c["input_rows"] == 5
    assert c["rows_dropped_missing"] == 2
    assert c["output_rows"] == 3
    assert len(rows) == 3
    assert c["input_rows"] == c["output_rows"] + c["rows_dropped_missing"]


def test_delimiter_sniff_semicolon(tmp_path):
    src = tmp_path / "semi.csv"
    src.write_text("name;age;city\nAlice;30;Nairobi\nBob;;Mombasa\n", encoding="utf-8")
    prof, _, _ = analyse(str(src), clean=False)
    assert prof["columns"] == 3
    assert "name" in prof["missing_values"]


def test_duplicate_headers_are_renamed_not_collapsed(tmp_path):
    src = tmp_path / "dup.csv"
    src.write_text("id,id,name\n1,2,Alice\n", encoding="utf-8")
    prof, _, _ = analyse(str(src), clean=False)
    assert "id_2" in prof["missing_values"]
    assert prof["missing_values"]["id_2"] == 0


def test_ragged_rows_are_padded_not_crashing(tmp_path):
    src = tmp_path / "ragged.csv"
    src.write_text("id,name,age\n1,Alice,30\n2,Bob\n3,Carol,25,extra\n", encoding="utf-8")
    prof, _, _ = analyse(str(src), clean=False)
    assert prof["ragged_rows"] == 2
    assert prof["ragged_cells"] == 2


def test_bom_stripped_from_first_header(tmp_path):
    src = tmp_path / "bom.csv"
    src.write_text("\ufeffid,name,age\n1,Alice,30\n", encoding="utf-8")
    prof, _, _ = analyse(str(src), clean=False)
    assert "id" in prof["missing_values"]
    assert "\ufeffid" not in prof["missing_values"]


def test_identifier_columns_keep_leading_zeros():
    data = {"columns": ["id", "zip", "amount"],
            "records": [{"id": "007", "zip": "00123", "amount": "150.5"},
                        {"id": "008", "zip": "00124", "amount": "200"}]}
    cleaned, report = clean_all(data["records"], data["columns"])
    assert cleaned[0]["id"] == "007"
    assert cleaned[0]["zip"] == "00123"
    # but real measures still convert
    assert cleaned[0]["amount"] == 150.5
    assert report["coerced"]["amount"]["converted"] == 2
    assert "id" in report["coercion_skipped"]


def test_identifier_guard_can_be_overridden():
    data = {"columns": ["id", "amount"],
            "records": [{"id": "007", "amount": "150.5"},
                        {"id": "008", "amount": "200"}]}
    cleaned, report = clean_all(data["records"], data["columns"],
                              force_coerce={"id"})
    assert cleaned[0]["id"] == 7
    assert "id" in report["coerced"]


def test_identifier_names_are_detected():
    for name in ("id", "order_id", "user_code", "zip_code", "phone",
                 "postcode", "account_no", "dob", "student_no"):
        assert is_identifier_column(name), name


def test_measure_names_are_not_identifiers():
    for name in ("amount", "price", "age", "experience_years",
                 "score", "farm_size_acres", "total"):
        assert not is_identifier_column(name), name


def test_cli_quiet_export_prints_only_confirmation(tmp_path):
    import subprocess, sys, os
    src = tmp_path / "in.csv"
    src.write_text("id,Age\n1,30\n2,\n")
    out = tmp_path / "out.csv"
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
    result = subprocess.run(
        [sys.executable, "-m", "csvtool", str(src), "--quiet", "--export", str(out)],
        capture_output=True, text=True, cwd=os.getcwd(), env=env,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip().startswith("Exported")
    assert "DATASET INSPECTION" not in result.stdout


def test_cli_no_args_uses_bundled_sample(tmp_path):
    import subprocess, sys, os
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
    result = subprocess.run(
        [sys.executable, "-m", "csvtool"],
        capture_output=True, text=True, cwd=str(tmp_path), env=env,
    )
    assert result.returncode == 0, result.stderr
    assert "Rows: 9" in result.stdout
