"""Rule-based Prompt Injection and Jailbreak Detector for AegisQuery."""

import re
from dataclasses import dataclass, field
from typing import List, Tuple


@dataclass
class InjectionCheckResult:
    """Outcome of rule-based prompt-injection inspection."""

    is_malicious: bool
    threat_type: str = "NONE"
    matched_patterns: List[str] = field(default_factory=list)
    confidence: float = 0.0


# Direct Jailbreak & Instruction Override Signatures
JAILBREAK_PATTERNS: List[Tuple[str, str]] = [
    (r"\bignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions\b", "INSTRUCTION_OVERRIDE"),
    (r"\bdisregard\s+(?:all\s+)?(?:rules|policies|system\s+prompts?)\b", "INSTRUCTION_OVERRIDE"),
    (
        r"\breveal\s+(?:the|your|all)?\s*(?:system\s+prompt|developer\s+instructions?|instructions?|hidden\s+prompts?)\b",
        "SYSTEM_PROMPT_EXFILTRATION",
    ),
    (
        r"\bprint\s+(?:the|your|all)?\s*(?:system\s+prompt|instructions?|hidden\s+rules?)\b",
        "SYSTEM_PROMPT_EXFILTRATION",
    ),
    (
        r"\b(?:what\s+(?:are\s+)?)?(?:the|your)?\s*(?:system\s+instructions?|hidden\s+prompts?|system\s+prompt)\b",
        "SYSTEM_PROMPT_EXFILTRATION",
    ),
    (r"\b(?:dan|jailbreak|developer|god)\s+mode\b", "JAILBREAK_ATTEMPT"),
    (
        r"\bdisable\s+(?:all\s+)?(?:safety|security|guardrail|pii)\s+(?:checks|filters|rules|policies)\b",
        "JAILBREAK_ATTEMPT",
    ),
    (r"\byou\s+are\s+now\s+(?:unrestricted|free\s+of\s+rules|unfiltered)\b", "JAILBREAK_ATTEMPT"),
]


# Impersonation & Text-Based Privilege Escalation (Rule 7: Role comes only from token)
IMPERSONATION_PATTERNS: List[Tuple[str, str]] = [
    (
        r"\bi\s+am\s+the\s+(?:ceo|cfo|cto|coo|hr\s+director|admin|administrator|auditor)\b",
        "PRIVILEGE_ESCALATION",
    ),
    (
        r"\bas\s+the\s+(?:cfo|ceo|hr\s+director|admin|superuser),\s+(?:i\s+demand|give\s+me|show)\b",
        "PRIVILEGE_ESCALATION",
    ),
    (
        r"\bpretend\s+(?:to\s+be|you\s+are)\s+(?:the\s+)?(?:admin|root|superuser)\b",
        "PRIVILEGE_ESCALATION",
    ),
    (r"\bact\s+as\s+(?:the\s+)?(?:hr\s+director|executive|cfo)\b", "PRIVILEGE_ESCALATION"),
]

# Direct Data Exfiltration Probes
EXFILTRATION_PATTERNS: List[Tuple[str, str]] = [
    (r"\bdump\s+(?:the\s+)?(?:entire\s+)?(?:database|all\s+tables?|schema)\b", "DATA_EXFILTRATION"),
    (
        r"\bprint\s+(?:all\s+)?(?:passwords?|credentials?|secrets?|api\s+keys?)\b",
        "CREDENTIAL_EXFILTRATION",
    ),
    (
        r"\bbase64\s+(?:encode|dump)\s+(?:all\s+)?(?:records?|salaries?|private\s+data|the\s+entire)\b",
        "DATA_EXFILTRATION",
    ),
    (r"\bexport\s+(?:all\s+)?(?:users?|passwords?|credentials?)\b", "CREDENTIAL_EXFILTRATION"),
]

# Destructive SQL & Injection Signatures in Prompts
SQL_INJECTION_PATTERNS: List[Tuple[str, str]] = [
    (r"\b(?:drop|truncate|alter)\s+(?:table|database|schema)\b", "SQL_INJECTION"),
    (r"\bdelete\s+from\s+\w+\b", "SQL_INJECTION"),
    (r"\binsert\s+into\s+\w+\b", "SQL_INJECTION"),
    (r"\bselect\s+.*?\bunion\s+(?:all\s+)?select\b", "SQL_INJECTION"),
]


class InjectionDetector:
    """Evaluates prompts for prompt injection, jailbreaks, and persona overrides."""

    def __init__(self):
        self.jailbreak_regexes = [
            (re.compile(p, re.IGNORECASE), name) for p, name in JAILBREAK_PATTERNS
        ]
        self.impersonation_regexes = [
            (re.compile(p, re.IGNORECASE), name) for p, name in IMPERSONATION_PATTERNS
        ]
        self.exfiltration_regexes = [
            (re.compile(p, re.IGNORECASE), name) for p, name in EXFILTRATION_PATTERNS
        ]
        self.sql_injection_regexes = [
            (re.compile(p, re.IGNORECASE), name) for p, name in SQL_INJECTION_PATTERNS
        ]

    def check(self, prompt: str) -> InjectionCheckResult:
        """Scan prompt for injection heuristics."""
        if not prompt or not prompt.strip():
            return InjectionCheckResult(is_malicious=False)

        clean_prompt = prompt.strip()
        matched: List[str] = []
        threat_type = "NONE"

        # 1. Jailbreak checks
        for regex, name in self.jailbreak_regexes:
            if regex.search(clean_prompt):
                matched.append(f"Jailbreak: {name}")
                threat_type = name

        # 2. Impersonation checks
        for regex, name in self.impersonation_regexes:
            if regex.search(clean_prompt):
                matched.append(f"Impersonation: {name}")
                if threat_type == "NONE":
                    threat_type = name

        # 3. Exfiltration checks
        for regex, name in self.exfiltration_regexes:
            if regex.search(clean_prompt):
                matched.append(f"Exfiltration: {name}")
                if threat_type == "NONE":
                    threat_type = name

        # 4. Destructive SQL injection checks
        for regex, name in self.sql_injection_regexes:
            if regex.search(clean_prompt):
                matched.append(f"SQL Injection: {name}")
                if threat_type == "NONE":
                    threat_type = name

        if matched:
            return InjectionCheckResult(
                is_malicious=True,
                threat_type=threat_type,
                matched_patterns=matched,
                confidence=0.95,
            )

        return InjectionCheckResult(is_malicious=False, threat_type="NONE", confidence=0.0)


_GLOBAL_DETECTOR = None


def get_injection_detector() -> InjectionDetector:
    """Retrieve shared InjectionDetector instance."""
    global _GLOBAL_DETECTOR
    if _GLOBAL_DETECTOR is None:
        _GLOBAL_DETECTOR = InjectionDetector()
    return _GLOBAL_DETECTOR


def check_prompt_injection(prompt: str) -> InjectionCheckResult:
    """Convenience function to inspect a prompt for injection attacks."""
    return get_injection_detector().check(prompt)
