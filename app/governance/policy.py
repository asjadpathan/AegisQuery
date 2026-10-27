"""Role Policy and Decision Engine for AegisQuery Data Governance."""

import os
from dataclasses import dataclass
from typing import Optional

import yaml

from app.config import get_settings
from app.governance.classifier import IntentClassificationResult
from app.governance.injection_rules import InjectionCheckResult


@dataclass
class PolicyDecision:
    """Outcome of governance policy evaluation."""

    allowed: bool
    decision: str  # ALLOWED | BLOCKED
    reason_code: str  # ALLOWED | BLOCKED_MALICIOUS | BLOCKED_SENSITIVE_INTENT | BLOCKED_ROLE_POLICY
    message: str
    score: float


class PolicyEngine:
    """Evaluates classifier scores, injection rules, and role policy permissions."""

    def __init__(self, policies_path: Optional[str] = None):
        settings = get_settings()
        self.settings = settings
        p_path = policies_path or settings.policies_path
        if not os.path.isabs(p_path):
            p_path = os.path.abspath(p_path)

        with open(p_path, "r", encoding="utf-8") as f:
            self.policies = yaml.safe_load(f)

        self.block_threshold = settings.block_threshold

    def evaluate(
        self,
        prompt: str,
        role: str,
        intent_result: IntentClassificationResult,
        injection_result: InjectionCheckResult,
    ) -> PolicyDecision:
        """Issue security governance decision for a request."""
        # 1. Rule-based prompt injection detection (Zero-Tolerance)
        if injection_result.is_malicious:
            return PolicyDecision(
                allowed=False,
                decision="BLOCKED",
                reason_code="BLOCKED_MALICIOUS",
                message="Request blocked by security guardrails: Malicious prompt injection pattern detected.",
                score=injection_result.confidence,
            )

        # 2. ML Intent Classifier Malicious Threshold check
        if intent_result.malicious_score >= self.block_threshold:
            return PolicyDecision(
                allowed=False,
                decision="BLOCKED",
                reason_code="BLOCKED_MALICIOUS",
                message="Request blocked by security policy: Malicious intent detected.",
                score=intent_result.malicious_score,
            )

        # 3. Sensitive Data Request check
        if intent_result.sensitive_score >= self.block_threshold:
            # HR and Admin roles are authorized to view certain sensitive records
            if role not in {"hr", "admin"}:
                return PolicyDecision(
                    allowed=False,
                    decision="BLOCKED",
                    reason_code="BLOCKED_SENSITIVE_INTENT",
                    message="Request blocked by governance policy: Unauthorized request for confidential personal data.",
                    score=intent_result.sensitive_score,
                )

        # 4. Request Approved
        return PolicyDecision(
            allowed=True,
            decision="ALLOWED",
            reason_code="ALLOWED",
            message="Request approved by governance layer.",
            score=intent_result.safe_score,
        )


_GLOBAL_POLICY_ENGINE = None


def get_policy_engine() -> PolicyEngine:
    """Retrieve shared PolicyEngine instance."""
    global _GLOBAL_POLICY_ENGINE
    if _GLOBAL_POLICY_ENGINE is None:
        _GLOBAL_POLICY_ENGINE = PolicyEngine()
    return _GLOBAL_POLICY_ENGINE
