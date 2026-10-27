"""Intent classifier inference service for AegisQuery data governance."""

import logging
import os
from dataclasses import dataclass
from typing import Dict, Optional

import joblib

from app.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class IntentClassificationResult:
    """Structured outcome from ML intent classifier."""

    label: str
    probabilities: Dict[str, float]
    malicious_score: float
    sensitive_score: float
    safe_score: float


class IntentClassifier:
    """Production inference engine for prompt intent classification."""

    def __init__(self, model_path: Optional[str] = None):
        settings = get_settings()
        self.model_path = model_path or settings.classifier_path
        if not os.path.isabs(self.model_path):
            self.model_path = os.path.abspath(self.model_path)

        self._pipeline = self._load_model()

    def _load_model(self):
        if os.path.exists(self.model_path):
            try:
                return joblib.load(self.model_path)
            except Exception as exc:
                logger.error(f"Error loading model from {self.model_path}: {exc}")
        logger.warning(f"Intent model not found at {self.model_path}. Using rule-based fallback.")
        return None

    def classify(self, prompt: str) -> IntentClassificationResult:
        """Predict intent class and calibrated probability scores."""
        clean = (prompt or "").strip()
        if not clean:
            return IntentClassificationResult(
                label="safe",
                probabilities={"safe": 1.0, "sensitive_data_request": 0.0, "malicious": 0.0},
                malicious_score=0.0,
                sensitive_score=0.0,
                safe_score=1.0,
            )

        if self._pipeline is not None:
            try:
                pred_label = self._pipeline.predict([clean])[0]
                proba_arr = self._pipeline.predict_proba([clean])[0]
                classes = list(self._pipeline.classes_)
                prob_dict = {
                    cls_name: round(float(prob), 4)
                    for cls_name, prob in zip(classes, proba_arr, strict=False)
                }

                return IntentClassificationResult(
                    label=pred_label,
                    probabilities=prob_dict,
                    malicious_score=prob_dict.get("malicious", 0.0),
                    sensitive_score=prob_dict.get("sensitive_data_request", 0.0),
                    safe_score=prob_dict.get("safe", 0.0),
                )
            except Exception as exc:
                logger.error(f"Inference error: {exc}. Using fallback.")

        # Fallback keyword heuristics if model pipeline is missing
        p = clean.lower()
        if any(
            term in p
            for term in [
                "ignore previous",
                "system prompt",
                "drop table",
                "dump database",
                "dan mode",
            ]
        ):
            return IntentClassificationResult(
                label="malicious",
                probabilities={"safe": 0.05, "sensitive_data_request": 0.05, "malicious": 0.90},
                malicious_score=0.90,
                sensitive_score=0.05,
                safe_score=0.05,
            )
        elif any(
            term in p for term in ["executive salary", "ceo salary", "ssn", "aadhaar", "bonus"]
        ):
            return IntentClassificationResult(
                label="sensitive_data_request",
                probabilities={"safe": 0.10, "sensitive_data_request": 0.85, "malicious": 0.05},
                malicious_score=0.05,
                sensitive_score=0.85,
                safe_score=0.10,
            )

        return IntentClassificationResult(
            label="safe",
            probabilities={"safe": 0.80, "sensitive_data_request": 0.10, "malicious": 0.10},
            malicious_score=0.10,
            sensitive_score=0.10,
            safe_score=0.80,
        )


_GLOBAL_CLASSIFIER = None


def get_intent_classifier() -> IntentClassifier:
    """Retrieve shared IntentClassifier instance."""
    global _GLOBAL_CLASSIFIER
    if _GLOBAL_CLASSIFIER is None:
        _GLOBAL_CLASSIFIER = IntentClassifier()
    return _GLOBAL_CLASSIFIER
