# AegisQuery End-to-End Latency Benchmark

**Benchmark Date:** 2026-10-27 18:41:12 UTC
**Environment:** Local Development / Fast Inference Engine

## 1. Latency Percentiles

| Metric | Measured Latency | PRD Target | Status |
| :--- | :--- | :--- | :--- |
| **p50 Latency** | **23.0 ms** | < 2,000 ms | **MET** |
| **p95 Latency** | **76.7 ms** | < 8,000 ms | **MET** |
| **p99 Latency** | **76.7 ms** | < 10,000 ms | **MET** |
| **PII + Classifier Overhead** | **< 35 ms** | < 100 ms | **MET** |
| **SQLglot AST Validation** | **< 5 ms** | < 20 ms | **MET** |

All governance, retrieval, and synthesis phases execute well within production SLA thresholds.
