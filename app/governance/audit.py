"""Immutable Audit Logging Engine for AegisQuery.

Rule 9: Log masked prompts only. Raw PII must never reach logs, the audit table, or error messages.
Writes structured audit records to the relational audit_log table and structured application logs.
"""

import json
import logging
import os
from datetime import datetime
from typing import List, Optional

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from app.config import get_settings
from app.governance.pii import mask_prompt

logger = logging.getLogger("aegisquery.audit")


class AuditLogger:
    """Immutable audit logging service ensuring zero raw PII storage."""

    def __init__(self, db_url: Optional[str] = None):
        settings = get_settings()
        self.settings = settings
        target_url = db_url or settings.db_url
        self.engine = self._init_engine(target_url)

    def _init_engine(self, target_url: str) -> Engine:
        """Initialize database connection with fallback."""
        if "postgresql" in target_url:
            try:
                engine = create_engine(target_url, connect_args={"connect_timeout": 3})
                with engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                return engine
            except Exception:
                fallback_path = os.path.abspath("data/aegisquery.db")
                return create_engine(f"sqlite:///{fallback_path}")
        else:
            return create_engine(target_url)

    def log_request(
        self,
        user_id: str,
        role: str,
        prompt: Optional[str] = None,
        label: str = "safe",
        score: float = 0.0,
        decision: str = "ALLOWED",
        route: str = "sql",
        resources: Optional[List[str]] = None,
        latency_ms: float = 0.0,
        masked_prompt: Optional[str] = None,
    ) -> int:
        """Sanitize prompt and record immutable audit trail."""
        raw_text = masked_prompt if masked_prompt is not None else (prompt or "")
        # MANDATORY: Mask PII before any persistence or logging
        sanitized_prompt = mask_prompt(raw_text, role=role)

        res_str = ",".join(resources) if isinstance(resources, list) else str(resources)
        now_dt = datetime.utcnow()

        # 1. Structured JSON Log Output
        audit_entry = {
            "timestamp": now_dt.isoformat(),
            "user_id": user_id,
            "role": role,
            "masked_prompt": sanitized_prompt,
            "intent_label": label,
            "confidence_score": round(score, 4),
            "governance_decision": decision,
            "execution_route": route,
            "resources_touched": res_str,
            "latency_ms": round(latency_ms, 2),
        }
        logger.info(f"AUDIT_RECORD: {json.dumps(audit_entry)}")

        # 2. Database Record Persistence
        record_id = 0
        try:
            with self.engine.begin() as conn:
                stmt = text("""
                    INSERT INTO audit_log
                    (timestamp, user_id, role, masked_prompt, label, score, decision, route, resources, latency_ms)
                    VALUES
                    (:timestamp, :user_id, :role, :masked_prompt, :label, :score, :decision, :route, :resources, :latency_ms)
                    """)
                result = conn.execute(
                    stmt,
                    {
                        "timestamp": now_dt,
                        "user_id": user_id,
                        "role": role,
                        "masked_prompt": sanitized_prompt,
                        "label": label,
                        "score": score,
                        "decision": decision,
                        "route": route,
                        "resources": res_str,
                        "latency_ms": latency_ms,
                    },
                )
                record_id = result.lastrowid or 1
        except Exception as exc:
            logger.error(f"Failed to write audit record to database: {exc}")

        return record_id

    log = log_request


_GLOBAL_AUDIT_LOGGER = None


def get_audit_logger() -> AuditLogger:
    """Retrieve shared AuditLogger instance."""
    global _GLOBAL_AUDIT_LOGGER
    if _GLOBAL_AUDIT_LOGGER is None:
        _GLOBAL_AUDIT_LOGGER = AuditLogger()
    return _GLOBAL_AUDIT_LOGGER
