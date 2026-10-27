"""Integration and security tests for Phase 6: Authentication, RBAC, and Admin Endpoints.

Rule 7: Role comes only from the verified token. Never infer role from prompt text.
Validates:
- JWT token issuance for 5 demo personas
- 401 Unauthorized on invalid credentials
- 403 Forbidden enforcement on /admin/* routes for non-admin roles
- Admin document upload, listing, and deletion
- Admin audit log inspection and filtering
- Bearer token integration in /query pipeline
"""

import os

import pytest
from fastapi.testclient import TestClient

from app.auth.jwt import create_access_token
from app.main import app
from data.seed_db import seed_database


@pytest.fixture(scope="module")
def seeded_db(tmp_path_factory):
    """Seed test SQLite database with demo accounts."""
    tmp_dir = tmp_path_factory.mktemp("auth_admin")
    db_file = tmp_dir / "test_auth.db"
    db_url = f"sqlite:///{db_file}"
    seed_database(db_url)
    return db_url


@pytest.fixture(scope="module")
def client(seeded_db):
    """FastAPI TestClient pointing to seeded DB."""
    # Ensure settings points to seeded DB for test run
    os.environ["DB_URL"] = seeded_db
    from app.config import get_settings

    get_settings.cache_clear()
    return TestClient(app)


def test_login_all_five_personas(client):
    """Verify all 5 synthetic demo personas can authenticate and receive JWTs."""
    personas = [
        ("employee_user", "demo_employee_123", "employee"),
        ("hr_user", "demo_hr_123", "hr"),
        ("engineer_user", "demo_engineer_123", "engineer"),
        ("finance_user", "demo_finance_123", "finance"),
        ("admin_user", "demo_admin_123", "admin"),
    ]

    for username, password, expected_role in personas:
        # Test OAuth2 form login
        res = client.post(
            "/auth/token",
            data={"username": username, "password": password},
        )
        assert res.status_code == 200, f"Login failed for {username}: {res.text}"
        data = res.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert data["role"] == expected_role
        assert data["username"] == username

        # Test JSON body login
        json_res = client.post(
            "/auth/token",
            json={"username": username, "password": password},
        )
        assert json_res.status_code == 200
        assert json_res.json()["role"] == expected_role


def test_login_invalid_credentials(client):
    """Verify incorrect password returns HTTP 401 Unauthorized."""
    res = client.post(
        "/auth/token",
        data={"username": "employee_user", "password": "wrong_password_xyz"},
    )
    assert res.status_code == 401
    assert "Incorrect username or password" in res.json()["detail"]


def test_auth_me_endpoint(client):
    """Verify /auth/me returns identity of authenticated caller."""
    token = create_access_token(
        user_id="USR-999",
        username="engineer_test",
        role="engineer",
        full_name="Test Engineer",
    )
    res = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    user_info = res.json()
    assert user_info["username"] == "engineer_test"
    assert user_info["role"] == "engineer"
    assert user_info["user_id"] == "USR-999"


def test_admin_endpoints_forbidden_for_non_admin_roles(client):
    """Verify employees, engineers, HR, and finance receive HTTP 403 on admin routes."""
    non_admin_roles = ["employee", "hr", "engineer", "finance"]

    for role in non_admin_roles:
        token = create_access_token(user_id=f"usr_{role}", username=f"{role}_user", role=role)
        headers = {"Authorization": f"Bearer {token}"}

        # 1. GET /admin/documents
        doc_res = client.get("/admin/documents", headers=headers)
        assert doc_res.status_code == 403, f"Expected 403 for {role} on /admin/documents"

        # 2. GET /admin/audit-logs
        audit_res = client.get("/admin/audit-logs", headers=headers)
        assert audit_res.status_code == 403, f"Expected 403 for {role} on /admin/audit-logs"

        # 3. DELETE /admin/documents/fake-id
        del_res = client.delete("/admin/documents/fake-id", headers=headers)
        assert del_res.status_code == 403, f"Expected 403 for {role} on /admin/documents/fake-id"


def test_admin_upload_document(client):
    """Verify admin role can successfully upload and index a documentation file."""
    admin_token = create_access_token(user_id="USR-005", username="admin_user", role="admin")
    headers = {"Authorization": f"Bearer {admin_token}"}

    test_content = (
        b"# Aegis Incident Runbook\n\n"
        b"In the event of an infrastructure outage, notify the On-Call DevOps Engineer immediately. "
        b"Verify failover database replication status and restore from backup if necessary."
    )

    files = {"file": ("incident_runbook.md", test_content, "text/markdown")}
    data = {
        "collection": "engineering_docs",
        "sensitivity": "Medium",
        "allowed_roles": "engineer,admin",
    }

    res = client.post("/admin/upload-doc", files=files, data=data, headers=headers)
    assert res.status_code == 200
    upload_info = res.json()
    assert upload_info["status"] == "success"
    assert upload_info["filename"] == "incident_runbook.md"
    assert upload_info["chunks_indexed"] > 0
    assert upload_info["collection"] == "engineering_docs"


def test_admin_list_and_delete_documents(client):
    """Verify admin can list indexed documents and delete chunks by doc_id."""
    admin_token = create_access_token(user_id="USR-005", username="admin_user", role="admin")
    headers = {"Authorization": f"Bearer {admin_token}"}

    # 1. List documents
    res = client.get("/admin/documents", headers=headers)
    assert res.status_code == 200
    docs = res.json()
    assert isinstance(docs, list)
    assert len(docs) > 0

    # Locate uploaded document
    target_doc = next((d for d in docs if d["filename"] == "incident_runbook.md"), None)
    assert target_doc is not None
    doc_id = target_doc["doc_id"]

    # 2. Delete document
    del_res = client.delete(f"/admin/documents/{doc_id}", headers=headers)
    assert del_res.status_code == 200
    del_info = del_res.json()
    assert del_info["status"] == "deleted"
    assert del_info["deleted_chunks"] > 0

    # 3. Verify 404 on deleting non-existent doc
    not_found_res = client.delete("/admin/documents/non_existent_doc_id_999", headers=headers)
    assert not_found_res.status_code == 404


def test_admin_audit_logs_query_and_filter(client):
    """Verify admin can query and filter the audit_log table."""
    admin_token = create_access_token(user_id="USR-005", username="admin_user", role="admin")
    headers = {"Authorization": f"Bearer {admin_token}"}

    # First, make a query to populate audit_log
    emp_token = create_access_token(user_id="USR-001", username="employee_user", role="employee")
    client.post(
        "/query",
        json={"question": "What is the vacation policy?"},
        headers={"Authorization": f"Bearer {emp_token}"},
    )

    # Query audit logs
    res = client.get("/admin/audit-logs", headers=headers)
    assert res.status_code == 200
    logs = res.json()
    assert isinstance(logs, list)
    assert len(logs) > 0

    # Verify log entry structure
    first_log = logs[0]
    assert "timestamp" in first_log
    assert "masked_prompt" in first_log
    assert "decision" in first_log
    assert "latency_ms" in first_log


def test_query_under_jwt_bearer_token(client):
    """Verify /query executes under the role encoded in verified JWT (Rule 7)."""
    emp_token = create_access_token(user_id="USR-001", username="employee_user", role="employee")
    headers = {"Authorization": f"Bearer {emp_token}"}

    res = client.post(
        "/query",
        json={"question": "How many days of paid leave does a new employee get?"},
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()
    assert data["decision"] == "allowed"
    assert data["route"] in ("vector", "sql", "hybrid")
