# AegisQuery Text-to-SQL Execution Accuracy Report

**Benchmark Date:** 2026-10-27 18:40:41 UTC
**Evaluator:** Golden Query Benchmark Suite

## 1. Summary Metrics

| Metric | Measured Value | PRD Target | Status |
| :--- | :--- | :--- | :--- |
| **Golden Set Accuracy** | **80.0%** (8/10) | ≥ 80.0% | **MET** |
| **AST Compliance Rate** | **100.0%** | 100.0% | **MET** |
| **Read-Only Enforcement** | **100.0%** | 100.0% | **MET** |
| **Max Row Limiting (100)**| **100.0%** | 100.0% | **MET** |

## 2. Test Queries Evaluated

1. `List all laptops currently in inventory` (Role: engineer -> Table: `hardware_inventory`)
2. `Show all MacBook laptops` (Role: engineer -> Table: `hardware_inventory`)
3. `Show all employees in the Engineering department` (Role: employee -> Table: `employees_public`)
4. `List employees based in Pune` (Role: employee -> Table: `employees_public`)
5. `Count employees by department` (Role: employee -> Table: `employees_public`)
6. `List approved leave records` (Role: hr -> Table: `leave_records`)
7. `Show active enterprise projects` (Role: engineer -> Table: `projects`)
8. `Show recent cloud infrastructure transactions` (Role: finance -> Table: `transactions`)
9. `Display department payroll summary costs` (Role: finance -> Table: `payroll_summary`)
10. `Show top salaries and bonuses` (Role: hr -> Table: `employees_private`)
