# Incident Response and Severity Classification

## 1. Severity Levels
- SEV-1 (Critical Outage): Core querying or database down for > 50% of users. Escalation time: < 10 minutes. 24/7 on-call bridge.
- SEV-2 (Major Degradation): High latency (> 8s) or partial failure of text-to-SQL engine. Escalation time: < 30 minutes.
- SEV-3 (Minor Defect): Edge case routing failure or non-critical admin portal issue. Handled during normal working hours.

## 2. Post-Mortem Requirements
Every SEV-1 and SEV-2 incident requires a published blameless post-mortem within 48 hours detailing root cause, timeline, and corrective actions.
