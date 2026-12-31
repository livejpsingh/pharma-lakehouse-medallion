"""Test raw data contracts and data quality validation logic."""

import csv
import datetime
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import config


def _is_valid_row(row: dict[str, str]) -> bool:
    """Mirror the Silver TRY_CAST validation rules in scripts/03_silver_transform.py."""
    drug_name = (row.get("drug_name") or "").strip()
    if not drug_name:
        return False

    try:
        units = int((row.get("units_sold") or "").strip())
        revenue = float((row.get("revenue") or "").strip())
        datetime.date.fromisoformat((row.get("sale_date") or "").strip())
    except ValueError:
        return False

    return units > 0 and revenue > 0.0


def test_raw_csv_schema_and_integrity():
    """Ensure raw CSV has the expected headers and non-zero record count."""
    expected_headers = [
        "drug_name",
        "manufacturer",
        "dosage_form",
        "strength",
        "package_size",
        "units_sold",
        "revenue",
        "sale_date",
        "region",
        "sales_representative",
        "customer_type",
    ]

    with open(config.RAW_DATA_PATH, mode="r", encoding="utf-8") as f:
        reader = csv.reader(f)
        headers = next(reader)
        rows = list(reader)

    assert headers == expected_headers, f"Header mismatch: expected {expected_headers}, got {headers}"
    assert len(rows) == 20, f"Expected 20 raw rows, found {len(rows)}"


def test_quarantined_record_filtering():
    """Verify cleansing rules isolate invalid records and meet the DQ SLA."""
    with open(config.RAW_DATA_PATH, mode="r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    valid_count = sum(1 for row in rows if _is_valid_row(row))
    dropped_count = len(rows) - valid_count

    assert valid_count == 18, f"Expected 18 valid rows, got {valid_count}"
    assert dropped_count == 2, f"Expected 2 dropped rows, got {dropped_count}"
    pass_pct = round((valid_count * 100.0) / len(rows), 2)
    assert pass_pct == 90.0, f"Expected 90.0% pass rate, got {pass_pct}"
    assert pass_pct >= config.MIN_DQ_PASS_PERCENTAGE


def test_invalid_date_and_malformed_numbers_rejected():
    """Ensure TRY_CAST-style checks reject malformed dates, blanks, and non-numeric strings."""
    base = {
        "drug_name": "Lipitor",
        "units_sold": "10",
        "revenue": "100.00",
        "sale_date": "2024-01-15",
    }
    assert _is_valid_row(base) is True
    assert _is_valid_row({**base, "drug_name": "   "}) is False
    assert _is_valid_row({**base, "sale_date": "not-a-date"}) is False
    assert _is_valid_row({**base, "units_sold": "abc"}) is False
    assert _is_valid_row({**base, "revenue": ""}) is False
    assert _is_valid_row({**base, "units_sold": "-5"}) is False
    assert _is_valid_row({**base, "revenue": "0.00"}) is False
