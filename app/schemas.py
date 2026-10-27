"""Data models and schemas for AegisQuery API requests and responses."""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class Citation(BaseModel):
    """Citation referencing a verified data source in the answer."""

    source_type: str = Field(
        ...,
        description="Type of source: 'doc' (unstructured text) or 'sql' (relational table)",
        examples=["doc", "sql"],
    )
    name: str = Field(
        ...,
        description="Source identifier (document filename or SQL table name)",
        examples=["paid_time_off_policy.md", "hardware_inventory"],
    )
    location: Optional[str] = Field(
        default=None,
        description="Location within source (e.g. page number, row count, or filter)",
        examples=["p. 1", "5 rows"],
    )
    snippet: Optional[str] = Field(
        default=None,
        description="Relevant text snippet or column summary",
    )


class QueryRequest(BaseModel):
    """Incoming user query request."""

    question: str = Field(
        ...,
        min_length=1,
        max_length=4000,
        description="Natural language question from the user",
        examples=["How many days of paid leave does a new employee get?"],
    )
    session_id: Optional[str] = Field(
        default=None,
        description="Optional session tracking identifier",
    )


class QueryResponse(BaseModel):
    """Structured response from the AegisQuery multi-agent governance pipeline."""

    answer: str = Field(
        ...,
        description="Synthesized answer grounded in authorized context or safety explanation",
    )
    citations: List[Citation] = Field(
        default_factory=list,
        description="Verified list of sources cited in the answer",
    )
    route: str = Field(
        ...,
        description="Selected agent route: 'sql', 'vector', 'hybrid', 'clarify', or 'blocked'",
        examples=["sql", "vector", "hybrid", "clarify", "blocked"],
    )
    decision: str = Field(
        ...,
        description="Governance policy outcome: 'allowed' or 'blocked'",
        examples=["allowed", "blocked"],
    )
    reason_code: str = Field(
        ...,
        description="Standardized machine-readable governance code",
        examples=[
            "ALLOWED",
            "BLOCKED_SENSITIVE_INTENT",
            "BLOCKED_MALICIOUS",
            "BLOCKED_ROLE_POLICY",
            "BLOCKED_UNSAFE_SQL",
            "NO_CONTEXT_FOUND",
            "PROVIDER_ERROR",
        ],
    )
    request_id: str = Field(
        ...,
        description="Unique UUID tracking this query request",
    )
    latency_ms: float = Field(
        ...,
        description="Total end-to-end pipeline processing latency in milliseconds",
    )
    masked_prompt: Optional[str] = Field(
        default=None,
        description="Sanitized version of prompt with PII tokens replaced",
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional diagnostic metadata (e.g. execution counts, intent score)",
    )
