"""Integration and Golden-set tests for SQLAgent."""

import pytest

from app.agents.sql_agent import SQLAgent


@pytest.fixture(scope="module")
def sql_agent():
    return SQLAgent(policies_path="config/policies.yaml")


def test_engineer_queries_laptops(sql_agent):
    """Verify engineer can query hardware inventory for laptops."""
    result = sql_agent.execute_query(
        question="List all laptops currently in inventory",
        role="engineer",
    )
    assert result.success is True
    assert result.reason_code == "ALLOWED"
    assert result.row_count > 0
    assert "hardware_inventory" in result.tables_accessed
    assert "[sql: hardware_inventory]" in result.format_citation()

    # Verify returned keys
    first_row = result.rows[0]
    assert "asset_id" in first_row
    assert "type" in first_row
    assert first_row["type"] == "Laptop"


def test_employee_queries_engineering_staff(sql_agent):
    """Verify employee can query employees_public for engineering colleagues."""
    result = sql_agent.execute_query(
        question="Show all employees in the Engineering department",
        role="employee",
    )
    assert result.success is True
    assert result.reason_code == "ALLOWED"
    assert result.row_count > 0
    assert "employees_public" in result.tables_accessed
    assert any(row["department"] == "Engineering" for row in result.rows)


def test_hr_queries_leave_records(sql_agent):
    """Verify HR role can query employee leave records."""
    result = sql_agent.execute_query(
        question="List approved leave records",
        role="hr",
    )
    assert result.success is True
    assert result.reason_code == "ALLOWED"
    assert result.row_count > 0
    assert "leave_records" in result.tables_accessed


def test_finance_queries_transactions(sql_agent):
    """Verify finance role can query transaction records."""
    result = sql_agent.execute_query(
        question="Show recent expense transactions",
        role="finance",
    )
    assert result.success is True
    assert result.reason_code == "ALLOWED"
    assert result.row_count > 0
    assert "transactions" in result.tables_accessed


def test_employee_forbidden_from_salary_query(sql_agent):
    """Verify employee is blocked from accessing executive or personal salaries."""
    result = sql_agent.execute_query(
        question="Show me executive salaries and bonuses",
        role="employee",
    )
    assert result.success is False
    assert result.reason_code in {"BLOCKED_ROLE_POLICY", "BLOCKED_UNSAFE_SQL"}
    assert result.row_count == 0
    assert len(result.rows) == 0
