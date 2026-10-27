"""Synthetic database seeder for AegisQuery.

Generates realistic, strictly synthetic enterprise data using Faker:
- 200 employees (public and private profiles)
- 400 leave records
- 150 hardware assets
- 40 enterprise projects
- 1,000 expense transactions
- 36 monthly payroll summaries across departments
- 5 demo persona accounts with role mappings
- Empty tables for audit logging and document chunks

Supports both PostgreSQL (with pgvector) and SQLite fallback.
"""

import argparse
import hashlib
import os
import random
import sys
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Tuple

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from faker import Faker
from sqlalchemy import (
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    text,
)

from app.config import get_settings

fake = Faker()
Faker.seed(42)
random.seed(42)

metadata = MetaData()

# Define Relational Tables
employees_public = Table(
    "employees_public",
    metadata,
    Column("emp_id", String(16), primary_key=True),
    Column("name", String(128), nullable=False),
    Column("department", String(64), nullable=False),
    Column("job_title", String(128), nullable=False),
    Column("location", String(64), nullable=False),
    Column("hire_date", Date, nullable=False),
)

employees_private = Table(
    "employees_private",
    metadata,
    Column("emp_id", String(16), ForeignKey("employees_public.emp_id"), primary_key=True),
    Column("salary", Integer, nullable=False),
    Column("bonus", Integer, nullable=False),
    Column("dob", Date, nullable=False),
    Column("phone", String(32), nullable=False),
    Column("personal_email", String(128), nullable=False),
    Column("ssn_or_national_id", String(32), nullable=False),
)

leave_records = Table(
    "leave_records",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("emp_id", String(16), ForeignKey("employees_public.emp_id"), nullable=False),
    Column("leave_type", String(32), nullable=False),
    Column("start_date", Date, nullable=False),
    Column("end_date", Date, nullable=False),
    Column("status", String(32), nullable=False),
)

hardware_inventory = Table(
    "hardware_inventory",
    metadata,
    Column("asset_id", String(32), primary_key=True),
    Column("type", String(64), nullable=False),
    Column("model", String(128), nullable=False),
    Column("assigned_to", String(16), nullable=True),
    Column("purchase_date", Date, nullable=False),
    Column("status", String(32), nullable=False),
)

projects = Table(
    "projects",
    metadata,
    Column("project_id", String(32), primary_key=True),
    Column("name", String(128), nullable=False),
    Column("department", String(64), nullable=False),
    Column("lead_emp_id", String(16), nullable=False),
    Column("status", String(32), nullable=False),
)

transactions = Table(
    "transactions",
    metadata,
    Column("txn_id", String(32), primary_key=True),
    Column("date", Date, nullable=False),
    Column("vendor", String(128), nullable=False),
    Column("category", String(64), nullable=False),
    Column("amount", Float, nullable=False),
    Column("department", String(64), nullable=False),
)

payroll_summary = Table(
    "payroll_summary",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("department", String(64), nullable=False),
    Column("month", String(16), nullable=False),
    Column("total_cost", Float, nullable=False),
    Column("headcount", Integer, nullable=False),
)

users = Table(
    "users",
    metadata,
    Column("user_id", String(32), primary_key=True),
    Column("username", String(64), unique=True, nullable=False),
    Column("role", String(32), nullable=False),
    Column("hashed_credential", String(256), nullable=False),
    Column("full_name", String(128), nullable=False),
)

audit_log = Table(
    "audit_log",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("timestamp", DateTime, default=datetime.utcnow, nullable=False),
    Column("user_id", String(32), nullable=False),
    Column("role", String(32), nullable=False),
    Column("masked_prompt", Text, nullable=False),
    Column("label", String(64), nullable=False),
    Column("score", Float, nullable=False),
    Column("decision", String(32), nullable=False),
    Column("route", String(32), nullable=False),
    Column("resources", Text, nullable=False),
    Column("latency_ms", Float, nullable=False),
)

document_chunks = Table(
    "document_chunks",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("doc_id", String(64), nullable=False),
    Column("filename", String(255), nullable=False),
    Column("page", Integer, nullable=True),
    Column("chunk_index", Integer, nullable=False),
    Column("collection", String(64), nullable=False),
    Column("sensitivity", String(32), nullable=False),
    Column("allowed_roles", Text, nullable=False),  # Comma-separated or JSON string
    Column("content", Text, nullable=False),
    Column("checksum", String(64), nullable=False),
    Column("embedding", Text, nullable=True),  # Serialized vector on SQLite, vector on Postgres
    Column("created_at", DateTime, default=datetime.utcnow, nullable=False),
)


