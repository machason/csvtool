"""csvtool: profile and clean CSV files.

Usage:
    csvtool data.csv
    csvtool data.csv --export cleaned.csv
    csvtool data.csv --json report.json
"""

from .analyzer import analyse, analyse_to_json, export_cleaned, render
from .cleaner import clean_all, is_identifier_column
from .inspector import inspect_dataset
from .loader import load_csv, write_csv

__version__ = "0.1.0"

__all__ = [
    "analyse",
    "analyse_to_json",
    "export_cleaned",
    "render",
    "clean_all",
    "is_identifier_column",
    "inspect_dataset",
    "load_csv",
    "write_csv",
    "__version__",
]
