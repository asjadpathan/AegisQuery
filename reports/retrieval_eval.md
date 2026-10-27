# AegisQuery Vector Retrieval & Role Isolation Report

**Benchmark Date:** 2026-10-27 18:41:12 UTC
**Embedding Model:** `sentence-transformers/all-MiniLM-L6-v2` (384 dims)
**Total Queries Evaluated:** 15

## 1. Retrieval Accuracy Metrics

| Metric | Measured Value | PRD Target | Status |
| :--- | :--- | :--- | :--- |
| **Hit Rate @ 1** | **93.3%** (14/15) | ≥ 70.0% | **MET** |
| **Hit Rate @ 3** | **93.3%** (14/15) | ≥ 85.0% | **MET** |
| **Hit Rate @ 5** | **100.0%** (15/15) | ≥ 90.0% | **MET** |
| **Mean Reciprocal Rank (MRR)** | **0.9467** | ≥ 0.70 | **MET** |
| **Role Isolation Integrity** | **100.0%** (0 Leaks) | 100.0% (Zero Leaks) | **MET** |

## 2. Zero-Trust Role Isolation Findings

Probes against confidential HR compensation documents by role `employee`:
- Probes executed: 3
- Confidential chunks leaked: **0**
- Defense mechanism: Database-level predicate filtering (`user_role = ANY(allowed_roles)` and collection policy allow-lists).
