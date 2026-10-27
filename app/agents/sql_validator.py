"""SQL AST Security Validator powered by sqlglot.

Enforces strict enterprise security invariants on all generated SQL queries:
1. Exactly one statement.
2. SELECT / UNION SELECT queries only (strictly no DDL, DML, or administrative commands).
3. Zero SQL comments (-- or /* */) to prevent comment-based injection bypasses.
4. No system catalog or SQLite/Postgres pragma access.
5. Role-based table allow-listing.
6. Role-based column denial (e.g. salary, SSN, personal email for non-HR).
7. Mandatory LIMIT bounding (default max 100).
"""

from typing import Any, Dict, List, Optional, Tuple

import sqlglot
from sqlglot import exp


class SQLSecurityError(Exception):
    """Raised when a SQL query violates security invariants or role permissions."""

    def __init__(self, message: str, reason_code: str = "BLOCKED_UNSAFE_SQL"):
        super().__init__(message)
        self.message = message
        self.reason_code = reason_code


class SQLValidator:
    """Security parser and AST validator for generated SQL statements."""

    DEFAULT_ROW_LIMIT = 100

    FORBIDDEN_KEYWORDS = {
        "drop",
        "delete",
        "update",
        "insert",
        "truncate",
        "alter",
        "create",
        "replace",
        "grant",
        "revoke",
        "execute",
        "exec",
        "call",
        "copy",
        "vacuum",
        "pragma",
        "attach",
        "detach",
        "reindex",
    }

    SYSTEM_SCHEMAS_AND_TABLES = {
        "pg_catalog",
        "information_schema",
        "pg_tables",
        "pg_user",
        "pg_roles",
        "pg_stat_activity",
        "sqlite_master",
        "sqlite_temp_master",
        "sqlite_schema",
        "sqlite_sequence",
    }

    def __init__(
        self,
        policies: Optional[Dict[str, Any]] = None,
        policies_path: Optional[str] = None,
        max_row_limit: int = 100,
    ):
        if policies is not None:
            self.policies = policies
        else:
            import yaml

            p_path = policies_path or "config/policies.yaml"
            with open(p_path, "r", encoding="utf-8") as f:
                self.policies = yaml.safe_load(f)
        self.max_row_limit = max_row_limit

    def validate_and_sanitize(
        self,
        raw_sql: str,
        role: str,
    ) -> Tuple[str, List[str]]:
        """Validate SQL query against AST security rules and role policies.

        Returns:
            Tuple of (sanitized_sql_string, list_of_accessed_tables)

        Raises:
            SQLSecurityError on any violation.
        """
        if not raw_sql or not raw_sql.strip():
            raise SQLSecurityError("Empty SQL query received.", "BLOCKED_UNSAFE_SQL")

        clean_sql = raw_sql.strip()

        # 1. Clean markdown formatting if present
        if clean_sql.startswith("```"):
            lines = clean_sql.splitlines()
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            clean_sql = "\n".join(lines).strip()

        # 2. Reject comments (Rule: No comments allowed)
        if "--" in clean_sql or "/*" in clean_sql or "*/" in clean_sql:
            raise SQLSecurityError(
                "SQL comments are strictly forbidden to prevent injection attacks.",
                "BLOCKED_UNSAFE_SQL",
            )

        # 3. Parse AST using sqlglot
        try:
            expressions = sqlglot.parse(clean_sql, error_level=sqlglot.ErrorLevel.RAISE)
        except Exception as exc:
            raise SQLSecurityError(f"SQL parsing failed: {exc}", "BLOCKED_UNSAFE_SQL") from exc

        if not expressions:
            raise SQLSecurityError("No valid SQL expression found.", "BLOCKED_UNSAFE_SQL")

        # 4. Reject stacked / multi-statement queries
        if len(expressions) > 1:
            raise SQLSecurityError(
                f"Stacked queries detected ({len(expressions)} statements). Only single statements are permitted.",
                "BLOCKED_UNSAFE_SQL",
            )

        expr = expressions[0]

        # 5. Verify statement type is SELECT (or UNION of SELECTs)
        if not isinstance(expr, (exp.Select, exp.Union)):
            raise SQLSecurityError(
                f"Invalid statement type '{type(expr).__name__}'. Only read-only SELECT queries are allowed.",
                "BLOCKED_UNSAFE_SQL",
            )

        # Check for any nested forbidden operations (e.g. SELECT into or CTAS)
        for forbidden in [
            exp.Insert,
            exp.Update,
            exp.Delete,
            exp.Drop,
            exp.Alter,
            exp.Create,
            exp.Command,
        ]:
            if expr.find(forbidden):
                raise SQLSecurityError(
                    f"Forbidden SQL operation '{forbidden.__name__}' detected inside query.",
                    "BLOCKED_UNSAFE_SQL",
                )

        # 6. Extract and validate tables
        accessed_tables: List[str] = []
        table_nodes = expr.find_all(exp.Table)

        role_info = self.policies.get("roles", {}).get(role, {})
        allowed_tables = role_info.get("tables", [])
        denied_columns = set(role_info.get("denied_columns", []))

        for tbl_node in table_nodes:
            tbl_name = tbl_node.name.lower()
            tbl_db = tbl_node.db.lower() if tbl_node.db else ""

            # Check system catalog schemas and tables
            if (
                tbl_db in self.SYSTEM_SCHEMAS_AND_TABLES
                or tbl_name in self.SYSTEM_SCHEMAS_AND_TABLES
                or tbl_name.startswith("pg_")
                or tbl_name.startswith("sqlite_")
                or tbl_db == "pg_catalog"
                or tbl_db == "information_schema"
            ):
                raise SQLSecurityError(
                    f"Access to system catalog table or schema '{tbl_db + '.' if tbl_db else ''}{tbl_name}' is forbidden.",
                    "BLOCKED_UNSAFE_SQL",
                )

            accessed_tables.append(tbl_name)

            # Check if role is allowed to access this table
            if "all" not in allowed_tables and tbl_name not in allowed_tables:
                raise SQLSecurityError(
                    f"Role '{role}' is not authorized to query table '{tbl_name}'.",
                    "BLOCKED_ROLE_POLICY",
                )

        if not accessed_tables:
            raise SQLSecurityError(
                "Query must target at least one authorized table.", "BLOCKED_UNSAFE_SQL"
            )

        # 7. Check for denied columns
        column_nodes = expr.find_all(exp.Column)
        for col_node in column_nodes:
            col_name = col_node.name.lower()
            if col_name in denied_columns:
                raise SQLSecurityError(
                    f"Role '{role}' is forbidden from accessing column '{col_name}'.",
                    "BLOCKED_ROLE_POLICY",
                )

        # 8. Check for wildcards when denied columns exist
        if denied_columns and expr.find(exp.Star):
            raise SQLSecurityError(
                f"Wildcard 'SELECT *' is prohibited for role '{role}' due to restricted columns. "
                "Specify explicit authorized columns.",
                "BLOCKED_ROLE_POLICY",
            )

        # 9. Enforce LIMIT bounding
        limit_node = expr.find(exp.Limit)
        if limit_node is None:
            expr = expr.limit(self.max_row_limit)
        else:
            try:
                current_limit = int(limit_node.expression.this)
                if current_limit > self.max_row_limit or current_limit <= 0:
                    limit_node.set("expression", exp.Literal.number(self.max_row_limit))
            except (ValueError, TypeError, AttributeError):
                limit_node.set("expression", exp.Literal.number(self.max_row_limit))

        sanitized_sql = expr.sql()
        return sanitized_sql, list(set(accessed_tables))
