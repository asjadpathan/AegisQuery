# Database Schema Evolution and Migration Standards

## 1. Backward Compatibility Rule
All database schema alterations must be backward-compatible with the immediately preceding application version.
- Adding columns: Must be nullable or have a default value.
- Renaming columns: Requires a multi-stage expand/contract migration pattern.
- Dropping tables: Must be deprecated across at least two release cycles.

## 2. Index Creation
All indexes on tables exceeding 100,000 rows must use `CONCURRENTLY` in PostgreSQL to prevent table locks.
