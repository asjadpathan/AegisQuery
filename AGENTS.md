# Project rules for the coding agent
Project: AegisQuery. Read the Product Requirements Document (PRD) fully before coding. The PRD and implementation plan are the sources of truth.

## Working rules
1. Work one phase at a time. Do not start a phase until the previous phase's tests pass.
2. Before coding each phase, write a short plan (files to create, tests to write) and wait for approval.
3. Write tests alongside code. Run pytest, ruff, and black before declaring a task done.
4. Commit small and often with clear messages (feat:, fix:, test:, docs:, chore:).
5. Never commit secrets, real personal data, model weights, or .env. Use synthetic data only.
6. Never use f-strings or concatenation to build SQL from user input. All generated SQL must pass the validator.
7. Role comes only from the verified token. Never infer role from prompt text.
8. Every LLM call goes through app/llm/provider.py so the provider is swappable via env vars.
9. Log masked prompts only. Raw PII must never reach logs, the audit table, or error messages.
10. If a requirement is ambiguous or conflicts with the PRD, stop and ask instead of guessing.
11. Do not claim a metric you have not measured. Write real numbers to reports/.
12. Keep functions small, typed, and documented. Prefer plain Python over heavy frameworks.

## Commands
- Install: pip install -r requirements.txt
- Start Postgres: docker compose up -d postgres
- Run: uvicorn app.main:app --reload
- Test: pytest -q
- Lint: ruff check . && black --check .
- Seed DB: python data/seed_db.py
- Ingest docs: python -m app.ingestion.run --path data/sample_docs
- Train classifier: python training/train_intent_classifier.py
