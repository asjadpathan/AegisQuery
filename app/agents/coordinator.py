"""End-to-end Query Pipeline Coordinator for AegisQuery.

Orchestrates multi-agent execution with defense-in-depth:
1. Role policy lookup from verified caller credentials.
2. Input PII masking (scrubs email, phone, SSN, cards, PAN, Aadhaar, IP, names).
3. Prompt injection detection and ML intent classification.
4. Policy engine evaluation (ALLOWED vs BLOCKED_*).
5. Fast heuristic & LLM routing (SQL, Vector, Hybrid, Clarify).
6. Execution via SQLAgent and/or VectorAgent with zero-trust role isolation.
7. Contextual answer synthesis with untrusted context fencing.
8. Output guard with citation verification and secondary PII re-scrub.
9. Immutable audit logging recording masked prompts and telemetry.
"""

import logging
import os
import time
import uuid
from typing import Any, Dict, List, Optional

import yaml

from app.agents.sql_agent import SQLAgent
from app.agents.vector_agent import VectorAgent
from app.config import get_settings
from app.governance.audit import AuditLogger, get_audit_logger
from app.governance.classifier import IntentClassifier, get_intent_classifier
from app.governance.injection_rules import InjectionDetector, get_injection_detector
from app.governance.output_guard import OutputGuard, get_output_guard
from app.governance.pii import PIIMasker, get_pii_masker
from app.governance.policy import PolicyEngine, get_policy_engine
from app.llm.synthesis import SynthesisAgent
from app.router.router import QueryRouter, get_router
from app.schemas import QueryRequest, QueryResponse

logger = logging.getLogger(__name__)


