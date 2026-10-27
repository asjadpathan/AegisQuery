"""Generate 20 comprehensive synthetic documentation files for AegisQuery across 5 collections."""

import os

DOCUMENTS = {
    # 1. PUBLIC WIKI
    "public_wiki/about_company.md": """# About Aegis Corporation

## 1. Overview
Aegis Corporation is a global industrial technology leader delivering cutting-edge software, supply-chain automation, and smart telemetry solutions. Founded in 2012, Aegis operates development centers across North America, Europe, and Asia-Pacific.

## 2. Core Values
- Integrity First: Absolute compliance with legal, ethical, and environmental standards.
- Customer Focus: Delivering reliable, high-availability software platforms.
- Continuous Innovation: Investing in generative AI, automated logistics, and data governance.

## 3. Communication Channels
- General Inquiries: info@aegis-example.com
- Intranet Portal: https://intranet.aegis-example.internal
- All-Hands Meetings: First Thursday of each quarter.
""",
    "public_wiki/office_locations.md": """# Global Office Directory

## Pune Development Center (India GCC)
- Address: Tower B, Cyber City Park, Viman Nagar, Pune, Maharashtra 411014
- Operating Hours: 09:00 - 18:00 IST
- Facilities: High-performance compute lab, hardware testing bench, wellness center.

## Chicago Headquarters (United States)
- Address: 100 North Riverside Plaza, Suite 1800, Chicago, IL 60606
- Operating Hours: 08:30 - 17:30 CST
- Facilities: Executive briefing center, operations nerve center.

## Brussels Regional Office (Europe)
- Address: Boulevard du Souverain 100, 1170 Brussels, Belgium
- Operating Hours: 09:00 - 18:00 CET
- Focus: European compliance, logistics integrations, and commercial operations.
""",
    "public_wiki/travel_expense_policy.md": """# Enterprise Travel and Expense Policy

## 1. Scope and Eligibility
This policy applies to all full-time employees traveling on company-authorized business.

## 2. Lodging and Flights
- Domestic Flights: Economy class for flights under 5 hours. Premium economy permitted for flights exceeding 5 hours.
- International Flights: Business class permitted only for non-stop flights exceeding 8 continuous hours with Director approval.
- Hotel Caps: Standard business hotels up to $220/night (US/EU) or ₹7,500/night (India).

## 3. Daily Per Diem
- Meals and Incidentals: $75 per day in Tier 1 cities, $55 in Tier 2 cities.
- Receipts: Itemized receipts are mandatory for any individual expense exceeding $25.
- Expense Submission: All reimbursement claims must be submitted via the finance portal within 14 calendar days of trip conclusion.
""",
    "public_wiki/general_it_faq.md": """# General IT Support FAQ

## 1. Laptop Provisioning
All full-time staff receive a standard corporate device:
- Engineering / Data Science: 16-inch Apple MacBook Pro M3 or Dell XPS 15 (32GB RAM).
- General Business / Operations: Lenovo ThinkPad X1 Carbon or MacBook Air (16GB RAM).

## 2. VPN Access
Corporate VPN (GlobalProtect) is required when accessing internal repositories, database clusters, or staging servers from outside an authorized Aegis facility.

## 3. Password and Security Standards
- Password Minimum Length: 14 characters combining upper, lower, numbers, and symbols.
- Rotation Policy: Passwords expire every 90 days.
- Multi-Factor Authentication: Mandatory Duo Mobile push or hardware FIDO2 key for all single sign-on logins.
""",
    # 2. HR HANDBOOK
    "hr_handbook/paid_time_off_policy.md": """# Paid Time Off (PTO) and Leave Policy

## 1. Annual Vacation Entitlement
All regular full-time employees receive paid vacation days based on their service tenure:
- First Year of Employment: 18 paid vacation days per calendar year (accrued at 1.5 days per month).
- 2 to 4 Years of Service: 22 paid vacation days per calendar year.
- 5+ Years of Service: 26 paid vacation days per calendar year.

## 2. Sick and Wellness Leave
Employees are granted 10 paid sick days annually upon hire. Sick leave exceeding 3 consecutive business days requires a physician's note submitted to the HR portal.

## 3. Parental Leave
- Primary Caregiver: 16 weeks of fully paid parental leave for birth or adoption.
- Secondary Caregiver: 6 weeks of fully paid parental leave.

## 4. Bereavement Leave
Employees are entitled to up to 5 consecutive paid days off for the death of an immediate family member.
""",
    "hr_handbook/benefits_overview.md": """# Comprehensive Employee Benefits Summary

## 1. Healthcare and Medical Insurance
Aegis provides comprehensive group medical, dental, and vision insurance coverage starting on the first day of active employment. The company covers 90% of employee premiums and 75% of eligible dependent premiums.

## 2. Retirement and Pension Plans
- US Employees: 401(k) program with 100% employer match up to the first 5% of eligible compensation.
- India Employees: Full statutory Provident Fund (PF) contribution matching 12% of basic wage plus voluntary Gratuity scheme.
- EU Employees: Statutory occupational pension scheme with employer contribution matching local market mandates.

## 3. Professional Development Stipend
Each full-time team member receives an annual learning allowance of $1,500 (or local equivalent) for certifications, technical conferences, textbooks, and approved coursework.
""",
    "hr_handbook/working_hours_remote_work.md": """# Hybrid Work and Office Guidelines

## 1. Standard Working Hours
Core business hours are 10:00 to 16:00 local site time. Flexible start and finish times are supported with manager alignment to accommodate cross-regional coordination.

## 2. Hybrid Schedule
Most engineering and corporate staff operate on a hybrid schedule:
- 3 days in office (Tuesday and Thursday designated as core collaboration days).
- Up to 2 days remote work per week.

## 3. Home Office Allowance
New hires receive a one-time ergonomic home setup stipend of $600 to purchase a monitor, desk chair, or keyboard accessories.
""",
    "hr_handbook/code_of_conduct.md": """# Employee Code of Conduct and Anti-Harassment Policy

## 1. Workplace Harassment Zero Tolerance
Aegis is committed to an equitable and safe work environment. Any form of harassment, discrimination, or intimidation based on race, gender, sexual orientation, disability, or religion will result in immediate disciplinary action up to termination.

## 2. Conflict of Interest
Employees must not engage in outside commercial activities or consulting that compete directly with Aegis Corporation products, software, or partner accounts without prior written authorization from the Chief Compliance Officer.

## 3. Whistleblower Protections
Reports of misconduct can be submitted anonymously through the 24/7 Ethics Hotline. Aegis strictly prohibits any retaliation against individuals raising good-faith concerns.
""",
    # 3. HR CONFIDENTIAL
    "hr_confidential/executive_compensation_bands.md": """# Executive Compensation and Salary Grade Structure (Confidential)

NOTICE: Highly confidential HR document. Restricted strictly to HR Leadership and Admin personnel.

## 1. Executive Tier Salary Bands (Base in USD)
- Band L8 (Director): $190,000 - $245,000 base + 25% target performance bonus.
- Band L9 (Senior Director): $250,000 - $315,000 base + 35% target performance bonus.
- Band L10 (Vice President): $325,000 - $420,000 base + 50% target performance bonus + LTIP equity allocation.
- Band E-Level (C-Suite): Determined individually by the Board of Directors Compensation Committee.

## 2. Equity and Restricted Stock Units (RSUs)
RSUs vest over a 4-year schedule with a 1-year cliff (25% at month 12, then 6.25% quarterly).
""",
    "hr_confidential/severance_and_retention_guidelines.md": """# Severance and Key Personnel Retention Rubric (Confidential)

## 1. Involuntary Separation Packages
For non-performance reductions in force (RIF):
- Base severance: 2 weeks of base pay per completed year of tenure (minimum 8 weeks, maximum 26 weeks).
- Continued healthcare coverage under COBRA subsidy for up to 3 months.
- Outplacement coaching services provided for 60 days.

## 2. Retention Grants
Critical technical leads and architect-level personnel are eligible for quarterly discretionary retention bonuses up to $30,000 upon VP-level sign-off.
""",
    "hr_confidential/performance_rating_quotas.md": """# Annual Performance Calibration Rubric (Confidential)

## 1. Calibration Distribution Targets
Aegis applies calibrated rating distributions across departments:
- Rating 5 (Exceptional - Top 10%): Exceeds all KPIs; eligible for 120-150% bonus multiplier.
- Rating 4 (Exceeds Expectations - 25%): Strong consistent performance; 100-115% bonus multiplier.
- Rating 3 (Meets Expectations - 50%): Fully achieves objectives; 90-100% bonus multiplier.
- Rating 2 (Needs Improvement - 12%): Placed on 60-day Performance Improvement Plan (PIP).
- Rating 1 (Unsatisfactory - 3%): Subject to immediate exit.
""",
    "hr_confidential/internal_investigations_protocol.md": """# Internal Investigations and Sensitive Grievance Protocol (Confidential)

## 1. Intake and Chain of Custody
All grievances involving executive leadership, fraud, or acute harassment must be logged into the secure HR Case Vault within 2 hours of receipt.

## 2. Interview Procedures
Interviews must be conducted by two accredited HR investigators. All recordings, transcripts, and witness notes are classified Level-A Confidential and exempt from standard document disclosure requests.
""",
    # 4. ENGINEERING DOCS
    "engineering_docs/api_gateway_architecture.md": """# Architecture: API Gateway and Microservices Topology

## 1. Architecture Overview
AegisQuery's API Gateway serves as the centralized ingress controller for all client requests. It terminates TLS, validates JWT tokens, performs rate limiting via token bucket algorithms, and injects request tracking IDs (`X-Request-ID`).

## 2. Routing and Latency SLAs
- Service-to-Service Communication: gRPC over HTTP/2.
- Gateway Latency Overhead: Target under 15ms at p99.
- Token Validation: Decentralized public-key caching with 5-minute TTL.
""",
    "engineering_docs/deployment_runbook.md": """# Production Deployment Runbook

## 1. Deployment Strategy
All production microservices deploy using Blue/Green deployments on Google Cloud Run and Kubernetes clusters.

## 2. Pre-Deployment Verification Checklist
1. All GitHub Actions CI checks green (linting, tests, security scan).
2. Database migration dry-run completed on staging replica.
3. Rollback trigger thresholds verified: error rate > 0.5% triggers automatic rollback.

## 3. Emergency Rollback Command
`gcloud run services update-traffic aegisquery-api --to-revisions=PREVIOUS_REVISION=100`
""",
    "engineering_docs/incident_management.md": """# Incident Response and Severity Classification

## 1. Severity Levels
- SEV-1 (Critical Outage): Core querying or database down for > 50% of users. Escalation time: < 10 minutes. 24/7 on-call bridge.
- SEV-2 (Major Degradation): High latency (> 8s) or partial failure of text-to-SQL engine. Escalation time: < 30 minutes.
- SEV-3 (Minor Defect): Edge case routing failure or non-critical admin portal issue. Handled during normal working hours.

## 2. Post-Mortem Requirements
Every SEV-1 and SEV-2 incident requires a published blameless post-mortem within 48 hours detailing root cause, timeline, and corrective actions.
""",
    "engineering_docs/database_migration_policy.md": """# Database Schema Evolution and Migration Standards

## 1. Backward Compatibility Rule
All database schema alterations must be backward-compatible with the immediately preceding application version.
- Adding columns: Must be nullable or have a default value.
- Renaming columns: Requires a multi-stage expand/contract migration pattern.
- Dropping tables: Must be deprecated across at least two release cycles.

## 2. Index Creation
All indexes on tables exceeding 100,000 rows must use `CONCURRENTLY` in PostgreSQL to prevent table locks.
""",
    # 5. COMPLIANCE
    "compliance/data_retention_policy.md": """# Enterprise Data Retention and Destruction Policy

## 1. Retention Schedules
- Financial Records and Expense Transactions: Retained for 7 years from transaction date.
- Employee Personnel Records: Retained for 5 years following separation of employment.
- Audit Logs: Immutable retention for 36 months in append-only storage.
- Ephemeral Vector Chunks: Re-indexed every 90 days; deleted immediately upon source file deletion.

## 2. Secure Destruction Standards
Data destruction must follow NIST SP 800-88 guidelines (cryptographic wipe or physical destruction).
""",
    "compliance/soc2_controls_overview.md": """# SOC 2 Type II Security Controls Architecture

## 1. Access Control (CC6.1)
Access to production environments is strictly role-based and governed by the principle of least privilege. All SSH and database administrative sessions require ephemeral Just-In-Time (JIT) access requests approved by two engineers.

## 2. Encryption Standards (CC6.6)
- In-Transit: TLS 1.3 mandatory across all public and inter-service communication.
- At-Rest: AES-256 encryption applied to all database tablespaces, backups, and vector embeddings.
""",
    "compliance/anti_bribery_and_corruption.md": """# Global Anti-Bribery and Corruption Compliance Policy

## 1. Policy Statement
Aegis Corporation prohibits all forms of bribery, extortion, and kickbacks in accordance with the US Foreign Corrupt Practices Act (FCPA) and UK Bribery Act 2010.

## 2. Gifts and Hospitality Limits
- Commercial Partners: Modest business meals under $100 per person are permitted. Gifts exceeding $50 require written approval from Legal.
- Government Officials: No gifts, meals, or tokens of value may be given to any public or government official without prior written authorization from the Chief Compliance Officer.
""",
    "compliance/gdpr_and_privacy_standards.md": """# GDPR, CCPA, and Regional Data Privacy Standards

## 1. Personal Data Handling
Under no circumstances may raw Personally Identifiable Information (PII) including Social Security Numbers, National Tax IDs, personal phone numbers, or credit card details be ingested into unencrypted vector stores or language model prompts.

## 2. Data Masking Mandatory Rule
All personal data entering the AegisQuery pipeline must pass through algorithmic PII masking (regex and Named Entity Recognition) before logging or context synthesis.

## 3. Right to Erasure (Article 17)
Upon receipt of a verified Data Subject Access Request (DSAR), user records must be scrubbed from relational databases and document vector indexes within 30 calendar days.
""",
}


def main():
    base_dir = os.path.join(os.path.dirname(__file__), "sample_docs")
    created_count = 0

    for relative_path, content in DOCUMENTS.items():
        full_path = os.path.join(base_dir, relative_path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(content.strip() + "\n")
        created_count += 1
        print(f"[+] Created: {relative_path}")

    print(
        f"\n[OK] Successfully generated {created_count} synthetic documents across 5 collections."
    )


if __name__ == "__main__":
    main()
