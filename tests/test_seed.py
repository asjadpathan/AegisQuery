"""Unit and integrity tests for synthetic database and documentation seeding."""

import os

import yaml
from sqlalchemy import create_engine, text

from data.seed_db import seed_database


def test_seed_database_execution_and_row_counts(tmp_path):
    """Verify that seed_database populates all required relational tables with correct counts."""
    db_file = tmp_path / "test_aegis.db"
    db_url = f"sqlite:///{db_file}"

    url, counts = seed_database(db_url)

    assert counts["employees_public"] == 200
    assert counts["employees_private"] == 200
    assert counts["leave_records"] == 400
    assert counts["hardware_inventory"] == 150
    assert counts["projects"] == 40
    assert counts["transactions"] == 1000
    assert counts["payroll_summary"] == 84
    assert counts["users"] == 5

    # Verify database queries and relational integrity
    engine = create_engine(url)
    with engine.connect() as conn:
        # Check foreign key link between public and private records
        emp_match_count = conn.execute(
            text(
                "SELECT COUNT(*) FROM employees_public p "
                "JOIN employees_private pr ON p.emp_id = pr.emp_id"
            )
        ).scalar()
        assert emp_match_count == 200

        # Check users and role coverage
        roles_in_db = set(row[0] for row in conn.execute(text("SELECT role FROM users")).fetchall())
        assert roles_in_db == {"employee", "hr", "engineer", "finance", "admin"}


def test_policies_yaml_structure():
    """Verify config/policies.yaml defines all required roles and permissions."""
    policy_path = os.path.join(os.path.dirname(__file__), "..", "config", "policies.yaml")
    assert os.path.exists(policy_path), "config/policies.yaml must exist"

    with open(policy_path, "r", encoding="utf-8") as f:
        policies = yaml.safe_load(f)

    assert "roles" in policies
    roles = policies["roles"]
    expected_roles = {"employee", "hr", "engineer", "finance", "admin"}
    assert set(roles.keys()) == expected_roles

    # Check employee role restrictions
    assert "employees_public" in roles["employee"]["tables"]
    assert "employees_private" not in roles["employee"]["tables"]
    assert "salary" in roles["employee"]["denied_columns"]

    # Check HR role permissions
    assert "employees_private" in roles["hr"]["tables"]
    assert "hr_confidential" in roles["hr"]["collections"]

    # Check admin has full read access
    assert roles["admin"]["tables"] == ["all"]
    assert roles["admin"]["collections"] == ["all"]


def test_sample_docs_existence_and_collections():
    """Verify all 20 sample documents are created across the 5 required collections."""
    base_docs_dir = os.path.join(os.path.dirname(__file__), "..", "data", "sample_docs")
    assert os.path.exists(base_docs_dir), "data/sample_docs must exist"

    expected_collections = {
        "public_wiki": 4,
        "hr_handbook": 4,
        "hr_confidential": 4,
        "engineering_docs": 4,
        "compliance": 4,
    }

    total_files = 0
    for collection, expected_count in expected_collections.items():
        col_dir = os.path.join(base_docs_dir, collection)
        assert os.path.exists(col_dir), f"Collection folder {collection} must exist"

        md_files = [f for f in os.listdir(col_dir) if f.endswith(".md")]
        assert (
            len(md_files) >= expected_count
        ), f"Expected at least {expected_count} docs in {collection}, found {len(md_files)}"
        total_files += len(md_files)

        # Verify each document has content and starts with a Markdown title
        for doc in md_files:
            file_path = os.path.join(col_dir, doc)
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read().strip()
                assert len(content) > 100, f"File {doc} is too short"
                assert content.startswith("# "), f"File {doc} does not start with '# '"

    assert total_files == 20
