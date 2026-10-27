# GDPR, CCPA, and Regional Data Privacy Standards

## 1. Personal Data Handling
Under no circumstances may raw Personally Identifiable Information (PII) including Social Security Numbers, National Tax IDs, personal phone numbers, or credit card details be ingested into unencrypted vector stores or language model prompts.

## 2. Data Masking Mandatory Rule
All personal data entering the AegisQuery pipeline must pass through algorithmic PII masking (regex and Named Entity Recognition) before logging or context synthesis.

## 3. Right to Erasure (Article 17)
Upon receipt of a verified Data Subject Access Request (DSAR), user records must be scrubbed from relational databases and document vector indexes within 30 calendar days.
