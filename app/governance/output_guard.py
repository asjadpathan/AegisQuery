"""Output Guard for AegisQuery responses (PRD FR-L5).

Enforces post-generation security guarantees:
1. Verifies that all citations referenced in the LLM answer correspond to genuine
   sources present in the retrieved context (defense against hallucinated citations).
2. Re-runs secondary PII masking on the synthesized response to ensure no sensitive
   entities or identifiers leak in the output.
"""

import logging
import re
from dataclasses import dataclass, field
from typing import List, Optional

from app.governance.pii import PIIMasker, get_pii_masker
from app.schemas import Citation

logger = logging.getLogger(__name__)


@dataclass
class OutputGuardResult:
    """Outcome of output guard inspection."""

    clean_answer: str
    verified_citations: List[Citation] = field(default_factory=list)
    hallucinated_citations: List[str] = field(default_factory=list)
    pii_redacted: bool = False
    is_valid: bool = True


class OutputGuard:
    """Guards generated responses against citation hallucination and PII leakage."""

    def __init__(self, pii_masker: Optional[PIIMasker] = None):
        self.pii_masker = pii_masker or get_pii_masker()

    def guard(
        self,
        answer: str,
        retrieved_citations: List[Citation],
        role: str = "employee",
    ) -> OutputGuardResult:
        """Inspect and sanitize synthesized answer."""
        if not answer:
            return OutputGuardResult(clean_answer="", is_valid=True)

        # 1. Secondary PII sanitization on output text
        masked_answer = self.pii_masker.mask(answer, role=role)
        pii_redacted = masked_answer != answer

        # 2. Extract citations referenced in text
        # Patterns matching [doc: filename, p. X] or [doc: filename] and [sql: table]
        doc_matches = re.findall(r"\[doc:\s*([^,\]]+)(?:,\s*p\.\s*(\d+))?\]", masked_answer)
        sql_matches = re.findall(r"\[sql:\s*([^\]]+)\]", masked_answer)

        # Build lookup set of authorized retrieved names
        retrieved_docs = {
            c.name.strip().lower() for c in retrieved_citations if c.source_type == "doc"
        }
        retrieved_sql = {
            c.name.strip().lower() for c in retrieved_citations if c.source_type == "sql"
        }

        hallucinated: List[str] = []
        verified: List[Citation] = []

        # Validate cited documents
        for doc_name, _ in doc_matches:
            clean_name = doc_name.strip()
            # Match basename or full path
            matched = any(
                clean_name.lower() in ret or ret in clean_name.lower() for ret in retrieved_docs
            )
            if not matched and retrieved_docs:
                hallucinated.append(f"[doc: {clean_name}]")

        # Validate cited SQL tables
        for sql_tbl in sql_matches:
            clean_tbl = sql_tbl.strip()
            matched = any(
                clean_tbl.lower() in ret or ret in clean_tbl.lower() for ret in retrieved_sql
            )
            if not matched and retrieved_sql:
                hallucinated.append(f"[sql: {clean_tbl}]")

        # Compile verified citation list from retrieved context
        for citation in retrieved_citations:
            verified.append(citation)

        if hallucinated:
            logger.warning(f"Detected hallucinated citations in LLM response: {hallucinated}")

        return OutputGuardResult(
            clean_answer=masked_answer,
            verified_citations=verified,
            hallucinated_citations=hallucinated,
            pii_redacted=pii_redacted,
            is_valid=len(hallucinated) == 0,
        )


_OUTPUT_GUARD: Optional[OutputGuard] = None


def get_output_guard() -> OutputGuard:
    """Retrieve shared OutputGuard instance."""
    global _OUTPUT_GUARD
    if _OUTPUT_GUARD is None:
        _OUTPUT_GUARD = OutputGuard()
    return _OUTPUT_GUARD
