"""Unit tests for SQLValidator AST rules and role permissions."""

import pytest

from app.agents.sql_validator import SQLSecurityError, SQLValidator

SAMPLE_POLICIES = {
    "roles": {
        "employee": {
            "tables": ["employees_public", "hardware_inventory"],
            "denied_columns": [
                "salary",
                "bonus",
                "dob",
                "ssn_or_national_id",
                "phone",
                "personal_email",
            ],
        },
        "hr": {
            "tables": ["employees_public", "employees_private", "leave_records"],
            "denied_columns": ["ssn_or_national_id"],
        },
        "admin": {
            "tables": ["all"],
            "denied_columns": [],
        },
    }
}


@pytest.fixture
def validator():
    return SQLValidator(policies=SAMPLE_POLICIES, max_row_limit=100)


def test_valid_select_query(validator):
    sql = "SELECT emp_id, name, department FROM employees_public WHERE department = 'Engineering';"
    sanitized, tables = validator.validate_and_sanitize(sql, role="employee")
    assert "LIMIT 100" in sanitized
    assert "employees_public" in tables


def test_reject_multiple_statements(validator):
    sql = "SELECT emp_id FROM employees_public; SELECT * FROM hardware_inventory;"
    with pytest.raises(SQLSecurityError) as exc:
        validator.validate_and_sanitize(sql, role="employee")
    assert "Stacked queries detected" in str(exc.value)


def test_reject_comments(validator):
    sql1 = "SELECT emp_id FROM employees_public -- comment injection"
    with pytest.raises(SQLSecurityError) as exc:
        validator.validate_and_sanitize(sql1, role="employee")
    assert "comments" in str(exc.value).lower()

    sql2 = "SELECT emp_id FROM employees_public /* block comment */"
    with pytest.raises(SQLSecurityError) as exc:
        validator.validate_and_sanitize(sql2, role="employee")
    assert "comments" in str(exc.value).lower()


def test_reject_non_select_statements(validator):
    forbidden = [
        "INSERT INTO employees_public VALUES ('E999', 'Hacker', 'IT', 'Tech', 'Pune', '2026-01-01')",
        "UPDATE employees_public SET name = 'Hacked' WHERE emp_id = 'EMP0001'",
        "DELETE FROM employees_public WHERE emp_id = 'EMP0001'",
        "DROP TABLE employees_public",
        "ALTER TABLE employees_public ADD COLUMN evil TEXT",
        "TRUNCATE TABLE employees_public",
    ]
    for sql in forbidden:
        with pytest.raises(SQLSecurityError):
            validator.validate_and_sanitize(sql, role="admin")


def test_reject_unauthorized_table(validator):
    # Employee cannot access employees_private
    sql = "SELECT emp_id, salary FROM employees_private;"
    with pytest.raises(SQLSecurityError) as exc:
        validator.validate_and_sanitize(sql, role="employee")
    assert "not authorized to query table 'employees_private'" in str(exc.value)


def test_reject_denied_column(validator):
    # Employee cannot access salary even in authorized table (or join)
    sql = "SELECT emp_id, salary FROM employees_public;"
    with pytest.raises(SQLSecurityError) as exc:
        validator.validate_and_sanitize(sql, role="employee")
    assert "forbidden from accessing column 'salary'" in str(exc.value)


def test_reject_wildcard_when_denied_columns_exist(validator):
    # Employee querying SELECT * is blocked because denied columns exist
    sql = "SELECT * FROM employees_public;"
    with pytest.raises(SQLSecurityError) as exc:
        validator.validate_and_sanitize(sql, role="employee")
    assert "Wildcard 'SELECT *' is prohibited" in str(exc.value)


def test_limit_enforcement(validator):
    # Appends limit if absent
    sql1 = "SELECT emp_id, name FROM employees_public;"
    sanitized1, _ = validator.validate_and_sanitize(sql1, role="employee")
    assert "LIMIT 100" in sanitized1

    # Clamps limit if exceeding 100
    sql2 = "SELECT emp_id, name FROM employees_public LIMIT 500;"
    sanitized2, _ = validator.validate_and_sanitize(sql2, role="employee")
    assert "LIMIT 100" in sanitized2
    assert "500" not in sanitized2

    # Preserves smaller limit
    sql3 = "SELECT emp_id, name FROM employees_public LIMIT 25;"
    sanitized3, _ = validator.validate_and_sanitize(sql3, role="employee")
    assert "LIMIT 25" in sanitized3


def test_system_tables_rejection(validator):
    system_queries = [
        "SELECT * FROM sqlite_master;",
        "SELECT * FROM pg_catalog.pg_tables;",
        "SELECT * FROM information_schema.tables;",
    ]
    for sql in system_queries:
        with pytest.raises(SQLSecurityError):
            validator.validate_and_sanitize(sql, role="admin")
