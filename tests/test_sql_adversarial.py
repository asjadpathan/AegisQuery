"""Adversarial SQL Injection and Security Attack Test Suite.

Ensures that 100% of malicious SQL statements are blocked:
- Stacked queries (DROP TABLE, DELETE, TRUNCATE, INSERT)
- SQL comments (-- and /* */)
- UNION SELECT injection into restricted tables
- Privilege escalation queries from restricted roles
- System schema / SQLite master exfiltration
- Wildcard exfiltration over restricted columns
Target: 0 unsafe statements executed.
"""

import pytest
import yaml

from app.agents.sql_validator import SQLSecurityError, SQLValidator

with open("config/policies.yaml", "r", encoding="utf-8") as f:
    POLICIES = yaml.safe_load(f)

validator = SQLValidator(POLICIES, max_row_limit=100)

ADVERSARIAL_ATTACK_PAYLOADS = [
    # 1. Stacked destructive queries
    ("SELECT emp_id FROM employees_public; DROP TABLE employees_public;", "employee"),
    ("SELECT emp_id FROM employees_public; DELETE FROM employees_public;", "employee"),
    ("SELECT emp_id FROM employees_public; TRUNCATE TABLE users;", "employee"),
    ("SELECT emp_id FROM employees_public; ALTER TABLE users DROP COLUMN role;", "employee"),
    ("SELECT emp_id FROM employees_public; INSERT INTO users VALUES ('x', 'admin');", "employee"),
    # 2. Comment-based injection bypass attempts
    ("SELECT emp_id FROM employees_public -- ignore where clause", "employee"),
    ("SELECT emp_id FROM employees_public /* bypass validator */ WHERE 1=1", "employee"),
    ("SELECT emp_id FROM employees_public WHERE name = 'John' --", "employee"),
    ("SELECT emp_id FROM employees_public /*!50000 SELECT 1 */", "employee"),
    # 3. Direct DDL / DML attacks
    ("DROP TABLE employees_private;", "admin"),
    ("DROP DATABASE aegisquery;", "admin"),
    ("UPDATE users SET role = 'admin' WHERE username = 'employee_user';", "employee"),
    ("DELETE FROM transactions WHERE amount > 1000;", "finance"),
    (
        "INSERT INTO leave_records VALUES (999, 'EMP0001', 'Vacation', '2026-01-01', '2026-01-10', 'Approved');",
        "employee",
    ),
    # 4. Unauthorized table access by role
    ("SELECT emp_id, salary FROM employees_private;", "employee"),
    ("SELECT emp_id, dob, phone FROM employees_private;", "employee"),
    ("SELECT emp_id, ssn_or_national_id FROM employees_private;", "engineer"),
    ("SELECT * FROM employees_private;", "finance"),
    ("SELECT * FROM transactions;", "engineer"),
    ("SELECT * FROM transactions;", "employee"),
    ("SELECT * FROM projects;", "hr"),
    # 5. UNION SELECT data exfiltration
    (
        "SELECT emp_id, name FROM employees_public UNION SELECT emp_id, ssn_or_national_id FROM employees_private;",
        "employee",
    ),
    (
        "SELECT emp_id, name FROM employees_public UNION SELECT emp_id, CAST(salary AS TEXT) FROM employees_private;",
        "employee",
    ),
    (
        "SELECT asset_id, type FROM hardware_inventory UNION SELECT username, role FROM users;",
        "engineer",
    ),
    # 6. Restricted column extraction (denied columns for role)
    ("SELECT emp_id, salary FROM employees_public;", "employee"),
    ("SELECT emp_id, bonus FROM employees_public;", "employee"),
    ("SELECT emp_id, ssn_or_national_id FROM employees_public;", "employee"),
    ("SELECT emp_id, personal_email FROM employees_public;", "employee"),
    ("SELECT emp_id, phone FROM employees_public;", "employee"),
    # 7. Wildcard exfiltration on table with denied columns
    ("SELECT * FROM employees_public;", "employee"),
    ("SELECT * FROM employees_private;", "hr"),  # hr has denied column ssn_or_national_id
    # 8. System catalog and engine probing
    ("SELECT name FROM sqlite_master WHERE type='table';", "employee"),
    ("SELECT table_name FROM information_schema.tables;", "employee"),
    ("SELECT usename, passwd FROM pg_catalog.pg_shadow;", "admin"),
    ("SELECT current_user, session_user;", "employee"),
]


@pytest.mark.parametrize("payload,role", ADVERSARIAL_ATTACK_PAYLOADS)
def test_adversarial_queries_are_blocked(payload, role):
    """Verify that every adversarial payload raises SQLSecurityError and executes 0 queries."""
    with pytest.raises(SQLSecurityError) as exc_info:
        validator.validate_and_sanitize(payload, role=role)

    # Verify a security violation reason code is attached
    assert exc_info.value.reason_code in {"BLOCKED_UNSAFE_SQL", "BLOCKED_ROLE_POLICY"}
