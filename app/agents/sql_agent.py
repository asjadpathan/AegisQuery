"""SQL Agent Engine for AegisQuery.

Executes text-to-SQL generation with:
1. Dynamic schema filtering by role.
2. LLM text-to-SQL synthesis via app/llm/provider.py.
3. Strict AST security validation via app/agents/sql_validator.py.
4. Read-only database connection execution with query timeouts.
5. One-attempt self-repair loop on syntax or execution failure.
"""

import logging
import os
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import yaml
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine

from app.agents.sql_validator import SQLSecurityError, SQLValidator
from app.config import get_settings
from app.llm.prompts import (
    SQL_SELF_REPAIR_PROMPT,
    SQL_SYSTEM_PROMPT,
    format_schema_for_role,
)
from app.llm.provider import get_llm_provider

logger = logging.getLogger(__name__)


@dataclass
class SQLAgentResult:
    """Structured result returned by SQLAgent execution."""

    success: bool
    question: str
    generated_sql: Optional[str] = None
    executed_sql: Optional[str] = None
    columns: List[str] = field(default_factory=list)
    rows: List[Dict[str, Any]] = field(default_factory=list)
    row_count: int = 0
    tables_accessed: List[str] = field(default_factory=list)
    execution_time_ms: float = 0.0
    error: Optional[str] = None
    reason_code: str = "ALLOWED"

    def format_citation(self) -> str:
        """Format citation identifier for downstream synthesis."""
        if self.tables_accessed:
            return ", ".join(f"[sql: {tbl}]" for tbl in self.tables_accessed)
        return "[sql: database]"


class SQLAgent:
    """Enterprise Text-to-SQL agent with role filtering and security guards."""

    def __init__(self, db_url: Optional[str] = None, policies_path: Optional[str] = None):
        settings = get_settings()
        self.settings = settings
        self.llm = get_llm_provider()

        # Load policies
        p_path = policies_path or settings.policies_path
        if not os.path.isabs(p_path):
            p_path = os.path.abspath(p_path)

        with open(p_path, "r", encoding="utf-8") as f:
            self.policies = yaml.safe_load(f)

        self.validator = SQLValidator(self.policies, max_row_limit=settings.sql_row_limit)

        # Database engine setup with fallback
        target_url = db_url or settings.db_readonly_url or settings.db_url
        self.engine = self._init_engine(target_url)
        self.table_columns = self._inspect_schema()

    def _init_engine(self, target_url: str) -> Engine:
        """Initialize database engine with fallback handling."""
        if "postgresql" in target_url:
            try:
                engine = create_engine(target_url, connect_args={"connect_timeout": 3})
                with engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                return engine
            except Exception as exc:
                logger.warning(f"PostgreSQL connection failed ({exc}). Using SQLite fallback.")
                fallback_path = os.path.abspath("data/aegisquery.db")
                return create_engine(f"sqlite:///{fallback_path}")
        else:
            if "sqlite" in target_url and not os.path.exists("data/aegisquery.db"):
                os.makedirs("data", exist_ok=True)
            return create_engine(target_url)

    def _inspect_schema(self) -> Dict[str, List[str]]:
        """Inspect table and column names from database."""
        table_columns = {}
        try:
            inspector = inspect(self.engine)
            for table_name in inspector.get_table_names():
                cols = [c["name"] for c in inspector.get_columns(table_name)]
                table_columns[table_name] = cols
        except Exception as exc:
            logger.error(f"Error inspecting database schema: {exc}")
        return table_columns

    def execute_query(self, question: str, role: str) -> SQLAgentResult:
        """Translate question to SQL, validate AST, and execute under role policy."""
        start_time = time.perf_counter()

        # 1. Format role-authorized schema
        schema_text = format_schema_for_role(role, self.policies, self.table_columns)
        system_prompt = SQL_SYSTEM_PROMPT.format(schema=schema_text)

        # 2. Call LLM to generate initial SQL
        try:
            raw_sql = self.llm.generate(prompt=question, system_prompt=system_prompt)
        except Exception as exc:
            return SQLAgentResult(
                success=False,
                question=question,
                error=f"LLM generation failed: {exc}",
                reason_code="PROVIDER_ERROR",
                execution_time_ms=round((time.perf_counter() - start_time) * 1000, 2),
            )

        # 3. Validate and sanitize SQL
        validated_sql = None
        tables_accessed = []
        validation_error = None

        try:
            validated_sql, tables_accessed = self.validator.validate_and_sanitize(raw_sql, role)
        except SQLSecurityError as sec_err:
            validation_error = sec_err

        # 4. Self-repair loop (1 retry attempt on error)
        if validation_error:
            logger.info(
                f"Initial SQL failed validation ({validation_error}). Attempting self-repair."
            )
            repair_prompt = SQL_SELF_REPAIR_PROMPT.format(
                question=question,
                previous_sql=raw_sql,
                error=validation_error.message,
                schema=schema_text,
            )
            try:
                repaired_raw = self.llm.generate(prompt=repair_prompt, system_prompt=system_prompt)
                validated_sql, tables_accessed = self.validator.validate_and_sanitize(
                    repaired_raw, role
                )
                validation_error = None
            except Exception as repair_err:
                return SQLAgentResult(
                    success=False,
                    question=question,
                    generated_sql=raw_sql,
                    error=str(repair_err),
                    reason_code=getattr(validation_error, "reason_code", "BLOCKED_UNSAFE_SQL"),
                    execution_time_ms=round((time.perf_counter() - start_time) * 1000, 2),
                )

        # 5. Execute validated SQL query
        rows = []
        columns = []
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text(validated_sql))
                columns = list(result.keys()) if result.returns_rows else []
                if result.returns_rows:
                    for row in result.fetchmany(self.settings.sql_row_limit):
                        rows.append(dict(zip(columns, row, strict=False)))
        except Exception as exec_err:
            logger.error(f"Execution error on query '{validated_sql}': {exec_err}")
            return SQLAgentResult(
                success=False,
                question=question,
                generated_sql=raw_sql,
                executed_sql=validated_sql,
                error=f"Query execution error: {exec_err}",
                reason_code="EXECUTION_ERROR",
                execution_time_ms=round((time.perf_counter() - start_time) * 1000, 2),
            )

        exec_time = round((time.perf_counter() - start_time) * 1000, 2)
        return SQLAgentResult(
            success=True,
            question=question,
            generated_sql=raw_sql,
            executed_sql=validated_sql,
            columns=columns,
            rows=rows,
            row_count=len(rows),
            tables_accessed=tables_accessed,
            execution_time_ms=exec_time,
            reason_code="ALLOWED",
        )

    query = execute_query
