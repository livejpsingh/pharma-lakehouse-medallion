"""
Shared MiniLake / Databricks SQL Execution Utilities.
Provides warehouse lookup/creation and reliable SQL statement execution
with bounded polling and accurate error reporting.
"""

import logging
import time
from typing import Any

from config import DEFAULT_WAREHOUSE_NAME
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import StatementState

logger = logging.getLogger(__name__)


def get_or_create_sql_warehouse(w: WorkspaceClient, name: str = DEFAULT_WAREHOUSE_NAME) -> str:
    """Ensure a SQL warehouse exists on MiniLake and return its ID."""
    warehouses = list(w.warehouses.list())
    for wh in warehouses:
        if wh.name == name:
            logger.info("Found existing warehouse '%s' (ID: %s)", wh.name, wh.id)
            return wh.id

    logger.info("Creating warehouse '%s' on MiniLake...", name)
    created = w.warehouses.create(
        name=name,
        cluster_size="2X-Small",
        min_num_clusters=1,
        max_num_clusters=1,
        auto_stop_mins=0,
    )
    warehouse_id = created.id if hasattr(created, "id") and created.id else created.result().id
    logger.info("Created warehouse ID: %s", warehouse_id)
    return warehouse_id


def execute_sql(
    w: WorkspaceClient,
    warehouse_id: str,
    query: str,
    description: str = "",
    timeout_seconds: int = 120,
    poll_interval: float = 1.0,
    return_rows: bool = False,
) -> list[list[Any]]:
    """
    Execute a DuckDB-compatible SQL statement via Databricks Statement Execution API.

    Polls until completion or timeout, reads error details from the latest polled
    response (not only the initial response), and optionally returns result rows.
    """
    label = description or query.strip()[:80] + "..."
    logger.info("Executing SQL: %s", label)

    current = w.statement_execution.execute_statement(
        warehouse_id=warehouse_id,
        statement=query,
        wait_timeout="50s",
    )

    statement_id = current.statement_id
    status = current.status.state
    deadline = time.monotonic() + timeout_seconds

    while status in (StatementState.PENDING, StatementState.RUNNING):
        if time.monotonic() >= deadline:
            raise TimeoutError(
                f"Statement '{statement_id}' ({label}) timed out after {timeout_seconds}s in state {status}"
            )
        time.sleep(poll_interval)
        current = w.statement_execution.get_statement(statement_id=statement_id)
        status = current.status.state

    if status != StatementState.SUCCEEDED:
        error_msg = (
            current.status.error.message if current.status and current.status.error else "Unknown execution error"
        )
        raise RuntimeError(f"Statement '{label}' failed with state {status}: {error_msg}")

    logger.info("Query finished successfully: %s", label)
    if return_rows and current.result and current.result.data_array:
        return current.result.data_array
    return []
