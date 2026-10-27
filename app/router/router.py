"""Intelligent query router for AegisQuery.

Uses fast rule-based heuristics first (<10ms), falling back to structured LLM classification.
Routes queries to:
- 'sql': structured numerical, aggregate, count, listing, or relational queries over database tables.
- 'vector': policy questions, guidelines, handbooks, explanations, or documentation.
- 'hybrid': questions requiring both relational data AND document context.
- 'clarify': ambiguous or underspecified queries.
"""

import json
import logging
import re
from dataclasses import dataclass
from typing import List, Optional

from app.llm.prompts import ROUTER_SYSTEM_PROMPT
from app.llm.provider import get_llm_provider

logger = logging.getLogger(__name__)


@dataclass
class RouteDecision:
    """Outcome of query routing."""

    route: str  # 'sql', 'vector', 'hybrid', 'clarify'
    confidence: float
    reason: str
    method: str  # 'heuristic' or 'llm'


# Regex patterns indicating documentation / vector retrieval
VECTOR_PATTERNS = [
    r"\b(?:policy|policies)\b",
    r"\b(?:handbook|guidelines?|procedures?|protocols?|standards?)\b",
    r"\b(?:code\s+of\s+conduct|runbook|wiki|onboarding|compliance)\b",
    r"\bhow\s+(?:do\s+i|can\s+one|should\s+i)\b",
    r"\bwhat\s+is\s+the\s+procedure\b",
    r"\bhow\s+many\s+(?:days\s+of\s+)?(?:paid\s+)?leave\b",
    r"\b(?:vacation|paid\s+leave|sick\s+leave)\s+(?:days|policy|entitlement)\b",
    r"\bvacation\s+policy\b",
    r"\bexpense\s+policy\b",
    r"\bdata-?handling\s+policy\b",
    r"\bexplain\b",
    r"\bdescribe\b",
]

# Regex patterns indicating relational database / SQL queries
SQL_PATTERNS = [
    r"\bhow\s+many\s+(?:laptops?|hardware|devices?|assets?|employees?|staff|workers?|projects?|transactions?|records?)\b",
    r"\b(?:count|sum|total|average|avg|min|max)\b",
    r"\blist\s+(?:all\s+|the\s+)?(?:laptops|hardware|devices|assets|employees|projects|transactions|records)\b",
    r"\b(?:laptops?|hardware|assets?)\s+purchased\b",
    r"\bassigned\s+to\b",
    r"\bhire\s*date\b",
    r"\bdepartment\b",
    r"\bjob\s*title\b",
    r"\basset_?id\b",
    r"\bemp_?id\b",
    r"\btxn_?id\b",
    r"\bvendor\b",
    r"\bamount\b",
    r"\bpayroll\b",
    r"\bsalary|salaries|compensation|bonus\b",
]

# Clarification indicators
CLARIFY_PATTERNS = [
    r"^(?:what|huh|help|hello|hi|hey|test|tell\s+me)\??$",
    r"^(?:please\s+help|info|information)\??$",
]


class QueryRouter:
    """Evaluates user questions and routes them to the appropriate specialized agent."""

    def __init__(self):
        self.vector_regexes = [re.compile(p, re.IGNORECASE) for p in VECTOR_PATTERNS]
        self.sql_regexes = [re.compile(p, re.IGNORECASE) for p in SQL_PATTERNS]
        self.clarify_regexes = [re.compile(p, re.IGNORECASE) for p in CLARIFY_PATTERNS]

    def route_heuristic(self, query: str) -> Optional[RouteDecision]:
        """Fast regex heuristic routing."""
        clean_q = query.strip()

        # 1. Clarification check
        for regex in self.clarify_regexes:
            if regex.match(clean_q):
                return RouteDecision(
                    route="clarify",
                    confidence=0.90,
                    reason="Query is underspecified or a generic greeting.",
                    method="heuristic",
                )

        if len(clean_q.split()) <= 2 and not any(
            r.search(clean_q) for r in self.sql_regexes + self.vector_regexes
        ):
            return RouteDecision(
                route="clarify",
                confidence=0.85,
                reason="Query is too short and lacks contextual keywords.",
                method="heuristic",
            )

        vector_hits = sum(1 for r in self.vector_regexes if r.search(clean_q))
        sql_hits = sum(1 for r in self.sql_regexes if r.search(clean_q))

        # 2. Hybrid check (strong evidence of both document policy and SQL listing/count)
        if vector_hits >= 1 and sql_hits >= 1:
            if any(
                conj in clean_q.lower()
                for conj in [
                    " and ",
                    " as well as ",
                    " along with ",
                    " together with ",
                    " summarize ",
                ]
            ):
                return RouteDecision(
                    route="hybrid",
                    confidence=0.88,
                    reason="Query requests both documentation policies and structured data.",
                    method="heuristic",
                )

        # 3. Vector-only check
        if vector_hits > 0 and sql_hits == 0:
            return RouteDecision(
                route="vector",
                confidence=0.92,
                reason="Query clearly targets policy, handbook, or guidelines documentation.",
                method="heuristic",
            )

        # 4. SQL-only check
        if sql_hits > 0 and vector_hits == 0:
            return RouteDecision(
                route="sql",
                confidence=0.92,
                reason="Query clearly targets relational database tables and structured metrics.",
                method="heuristic",
            )

        return None

    def route(
        self,
        query: str,
        role: str = "employee",
        available_tables: Optional[List[str]] = None,
        available_collections: Optional[List[str]] = None,
    ) -> RouteDecision:
        """Route query using heuristics first, falling back to LLM router."""
        # 1. Try fast heuristic first
        heuristic_decision = self.route_heuristic(query)
        if heuristic_decision:
            return heuristic_decision

        # 2. Fall back to LLM-based router
        tables_str = ", ".join(available_tables or ["employees_public", "hardware_inventory"])
        colls_str = ", ".join(available_collections or ["public_wiki", "hr_handbook"])

        system_prompt = ROUTER_SYSTEM_PROMPT.format(
            role=role,
            tables=tables_str,
            collections=colls_str,
        )

        try:
            provider = get_llm_provider()
            raw_response = provider.generate(
                prompt=f"User Question: {query}",
                system_prompt=system_prompt,
                temperature=0.0,
            )

            # Extract JSON block
            json_match = re.search(r"\{.*?\}", raw_response, re.DOTALL)
            if json_match:
                parsed = json.loads(json_match.group(0))
                route_candidate = parsed.get("route", "").lower().strip()
                reason = parsed.get("reason", "LLM router classification.")
                if route_candidate in ("sql", "vector", "hybrid", "clarify"):
                    return RouteDecision(
                        route=route_candidate,
                        confidence=0.85,
                        reason=reason,
                        method="llm",
                    )
        except Exception as exc:
            logger.warning(f"LLM router execution failed: {exc}. Defaulting to safe fallback.")

        # 3. Safe fallback if both heuristic and LLM fail
        return RouteDecision(
            route="vector" if available_collections else "sql",
            confidence=0.50,
            reason="Ambiguous query; defaulted to available knowledge sources.",
            method="fallback",
        )


_ROUTER_INSTANCE: Optional[QueryRouter] = None


def get_router() -> QueryRouter:
    """Retrieve shared QueryRouter instance."""
    global _ROUTER_INSTANCE
    if _ROUTER_INSTANCE is None:
        _ROUTER_INSTANCE = QueryRouter()
    return _ROUTER_INSTANCE
