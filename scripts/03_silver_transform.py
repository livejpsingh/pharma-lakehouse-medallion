"""
Script 03: Silver Transform & Data Quality Report
Executes DuckDB SQL via Databricks SDK Statement Execution API.
Transforms untyped bronze data into pharmacy.silver.sales_clean using CTAS.
Persists rejected records to pharmacy.silver.sales_quarantine with reasons.
Builds pharmacy.silver.dq_report and enforces the configured DQ SLA threshold.
"""

import logging
import sys

from config import (
    MIN_DQ_PASS_PERCENTAGE,
    MINILAKE_HOST,
    MINILAKE_TOKEN,
    TABLE_BRONZE_RAW,
    TABLE_SILVER_CLEAN,
    TABLE_SILVER_DQ,
    TABLE_SILVER_QUARANTINE,
)
from databricks.sdk import WorkspaceClient
from sql_utils import execute_sql, get_or_create_sql_warehouse

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Shared safe SQL validity predicate using TRY_CAST to avoid crashing on malformed strings
VALID_RECORD_PREDICATE = """
    drug_name IS NOT NULL
    AND TRIM(drug_name) <> ''
    AND TRY_CAST(units_sold AS INTEGER) IS NOT NULL
    AND TRY_CAST(units_sold AS INTEGER) > 0
    AND TRY_CAST(revenue AS DECIMAL(12,2)) IS NOT NULL
    AND TRY_CAST(revenue AS DECIMAL(12,2)) > 0.00
    AND TRY_CAST(sale_date AS DATE) IS NOT NULL
"""


def run_silver_transform() -> None:
    """
    Executes Silver Cleansing, Quarantine capture, and Data Quality SLA check via CTAS.

    MiniLake uses DuckDB as its query execution engine, which favors idempotent
    DROP + CREATE TABLE AS SELECT (CTAS) over in-place UPDATE/DELETE operations.
    """
    w = WorkspaceClient(host=MINILAKE_HOST, token=MINILAKE_TOKEN)
    warehouse_id = get_or_create_sql_warehouse(w)

    # 1. Build Silver clean table
    execute_sql(w, warehouse_id, f"DROP TABLE IF EXISTS {TABLE_SILVER_CLEAN};", "Drop existing Silver clean table")

    clean_sql = f"""
    CREATE TABLE {TABLE_SILVER_CLEAN} AS
    SELECT
        TRIM(drug_name) AS drug_name,
        TRIM(manufacturer) AS manufacturer,
        TRIM(dosage_form) AS dosage_form,
        TRIM(strength) AS strength,
        TRIM(package_size) AS package_size,
        TRY_CAST(units_sold AS INTEGER) AS units_sold,
        TRY_CAST(revenue AS DECIMAL(12,2)) AS revenue,
        TRY_CAST(sale_date AS DATE) AS sale_date,
        TRIM(region) AS region,
        TRIM(sales_representative) AS sales_representative,
        TRIM(customer_type) AS customer_type
    FROM {TABLE_BRONZE_RAW}
    WHERE {VALID_RECORD_PREDICATE};
    """
    execute_sql(w, warehouse_id, clean_sql, "CTAS pharmacy.silver.sales_clean")

    # 2. Persist rejected records to quarantine table with rejection reason
    execute_sql(
        w,
        warehouse_id,
        f"DROP TABLE IF EXISTS {TABLE_SILVER_QUARANTINE};",
        "Drop existing Silver quarantine table",
    )

    quarantine_sql = f"""
    CREATE TABLE {TABLE_SILVER_QUARANTINE} AS
    SELECT
        drug_name,
        manufacturer,
        dosage_form,
        strength,
        package_size,
        units_sold,
        revenue,
        sale_date,
        region,
        sales_representative,
        customer_type,
        CASE
            WHEN drug_name IS NULL OR TRIM(drug_name) = '' THEN 'missing_drug_name'
            WHEN TRY_CAST(sale_date AS DATE) IS NULL THEN 'invalid_or_missing_sale_date'
            WHEN TRY_CAST(units_sold AS INTEGER) IS NULL THEN 'invalid_or_missing_units_sold'
            WHEN TRY_CAST(units_sold AS INTEGER) <= 0 THEN 'non_positive_units_sold'
            WHEN TRY_CAST(revenue AS DECIMAL(12,2)) IS NULL THEN 'invalid_or_missing_revenue'
            WHEN TRY_CAST(revenue AS DECIMAL(12,2)) <= 0.00 THEN 'non_positive_revenue'
            ELSE 'unknown_validation_failure'
        END AS rejection_reason,
        CURRENT_TIMESTAMP AS quarantined_at
    FROM {TABLE_BRONZE_RAW}
    WHERE NOT ({VALID_RECORD_PREDICATE});
    """
    execute_sql(w, warehouse_id, quarantine_sql, "CTAS pharmacy.silver.sales_quarantine")

    # 3. Create Data Quality (DQ) Report Table
    execute_sql(w, warehouse_id, f"DROP TABLE IF EXISTS {TABLE_SILVER_DQ};", "Drop existing Silver DQ report table")

    dq_sql = f"""
    CREATE TABLE {TABLE_SILVER_DQ} AS
    WITH bronze_stat AS (
        SELECT COUNT(*) AS bronze_rows FROM {TABLE_BRONZE_RAW}
    ),
    silver_stat AS (
        SELECT COUNT(*) AS silver_rows FROM {TABLE_SILVER_CLEAN}
    )
    SELECT
        b.bronze_rows,
        s.silver_rows,
        (b.bronze_rows - s.silver_rows) AS dropped_rows,
        ROUND((s.silver_rows * 100.0 / NULLIF(b.bronze_rows, 0)), 2) AS pass_percentage,
        CURRENT_TIMESTAMP AS evaluated_at
    FROM bronze_stat b, silver_stat s;
    """
    execute_sql(w, warehouse_id, dq_sql, "CTAS pharmacy.silver.dq_report")

    # 4. Log DQ summary and enforce SLA threshold
    rows = execute_sql(
        w,
        warehouse_id,
        f"SELECT bronze_rows, silver_rows, dropped_rows, pass_percentage, evaluated_at FROM {TABLE_SILVER_DQ};",
        "Read pharmacy.silver.dq_report",
        return_rows=True,
    )
    if not rows:
        raise RuntimeError(f"DQ report '{TABLE_SILVER_DQ}' returned no rows.")

    logger.info("DQ Report metrics [bronze_rows, silver_rows, dropped_rows, pass_pct, evaluated_at]:")
    for row in rows:
        logger.info("DQ Output: %s", row)

    pass_pct = float(rows[0][3]) if rows[0][3] is not None else 0.0
    if pass_pct < MIN_DQ_PASS_PERCENTAGE:
        raise RuntimeError(
            f"DQ SLA breach: pass_percentage={pass_pct:.2f}% is below threshold {MIN_DQ_PASS_PERCENTAGE:.2f}%."
        )
    logger.info("DQ SLA check passed: %.2f%% >= %.2f%%", pass_pct, MIN_DQ_PASS_PERCENTAGE)


if __name__ == "__main__":
    try:
        run_silver_transform()
        logger.info("Script 03 completed successfully.")
    except Exception as err:
        logger.error("Silver transform failed: %s", err)
        sys.exit(1)
