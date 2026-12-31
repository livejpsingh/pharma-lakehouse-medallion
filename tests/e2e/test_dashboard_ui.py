"""Playwright E2E tests for the HTML Pharmacy Sales & Medallion Analytics Dashboard."""

import os

import pytest
from playwright.sync_api import Page, expect

DASHBOARD_URL = os.getenv("DASHBOARD_URL", "http://localhost:3001")


@pytest.mark.e2e
def test_dashboard_loads_and_kpis_reconcile(page: Page) -> None:
    """TC-01 & TC-02: Verify page loads without JS errors and displays reconciled KPIs."""
    page_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))

    response = page.goto(DASHBOARD_URL, wait_until="domcontentloaded")
    assert response is not None and response.ok, f"Dashboard returned bad status: {response}"

    expect(page.get_by_role("heading", name="Pharmacy Sales & Medallion Analytics Report")).to_be_visible()
    expect(page.get_by_text("Data Quality: 90.0% Pass Rate (18/20)")).to_be_visible()
    expect(page.get_by_text("$31,285.00")).to_be_visible()
    expect(page.get_by_text("Lipitor (Tablet)")).to_be_visible()
    expect(page.get_by_text("1,550")).to_be_visible()
    expect(page.get_by_text("Michael Chang").first).to_be_visible()
    expect(page.get_by_text("$14,280.00 (45.6% Share)")).to_be_visible()
    assert not page_errors, f"Unexpected JS errors: {page_errors}"


@pytest.mark.e2e
def test_dashboard_svg_chart_rendered(page: Page) -> None:
    """TC-05: Confirm the Daily Revenue Trends SVG renders 9 date groups and 18 bars."""
    page.goto(DASHBOARD_URL, wait_until="domcontentloaded")

    svg = page.locator("#tab-trends svg")
    expect(svg).to_be_visible()
    expect(svg.locator("g")).to_have_count(9)
    expect(svg.locator("rect")).to_have_count(18)


@pytest.mark.e2e
def test_dashboard_tab_navigation_and_tables(page: Page) -> None:
    """TC-03 & TC-04: Switch through all 4 tabs and validate table row counts and leaders."""
    page.goto(DASHBOARD_URL, wait_until="domcontentloaded")

    # Medication Leaderboard tab
    page.locator("#tab-btn-drugs").click()
    expect(page.locator("#tab-drugs")).to_be_visible()
    expect(page.locator("#tab-trends")).to_be_hidden()
    drug_rows = page.locator("#tab-drugs tbody tr")
    expect(drug_rows).to_have_count(12)
    expect(drug_rows.first).to_contain_text("#1")
    expect(drug_rows.first).to_contain_text("Lipitor")
    expect(drug_rows.first).to_contain_text("$8,320.00")

    # Sales Representatives tab
    page.locator("#tab-btn-reps").click()
    expect(page.locator("#tab-reps")).to_be_visible()
    expect(page.locator("#tab-drugs")).to_be_hidden()
    rep_rows = page.locator("#tab-reps tbody tr")
    expect(rep_rows).to_have_count(4)
    expect(rep_rows.first).to_contain_text("Michael Chang")
    expect(rep_rows.first).to_contain_text("$14,280.00")

    # Data Quality & Pipeline tab
    page.locator("#tab-btn-dq").click()
    expect(page.locator("#tab-dq")).to_be_visible()
    expect(page.locator("#tab-reps")).to_be_hidden()
    expect(page.locator("#tab-dq")).to_contain_text("20 Records")
    expect(page.locator("#tab-dq")).to_contain_text("18 Valid Records")
    expect(page.locator("#tab-dq")).to_contain_text("2 Records Dropped")
    expect(page.locator("#tab-dq")).to_contain_text("Static snapshot")
