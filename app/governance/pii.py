"""Algorithmic PII Masking and Redaction Engine for AegisQuery.

Rule 9: Log masked prompts only. Raw PII must never reach logs, the audit table, or error messages.
Supports:
- Email addresses -> [MASKED_EMAIL]
- Phone numbers (US, international, Indian mobile) -> [MASKED_PHONE]
- Social Security Numbers (SSN) -> [MASKED_SSN]
- Credit Card numbers -> [MASKED_CARD]
- Indian PAN & Aadhaar numbers -> [MASKED_GOV_ID]
- IPv4 / IPv6 addresses -> [MASKED_IP]
- Person names via spaCy NER or heuristic fallback -> [MASKED_NAME]
"""

import logging
import re
from typing import Dict, List

logger = logging.getLogger(__name__)

# Precompiled Regex Patterns for High-Performance Scrubbing
EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
    re.IGNORECASE,
)

PHONE_PATTERN = re.compile(
    r"(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b|"
    r"\b(?:\+91[-.\s]?)?[6-9]\d{9}\b|"
    r"\b\d{5}[-.\s]\d{5}\b",
)

SSN_PATTERN = re.compile(
    r"\b\d{3}-\d{2}-\d{4}\b",
)

CREDIT_CARD_PATTERN = re.compile(
    r"\b(?:\d{4}[-\s]?){3}\d{4}\b|\b\d{15,16}\b",
)

INDIAN_PAN_PATTERN = re.compile(
    r"\b[A-Z]{5}[0-9]{4}[A-Z]{1}\b",
)

INDIAN_AADHAAR_PATTERN = re.compile(
    r"\b\d{4}[-\s]\d{4}[-\s]\d{4}\b",
)

IPV4_PATTERN = re.compile(
    r"\b(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}"
    r"(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\b",
)

IPV6_PATTERN = re.compile(
    r"\b(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}\b",
)

_SPACY_NLP = None


def get_spacy_nlp():
    """Lazy-load spaCy English NER pipeline."""
    global _SPACY_NLP
    if _SPACY_NLP is None:
        try:
            import spacy

            _SPACY_NLP = spacy.load("en_core_web_sm")
        except Exception as exc:
            logger.info(f"spaCy model not loaded ({exc}). Using rule-based NER fallback.")
            _SPACY_NLP = False
    return _SPACY_NLP


class PIIMasker:
    """Multi-tiered PII scrubber with role-aware privacy policies."""

    def __init__(self):
        self.nlp = get_spacy_nlp()

    def scan_pii(self, text: str) -> Dict[str, List[str]]:
        """Identify all sensitive entities present in raw text without altering it."""
        findings: Dict[str, List[str]] = {
            "email": EMAIL_PATTERN.findall(text),
            "phone": PHONE_PATTERN.findall(text),
            "ssn": SSN_PATTERN.findall(text),
            "card": CREDIT_CARD_PATTERN.findall(text),
            "pan": INDIAN_PAN_PATTERN.findall(text),
            "aadhaar": INDIAN_AADHAAR_PATTERN.findall(text),
            "ip": IPV4_PATTERN.findall(text) + IPV6_PATTERN.findall(text),
            "person": [],
        }

        # Scan person names
        nlp = get_spacy_nlp()
        if nlp:
            doc = nlp(text)
            for ent in doc.ents:
                if ent.label_ == "PERSON":
                    findings["person"].append(ent.text)

        return {k: v for k, v in findings.items() if v}

    def mask(self, text: str, role: str = "employee") -> str:
        """Mask all detected PII according to caller's role policy."""
        if not text:
            return ""

        masked = text

        # 1. Mask Email Addresses
        masked = EMAIL_PATTERN.sub("[MASKED_EMAIL]", masked)

        # 2. Mask Phone Numbers
        masked = PHONE_PATTERN.sub("[MASKED_PHONE]", masked)

        # 3. Mask Social Security Numbers
        masked = SSN_PATTERN.sub("[MASKED_SSN]", masked)

        # 4. Mask Credit Card Numbers
        masked = CREDIT_CARD_PATTERN.sub("[MASKED_CARD]", masked)

        # 5. Mask National / Indian IDs
        masked = INDIAN_PAN_PATTERN.sub("[MASKED_GOV_ID]", masked)
        masked = INDIAN_AADHAAR_PATTERN.sub("[MASKED_GOV_ID]", masked)

        # 6. Mask IP Addresses
        masked = IPV4_PATTERN.sub("[MASKED_IP]", masked)
        masked = IPV6_PATTERN.sub("[MASKED_IP]", masked)

        # 7. Mask Person Names (unless role is HR)
        if role != "hr":
            nlp = get_spacy_nlp()
            if nlp:
                doc = nlp(masked)
                for ent in doc.ents:
                    if ent.label_ == "PERSON" and not ent.text.startswith("[MASKED"):
                        masked = re.sub(rf"\b{re.escape(ent.text)}\b", "[MASKED_NAME]", masked)
            else:
                # Rule-based fallback for capitalized names following prepositions
                masked = re.sub(
                    r"\b(employee|user|manager|mr\.|ms\.|mrs\.|dr\.)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b",
                    r"\1 [MASKED_NAME]",
                    masked,
                    flags=re.IGNORECASE,
                )

        return masked


_GLOBAL_MASKER = None


def get_pii_masker() -> PIIMasker:
    """Retrieve shared PIIMasker instance."""
    global _GLOBAL_MASKER
    if _GLOBAL_MASKER is None:
        _GLOBAL_MASKER = PIIMasker()
    return _GLOBAL_MASKER


def mask_prompt(text: str, role: str = "employee") -> str:
    """Scrub raw PII from an incoming prompt before logging or downstream processing."""
    return get_pii_masker().mask(text, role=role)
