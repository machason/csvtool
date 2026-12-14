import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from analyzer import analyse, render  # noqa: E402
from cleaner import clean_records  # noqa: E402
from inspector import inspect_dataset  # noqa: E402
from loader import load_csv, write_csv  # noqa: E402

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