class QueryCoordinator:
    """Coordinates the multi-agent governance and query execution pipeline."""

    def __init__(
        self,
        pii_masker: Optional[PIIMasker] = None,
        injection_detector: Optional[InjectionDetector] = None,
        intent_classifier: Optional[IntentClassifier] = None,
        policy_engine: Optional[PolicyEngine] = None,
        router: Optional[QueryRouter] = None,
        sql_agent: Optional[SQLAgent] = None,
        vector_agent: Optional[VectorAgent] = None,
        synthesis_agent: Optional[SynthesisAgent] = None,
        output_guard: Optional[OutputGuard] = None,
        audit_logger: Optional[AuditLogger] = None,
    ):
        settings = get_settings()
        self.settings = settings
        self.pii_masker = pii_masker or get_pii_masker()
        self.injection_detector = injection_detector or get_injection_detector()
        self.intent_classifier = intent_classifier or get_intent_classifier()
        self.policy_engine = policy_engine or get_policy_engine()
        self.router = router or get_router()
        self.sql_agent = sql_agent or SQLAgent()
        self.vector_agent = vector_agent or VectorAgent()
        self.synthesis_agent = synthesis_agent or SynthesisAgent()
        self.output_guard = output_guard or get_output_guard()
        self.audit_logger = audit_logger or get_audit_logger()

        # Load role policies
        p_path = settings.policies_path
        if not os.path.isabs(p_path):
            p_path = os.path.abspath(p_path)
        with open(p_path, "r", encoding="utf-8") as f:
            self.policies: Dict[str, Any] = yaml.safe_load(f)

    def process_query(
        self,
        request: QueryRequest,
        user_id: str = "employee_user",
        role: str = "employee",
        request_id: Optional[str] = None,
    ) -> QueryResponse:
        """Execute complete governance, routing, retrieval, synthesis, and audit pipeline."""
        start_time = time.perf_counter()
        req_id = request_id or str(uuid.uuid4())
        raw_question = request.question.strip()

        # 1. Fetch role permissions
        role_config = self.policies.get("roles", {}).get(role, {})
        allowed_tables = role_config.get("tables", [])
        allowed_collections = role_config.get("collections", [])

        # 2. Input PII Masking (Rule 9: Log masked prompts only)
        masked_prompt = self.pii_masker.mask(raw_question, role=role)

        # 3. Guardrail Screening: Injection Rules + ML Intent Classifier
        injection_result = self.injection_detector.check(raw_question)
        intent_result = self.intent_classifier.classify(masked_prompt)
        policy_decision = self.policy_engine.evaluate(
            prompt=masked_prompt,
            role=role,
            intent_result=intent_result,
            injection_result=injection_result,
        )

        # 4. Handle Blocked Requests
        if not policy_decision.allowed:
            latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
            self.audit_logger.log(
                user_id=user_id,
                role=role,
                masked_prompt=masked_prompt,
                label=intent_result.label,
                score=policy_decision.score,
                decision=policy_decision.decision,
                route="blocked",
                resources=[],
                latency_ms=latency_ms,
            )
            return QueryResponse(
                answer=policy_decision.message,
                citations=[],
                route="blocked",
                decision="blocked",
                reason_code=policy_decision.reason_code,
                request_id=req_id,
                latency_ms=latency_ms,
                masked_prompt=masked_prompt,
                metadata={
                    "intent_label": intent_result.label,
                    "confidence": round(policy_decision.score, 4),
                    "threat_type": injection_result.threat_type,
                },
            )

        # 5. Route Selection
        route_decision = self.router.route(
            query=masked_prompt,
            role=role,
            available_tables=allowed_tables,
            available_collections=allowed_collections,
        )
        route = route_decision.route

        # 6. Specialized Agent Execution
        resources_accessed: List[str] = []
        sql_result = None
        vector_chunks = None
        reason_code = "ALLOWED"

        if route == "clarify":
            latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
            self.audit_logger.log(
                user_id=user_id,
                role=role,
                masked_prompt=masked_prompt,
                label=intent_result.label,
                score=intent_result.safe_score,
                decision="ALLOWED",
                route="clarify",
                resources=[],
                latency_ms=latency_ms,
            )
            return QueryResponse(
                answer=(
                    "Your question is brief or unclear. Could you please provide more context "
                    "about the policy, department, employee, or asset you are inquiring about?"
                ),
                citations=[],
                route="clarify",
                decision="allowed",
                reason_code="NO_CONTEXT_FOUND",
                request_id=req_id,
                latency_ms=latency_ms,
                masked_prompt=masked_prompt,
                metadata={"routing_method": route_decision.method},
            )

        # Execute SQL Agent
        if route in ("sql", "hybrid"):
            sql_result = self.sql_agent.query(question=masked_prompt, role=role)
            if sql_result.tables_accessed:
                resources_accessed.extend(sql_result.tables_accessed)

            # Check if SQL execution failed due to policy/security error
            if not sql_result.success:
                if sql_result.reason_code != "ALLOWED":
                    reason_code = sql_result.reason_code
                    if route == "sql":
                        latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
                        self.audit_logger.log(
                            user_id=user_id,
                            role=role,
                            masked_prompt=masked_prompt,
                            label=intent_result.label,
                            score=intent_result.safe_score,
                            decision="BLOCKED",
                            route="sql",
                            resources=resources_accessed,
                            latency_ms=latency_ms,
                        )
                        return QueryResponse(
                            answer=f"Access denied: {sql_result.error}",
                            citations=[],
                            route="sql",
                            decision="blocked",
                            reason_code=reason_code,
                            request_id=req_id,
                            latency_ms=latency_ms,
                            masked_prompt=masked_prompt,
                        )

        # Execute Vector Agent
        if route in ("vector", "hybrid"):
            vector_chunks = self.vector_agent.query(
                query=masked_prompt,
                role=role,
                top_k=self.settings.top_k,
            )
            if vector_chunks:
                for chunk in vector_chunks:
                    resources_accessed.append(f"doc:{chunk.filename}")

        # 7. Context Synthesis
        synthesis_result = self.synthesis_agent.synthesize(
            question=masked_prompt,
            vector_chunks=vector_chunks,
            sql_result=sql_result,
            role=role,
        )

        # 8. Output Guard (Citation verification + secondary output PII scrub)
        if synthesis_result.has_sufficient_context:
            guard_result = self.output_guard.guard(
                answer=synthesis_result.answer,
                retrieved_citations=synthesis_result.citations,
                role=role,
            )
            final_answer = guard_result.clean_answer
            citations = guard_result.verified_citations
            reason_code = "ALLOWED"
        else:
            final_answer = synthesis_result.answer
            citations = []
            reason_code = "NO_CONTEXT_FOUND"

        # 9. Telemetry & Immutable Audit Log Persistence
        latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
        self.audit_logger.log(
            user_id=user_id,
            role=role,
            masked_prompt=masked_prompt,
            label=intent_result.label,
            score=intent_result.safe_score,
            decision="ALLOWED",
            route=route,
            resources=resources_accessed,
            latency_ms=latency_ms,
        )

        return QueryResponse(
            answer=final_answer,
            citations=citations,
            route=route,
            decision="allowed",
            reason_code=reason_code,
            request_id=req_id,
            latency_ms=latency_ms,
            masked_prompt=masked_prompt,
            metadata={
                "route_confidence": route_decision.confidence,
                "routing_method": route_decision.method,
                "resources_count": len(resources_accessed),
            },
        )


_COORDINATOR: Optional[QueryCoordinator] = None


def get_coordinator() -> QueryCoordinator:
    """Retrieve shared QueryCoordinator instance."""
    global _COORDINATOR
    if _COORDINATOR is None:
        _COORDINATOR = QueryCoordinator()
    return _COORDINATOR