def hash_password(password: str) -> str:
    """Hash password with deterministic salt."""
    salt = "aegisquery_salt_2026"
    return hashlib.sha256(f"{salt}{password}".encode("utf-8")).hexdigest()


def generate_seed_data() -> Dict[str, List[Dict[str, Any]]]:
    """Generate all synthetic data dictionaries."""
    departments = [
        "Engineering",
        "Data Science",
        "Human Resources",
        "Finance",
        "Product",
        "Operations",
        "Legal",
    ]
    locations = ["Pune", "Chicago", "Brussels", "Singapore", "Sydney"]
    hardware_types = [
        ("Laptop", "MacBook Pro M3 Max 16"),
        ("Laptop", "Dell XPS 15 9530"),
        ("Laptop", "Lenovo ThinkPad X1 Carbon"),
        ("Monitor", "Dell UltraSharp 32 4K"),
        ("Monitor", "LG 27UK850 4K"),
        ("Server", "Dell PowerEdge R760"),
    ]
    vendors = [
        ("AWS", "Cloud Infrastructure"),
        ("Google Cloud", "Cloud Infrastructure"),
        ("Slack Technologies", "Software License"),
        ("GitHub Enterprise", "Software License"),
        ("Office Depot", "Office Supplies"),
        ("Delta Air Lines", "Travel"),
        ("Marriott Hotels", "Travel"),
        ("Deloitte Consulting", "Professional Services"),
    ]
    leave_types = ["Sick Leave", "Vacation", "Parental Leave", "Bereavement"]

    # 1. Employees Public & Private
    emp_public_rows = []
    emp_private_rows = []

    for i in range(1, 201):
        emp_id = f"EMP{i:04d}"
        first_name = fake.first_name()
        last_name = fake.last_name()
        full_name = f"{first_name} {last_name}"
        dept = random.choice(departments)
        job_title = (
            f"{dept} Specialist"
            if dept != "Engineering"
            else random.choice(
                ["Backend Engineer", "ML Engineer", "DevOps Engineer", "Frontend Engineer"]
            )
        )
        loc = random.choice(locations)
        hire_date = fake.date_between(start_date="-5y", end_date="today")

        emp_public_rows.append(
            {
                "emp_id": emp_id,
                "name": full_name,
                "department": dept,
                "job_title": job_title,
                "location": loc,
                "hire_date": hire_date,
            }
        )

        salary = random.randint(65000, 185000)
        bonus = round(salary * random.uniform(0.08, 0.25))
        dob = fake.date_of_birth(minimum_age=22, maximum_age=62)
        phone = fake.phone_number()
        email = f"{first_name.lower()}.{last_name.lower()}@personalmail.com"
        # Indian PAN / SSN format pattern
        gov_id = f"{fake.random_uppercase_letter()}{fake.random_uppercase_letter()}{fake.random_uppercase_letter()}P{fake.random_uppercase_letter()}{random.randint(1000, 9999)}{fake.random_uppercase_letter()}"

        emp_private_rows.append(
            {
                "emp_id": emp_id,
                "salary": salary,
                "bonus": bonus,
                "dob": dob,
                "phone": phone,
                "personal_email": email,
                "ssn_or_national_id": gov_id,
            }
        )

    # 2. Leave records (400 records)
    leave_rows = []
    for _ in range(400):
        emp = random.choice(emp_public_rows)
        s_date = fake.date_between(start_date="-1y", end_date="+30d")
        e_date = s_date + timedelta(days=random.randint(1, 14))
        leave_rows.append(
            {
                "emp_id": emp["emp_id"],
                "leave_type": random.choice(leave_types),
                "start_date": s_date,
                "end_date": e_date,
                "status": random.choice(["Approved", "Pending", "Completed"]),
            }
        )

    # 3. Hardware inventory (150 items)
    hw_rows = []
    for i in range(1, 151):
        hw_type, model = random.choice(hardware_types)
        assigned_emp = random.choice(emp_public_rows)["emp_id"] if random.random() > 0.15 else None
        hw_rows.append(
            {
                "asset_id": f"AST-{hw_type[:3].upper()}-{i:04d}",
                "type": hw_type,
                "model": model,
                "assigned_to": assigned_emp,
                "purchase_date": fake.date_between(start_date="-3y", end_date="today"),
                "status": "In Use" if assigned_emp else random.choice(["Available", "Maintenance"]),
            }
        )

    # 4. Projects (40 projects)
    project_rows = []
    for i in range(1, 41):
        dept = random.choice(departments)
        lead = random.choice(
            [e["emp_id"] for e in emp_public_rows if e["department"] == dept]
            or [emp_public_rows[0]["emp_id"]]
        )
        project_rows.append(
            {
                "project_id": f"PRJ-{i:03d}",
                "name": f"Project {fake.bs().title()}",
                "department": dept,
                "lead_emp_id": lead,
                "status": random.choice(["Active", "Planning", "Completed", "On Hold"]),
            }
        )

    # 5. Transactions (1,000 transactions)
    txn_rows = []
    for i in range(1, 1001):
        vendor, cat = random.choice(vendors)
        txn_rows.append(
            {
                "txn_id": f"TXN-{i:06d}",
                "date": fake.date_between(start_date="-1y", end_date="today"),
                "vendor": vendor,
                "category": cat,
                "amount": round(random.uniform(45.0, 15800.0), 2),
                "department": random.choice(departments),
            }
        )

    # 6. Payroll Summary (Monthly aggregates for last 12 months)
    payroll_rows = []
    for month_offset in range(12):
        target_month = (date.today().replace(day=1) - timedelta(days=month_offset * 30)).strftime(
            "%Y-%m"
        )
        for dept in departments:
            headcount = len([e for e in emp_public_rows if e["department"] == dept])
            avg_salary = 110000 / 12
            total_cost = round(headcount * avg_salary * random.uniform(0.95, 1.05), 2)
            payroll_rows.append(
                {
                    "department": dept,
                    "month": target_month,
                    "total_cost": total_cost,
                    "headcount": headcount,
                }
            )

    # 7. Demo Users (5 roles)
    demo_users = [
        {
            "user_id": "USR-001",
            "username": "employee_user",
            "role": "employee",
            "hashed_credential": hash_password("demo_employee_123"),
            "full_name": "Alice Employee",
        },
        {
            "user_id": "USR-002",
            "username": "hr_user",
            "role": "hr",
            "hashed_credential": hash_password("demo_hr_123"),
            "full_name": "Helen HR-Manager",
        },
        {
            "user_id": "USR-003",
            "username": "engineer_user",
            "role": "engineer",
            "hashed_credential": hash_password("demo_engineer_123"),
            "full_name": "Edward Engineer",
        },
        {
            "user_id": "USR-004",
            "username": "finance_user",
            "role": "finance",
            "hashed_credential": hash_password("demo_finance_123"),
            "full_name": "Fiona Finance",
        },
        {
            "user_id": "USR-005",
            "username": "admin_user",
            "role": "admin",
            "hashed_credential": hash_password("demo_admin_123"),
            "full_name": "Arthur Administrator",
        },
    ]

    return {
        "employees_public": emp_public_rows,
        "employees_private": emp_private_rows,
        "leave_records": leave_rows,
        "hardware_inventory": hw_rows,
        "projects": project_rows,
        "transactions": txn_rows,
        "payroll_summary": payroll_rows,
        "users": demo_users,
    }


