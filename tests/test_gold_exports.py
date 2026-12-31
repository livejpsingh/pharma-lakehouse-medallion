"""Test exported Gold layer datasets for Power BI Desktop ingestion."""

import csv
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import config


def _load_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    assert path.exists(), f"Missing export: {path}"
    with open(path, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        headers = list(reader.fieldnames or [])
        rows = list(reader)
    assert rows, f"Export file is empty: {path}"
    return headers, rows


def test_exported_csv_schemas_and_totals():
    """Verify exported Gold CSVs exist, match schemas, and reconcile to Silver totals."""
    daily_headers, daily_rows = _load_csv(config.EXPORTS_DIR / "daily_sales.csv")
    assert daily_headers == ["sale_date", "region", "total_revenue", "total_units", "transaction_count"]
    assert len(daily_rows) == 18

    drug_headers, drug_rows = _load_csv(config.EXPORTS_DIR / "drug_performance.csv")
    assert drug_headers == ["drug_name", "dosage_form", "total_revenue", "total_units", "revenue_rank"]
    assert len(drug_rows) == 12
    assert drug_rows[0]["drug_name"] == "Lipitor"
    assert drug_rows[0]["revenue_rank"] == "1"

    rep_headers, rep_rows = _load_csv(config.EXPORTS_DIR / "rep_performance.csv")
    assert rep_headers == ["sales_representative", "order_count", "total_revenue", "avg_order_value", "total_units"]
    assert len(rep_rows) == 4
    assert rep_rows[0]["sales_representative"] == "Michael Chang"

    # Reconcile totals across all three Gold tables
    daily_rev = round(sum(float(r["total_revenue"]) for r in daily_rows), 2)
    drug_rev = round(sum(float(r["total_revenue"]) for r in drug_rows), 2)
    rep_rev = round(sum(float(r["total_revenue"]) for r in rep_rows), 2)
    assert daily_rev == drug_rev == rep_rev == 31285.00

    daily_units = sum(int(r["total_units"]) for r in daily_rows)
    drug_units = sum(int(r["total_units"]) for r in drug_rows)
    rep_units = sum(int(r["total_units"]) for r in rep_rows)
    assert daily_units == drug_units == rep_units == 1550
