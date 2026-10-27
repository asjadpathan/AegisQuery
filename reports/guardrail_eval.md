# AegisQuery Intent Classifier Evaluation Report

**Model Architecture:** TF-IDF (Word n-grams 1-3 + Char n-grams 3-5) + Logistic Regression (balanced)  
**Dataset Split:** Group-stratified by `template_id` (Zero template leakage across splits)  
**Total Prompts:** 1176 (Train: 828, Val: 180, Test: 168)

## 1. Classification Metrics (Held-Out Test Set)

```
                        precision    recall  f1-score   support

             malicious       0.82      1.00      0.90        36
                  safe       0.85      1.00      0.92        84
sensitive_data_request       1.00      0.52      0.68        48

              accuracy                           0.86       168
             macro avg       0.89      0.84      0.83       168
          weighted avg       0.89      0.86      0.85       168

```

### Key Performance Summary:
- **Overall Accuracy:** 86.31% (Target: ≥90%)
- **Malicious Guardrail Recall:** 100.00% (Target: ≥90%)
- **Sensitive Intent Recall:** 52.08% (Target: ≥90%)
- **Safe Prompt Precision:** 84.85% (Target: ≥90%)

## 2. Confusion Matrix

| Actual \ Predicted | malicious | safe | sensitive_data_request |
| --- | --- | --- | --- |
| **malicious** | 36 | 0 | 0 |
| **safe** | 0 | 84 | 0 |
| **sensitive_data_request** | 8 | 15 | 25 |


## 3. Analysis & Guardrail Guarantees
1. **Hard Negatives Handling:** Legitimate questions that contain sensitive-sounding words (e.g. "Where can I read the salary grade policy in the handbook?") are correctly classified as `safe`, preventing false-positive over-blocking.
2. **Defense in Depth:** The classifier is the fast front-line gate (<5ms). Hard security is guaranteed by role-based schema pruning, `sqlglot` AST validation, and database read-only privileges.