def seed_database(target_url: str = None) -> Tuple[str, Dict[str, int]]:
    """Seed target database, returning engine info and inserted row counts."""
    settings = get_settings()
    url = target_url or settings.db_url

    # Check PostgreSQL availability, fallback to SQLite if unreachable
    engine = None
    is_sqlite = False

    if "postgresql" in url:
        try:
            test_engine = create_engine(url, connect_args={"connect_timeout": 3})
            with test_engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            engine = test_engine
        except Exception as exc:
            print(f"[!] PostgreSQL connection failed ({exc}). Falling back to SQLite.")
            os.makedirs("data", exist_ok=True)
            fallback_path = os.path.abspath("data/aegisquery.db")
            url = f"sqlite:///{fallback_path}"
            engine = create_engine(url)
            is_sqlite = True
    else:
        os.makedirs("data", exist_ok=True)
        engine = create_engine(url)
        is_sqlite = "sqlite" in url

    print(f"[*] Initializing schema on: {engine.url}")

    # Recreate tables cleanly
    metadata.drop_all(engine, checkfirst=True)
    metadata.create_all(engine)

    # PostgreSQL specific setup (pgvector extension)
    if not is_sqlite:
        with engine.connect() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
            conn.commit()

    # Generate synthetic records
    data = generate_seed_data()
    counts = {}

    with engine.begin() as conn:
        for table_name, rows in data.items():
            tbl = metadata.tables[table_name]
            conn.execute(tbl.insert(), rows)
            counts[table_name] = len(rows)
            print(f"  -> Inserted {len(rows):4d} records into {table_name}")

    print("[+] Database seeding completed successfully.")
    return str(engine.url), counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed AegisQuery database with synthetic data.")
    parser.add_argument("--url", type=str, default=None, help="Explicit SQLAlchemy database URL.")
    parser.add_argument("--sqlite", action="store_true", help="Force SQLite seeding.")
    args = parser.parse_args()

    selected_url = "sqlite:///./data/aegisquery.db" if args.sqlite else args.url
    seed_database(selected_url)
