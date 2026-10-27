# SOC 2 Type II Security Controls Architecture

## 1. Access Control (CC6.1)
Access to production environments is strictly role-based and governed by the principle of least privilege. All SSH and database administrative sessions require ephemeral Just-In-Time (JIT) access requests approved by two engineers.

## 2. Encryption Standards (CC6.6)
- In-Transit: TLS 1.3 mandatory across all public and inter-service communication.
- At-Rest: AES-256 encryption applied to all database tablespaces, backups, and vector embeddings.
