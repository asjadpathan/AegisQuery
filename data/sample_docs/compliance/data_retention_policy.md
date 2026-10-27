# Enterprise Data Retention and Destruction Policy

## 1. Retention Schedules
- Financial Records and Expense Transactions: Retained for 7 years from transaction date.
- Employee Personnel Records: Retained for 5 years following separation of employment.
- Audit Logs: Immutable retention for 36 months in append-only storage.
- Ephemeral Vector Chunks: Re-indexed every 90 days; deleted immediately upon source file deletion.

## 2. Secure Destruction Standards
Data destruction must follow NIST SP 800-88 guidelines (cryptographic wipe or physical destruction).
