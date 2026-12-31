# Business Intelligence & Reporting Guide

This guide outlines how to consume, visualize, and analyze the outputs of the **Pharma Lakehouse Medallion Pipeline** across three reporting interfaces:
1. **Interactive HTML Web Dashboard** (`dashboard/index.html`)
2. **Microsoft Power BI Desktop**
3. **MiniLake Unified Web UI** (`http://localhost:8000`)

---

## 1. Analytical Gold Datasets

The pipeline exports three pre-aggregated, business-ready CSV files to `exports/` (mapped from `/data/exports/` inside the MiniLake container):

| Dataset | Granularity | Columns |
|---|---|---|
| **`daily_sales.csv`** | Date &times; Region | `sale_date`, `region`, `total_revenue`, `total_units`, `transaction_count` |
| **`drug_performance.csv`** | Drug Name &times; Dosage Form | `drug_name`, `dosage_form`, `total_revenue`, `total_units`, `revenue_rank` |
| **`rep_performance.csv`** | Sales Representative | `sales_representative`, `order_count`, `total_revenue`, `avg_order_value`, `total_units` |

---

## 2. Interactive Web Dashboard (`dashboard/index.html`)

For immediate local reporting without external BI licenses:

```bash
python -m http.server 3000 --directory dashboard
```

Then navigate to `http://localhost:3000`.

### Key Metrics (Sample Dataset, 18 Validated Orders)
- **Total Net Revenue**: `$31,285.00`
- **Total Units Dispensed**: `1,550`
- **Top Drug (Rank #1)**: `Lipitor (Tablet)` &mdash; `$8,320.00` (`260` units)
- **Top Sales Representative**: `Michael Chang` &mdash; `$14,280.00` (`45.6%` share)
- **Data Quality Pass Rate**: `90.0%` (`18/20` records)

> **Note:** `dashboard/index.html` is a static snapshot generated from `exports/*.csv`. Update it after changing source data.

---

## 3. Microsoft Power BI Desktop Walkthrough

### Step 1: Connecting to Data
1. Launch Power BI Desktop.
2. Select **Get Data** &rarr; **Text/CSV**.
3. Load the three exported files from `exports/`:
   - `exports/daily_sales.csv`
   - `exports/drug_performance.csv`
   - `exports/rep_performance.csv`
4. Verify column types in Power Query:
   - `sale_date` as **Date**.
   - `total_revenue`, `avg_order_value` as **Decimal Number**.
   - `total_units`, `transaction_count`, `order_count`, `revenue_rank` as **Whole Number**.
5. Click **Close & Apply**.

### Step 2: Recommended DAX Measures

```dax
// Total Pipeline Revenue
Total Revenue = SUM(daily_sales[total_revenue])

// Total Volume of Units Sold
Total Units = SUM(daily_sales[total_units])

// Average Order Value
Overall AOV = DIVIDE([Total Revenue], SUM(daily_sales[transaction_count]), 0)
```

### Step 3: Recommended Visual Layout
- **Card Visual 1**: Total Revenue (`$31,285.00`)
- **Card Visual 2**: Total Units Sold (`1,550`)
- **Card Visual 3**: Top Drug by Revenue (`drug_performance` filtered by `revenue_rank = 1`)
- **Line/Bar Chart**: `sale_date` (X-axis) vs `total_revenue` (Y-axis), legend `region`
- **Table Visual**: `sales_representative`, `order_count`, `total_revenue`, `avg_order_value`, `total_units`

---

## 4. MiniLake Unified Web UI

Open `http://localhost:8000` in your browser to inspect:
1. **Catalog Explorer**: `pharmacy` &rarr; `bronze` / `silver` / `gold`.
2. **Interactive SQL Editor**:
   ```sql
   -- Top 5 revenue-generating drugs
   SELECT drug_name, dosage_form, total_revenue, revenue_rank
   FROM pharmacy.gold.drug_performance
   ORDER BY revenue_rank ASC
   LIMIT 5;

   -- Data Quality audit & quarantined rows
   SELECT * FROM pharmacy.silver.dq_report;
   SELECT drug_name, units_sold, revenue, rejection_reason
   FROM pharmacy.silver.sales_quarantine;
   ```
