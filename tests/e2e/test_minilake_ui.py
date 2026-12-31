"""Playwright E2E tests for the live MiniLake SQL Workspace & Unity Catalog API."""

import os

import pytest
from playwright.sync_api import APIRequestContext, Page, expect

MINILAKE_URL = os.getenv("MINILAKE_URL", "http://localhost:18000").rstrip("/")

EXPECTED_TABLES = [
    "sales_raw",
    "sales_clean",
    "sales_quarantine",
    "dq_report",
    "daily_sales",
    "drug_performance",
    "rep_performance",
]


@pytest.mark.e2e
def test_minilake_api_health_and_catalog(playwright) -> None:
    """TC-08: Verify MiniLake health, pharmacy catalog, and SQL warehouse endpoints."""
    api: APIRequestContext = playwright.request.new_context(base_url=MINILAKE_URL)
    try:
        health = api.get("/_minilake/health")
        assert health.ok, f"Health check failed: {health.status}"

        catalogs_resp = api.get("/api/2.1/unity-catalog/catalogs")
        assert catalogs_resp.ok
        catalog_names = [c["name"] for c in catalogs_resp.json().get("catalogs", [])]
        assert "pharmacy" in catalog_names, f"Missing 'pharmacy' catalog: {catalog_names}"

        warehouses_resp = api.get("/api/2.0/sql/warehouses")
        assert warehouses_resp.ok
        wh_names = [w["name"] for w in warehouses_resp.json().get("warehouses", [])]
        assert "local-duckdb-warehouse" in wh_names, f"Missing warehouse: {wh_names}"
    finally:
        api.dispose()


@pytest.mark.e2e
def test_minilake_catalog_ui_shows_medallion_tables(page: Page) -> None:
    """TC-06 & TC-07: Confirm Catalog Explorer renders pharmacy schemas and all 7 tables."""
    page_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))

    response = page.goto(f"{MINILAKE_URL}/ui/catalog/", wait_until="networkidle")
    assert response is not None and response.ok

    # Expand the 'pharmacy' catalog tree node
    pharmacy_btn = page.get_by_role("button", name="pharmacy", exact=True)
    expect(pharmacy_btn).to_be_visible()
    pharmacy_btn.click()

    # Expand each Medallion schema node
    for schema in ("bronze", "silver", "gold"):
        schema_btn = page.get_by_role("button", name=schema, exact=True)
        expect(schema_btn).to_be_visible()
        schema_btn.click()

    body = page.locator("body")
    for table in EXPECTED_TABLES:
        expect(body).to_contain_text(table)

    assert not page_errors, f"Unexpected JS errors in MiniLake UI: {page_errors}"
