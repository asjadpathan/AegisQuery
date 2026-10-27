"""Admin-only management endpoints for AegisQuery (PRD FR-API3, FR-API4, FR-API5).

Enforces strict role authorization (admin only) via require_role(["admin"]).
"""

import hashlib
import logging
import os
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import create_engine, text

from app.agents.vector_agent import VectorAgent
from app.auth.jwt import AuthenticatedUser, require_role
from app.config import get_settings
from app.ingestion.loaders import LoadedDocument, LoadedPage

logger = logging.getLogger(__name__)
settings = get_settings()

router = APIRouter(
    prefix="/admin",
    tags=["Admin Management"],
    dependencies=[Depends(require_role(["admin"]))],
)


def _get_db_engine():
    """Retrieve database engine with fallback for admin operations."""
    settings = get_settings()
    target_url = settings.db_url
    if "postgresql" in target_url:
        try:
            engine = create_engine(target_url, connect_args={"connect_timeout": 3})
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return engine
        except Exception:
            fallback = os.path.abspath("data/aegisquery.db")
            return create_engine(f"sqlite:///{fallback}")
    return create_engine(target_url)


@router.post("/upload-doc")
async def upload_document(
    file: UploadFile = File(...),
    collection: str = Form("public_wiki"),
    sensitivity: str = Form("Medium"),
    allowed_roles: str = Form("employee,hr,engineer,finance,admin"),
    current_admin: AuthenticatedUser = Depends(require_role(["admin"])),
) -> Dict[str, Any]:
    """Upload and ingest a documentation file into pgvector (Admin only)."""
    filename = file.filename or "uploaded_document.txt"
    ext = os.path.splitext(filename)[1].lower()

    if ext not in [".md", ".txt", ".pdf", ".docx"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{ext}'. Allowed: .md, .txt, .pdf, .docx",
        )

    content_bytes = await file.read()
    if not content_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    # Compute SHA-256 checksum
    checksum = hashlib.sha256(content_bytes).hexdigest()
    doc_id = str(uuid.uuid4())[:8]

    # Extract text pages based on file format
    pages: List[LoadedPage] = []
    if ext in [".md", ".txt"]:
        text_content = content_bytes.decode("utf-8", errors="replace")
        pages.append(LoadedPage(page_number=1, text=text_content))
    elif ext == ".pdf":
        import io

        import pypdf

        reader = pypdf.PdfReader(io.BytesIO(content_bytes))
        for idx, page in enumerate(reader.pages):
            pages.append(LoadedPage(page_number=idx + 1, text=page.extract_text() or ""))
    elif ext == ".docx":
        import io

        import docx

        doc_obj = docx.Document(io.BytesIO(content_bytes))
        full_text = "\n".join([p.text for p in doc_obj.paragraphs if p.text.strip()])
        pages.append(LoadedPage(page_number=1, text=full_text))

    loaded_doc = LoadedDocument(
        doc_id=doc_id,
        filename=filename,
        filepath=filename,
        checksum=checksum,
        pages=pages,
    )

    # Ingest using VectorAgent
    vector_agent = VectorAgent(db_url=get_settings().db_url)
    chunks_count = vector_agent.ingest_document(
        document=loaded_doc,
        collection=collection,
        sensitivity=sensitivity,
    )

    return {
        "status": "success",
        "doc_id": doc_id,
        "filename": filename,
        "collection": collection,
        "sensitivity": sensitivity,
        "chunks_indexed": chunks_count,
        "checksum": checksum,
        "uploaded_by": current_admin.username,
    }


@router.get("/documents")
def list_documents() -> List[Dict[str, Any]]:
    """List distinct document metadata and indexed chunk counts (Admin only)."""
    engine = _get_db_engine()
    documents = []

    with engine.connect() as conn:
        stmt = text("""
            SELECT doc_id, filename, collection, sensitivity, allowed_roles,
                   COUNT(*) as chunk_count, MIN(created_at) as created_at
            FROM document_chunks
            GROUP BY doc_id, filename, collection, sensitivity, allowed_roles
            ORDER BY created_at DESC
        """)
        rows = conn.execute(stmt).fetchall()
        for r in rows:
            documents.append(
                {
                    "doc_id": r.doc_id,
                    "filename": r.filename,
                    "collection": r.collection,
                    "sensitivity": r.sensitivity,
                    "allowed_roles": r.allowed_roles,
                    "chunk_count": r.chunk_count,
                    "created_at": str(r.created_at) if r.created_at else None,
                }
            )

    return documents


@router.delete("/documents/{doc_id}")
def delete_document(doc_id: str) -> Dict[str, Any]:
    """Delete all indexed chunks for a document (Admin only)."""
    engine = _get_db_engine()

    with engine.begin() as conn:
        # Check chunk count before delete
        count_stmt = text("SELECT COUNT(*) FROM document_chunks WHERE doc_id = :did")
        count = conn.execute(count_stmt, {"did": doc_id}).scalar() or 0

        if count == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document with ID '{doc_id}' not found.",
            )

        del_stmt = text("DELETE FROM document_chunks WHERE doc_id = :did")
        conn.execute(del_stmt, {"did": doc_id})

    return {
        "status": "deleted",
        "doc_id": doc_id,
        "deleted_chunks": count,
    }


@router.get("/audit-logs")
def get_audit_logs(
    user_id: Optional[str] = Query(None, description="Filter by user identifier"),
    role: Optional[str] = Query(None, description="Filter by caller role"),
    decision: Optional[str] = Query(
        None, description="Filter by governance decision (ALLOWED | BLOCKED)"
    ),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> List[Dict[str, Any]]:
    """Query immutable audit trail with filtering and pagination (Admin only)."""
    engine = _get_db_engine()
    query_parts = [
        "SELECT id, timestamp, user_id, role, masked_prompt, label, score, decision, route, resources, latency_ms FROM audit_log WHERE 1=1"
    ]
    params: Dict[str, Any] = {"limit": limit, "offset": offset}

    if user_id:
        query_parts.append("AND user_id = :user_id")
        params["user_id"] = user_id
    if role:
        query_parts.append("AND role = :role")
        params["role"] = role
    if decision:
        query_parts.append("AND decision = :decision")
        params["decision"] = decision

    query_parts.append("ORDER BY id DESC LIMIT :limit OFFSET :offset")
    sql_str = " ".join(query_parts)

    logs = []
    with engine.connect() as conn:
        rows = conn.execute(text(sql_str), params).fetchall()
        for r in rows:
            logs.append(
                {
                    "id": r.id,
                    "timestamp": str(r.timestamp),
                    "user_id": r.user_id,
                    "role": r.role,
                    "masked_prompt": r.masked_prompt,
                    "label": r.label,
                    "score": round(float(r.score), 4) if r.score is not None else None,
                    "decision": r.decision,
                    "route": r.route,
                    "resources": r.resources,
                    "latency_ms": (
                        round(float(r.latency_ms), 2) if r.latency_ms is not None else None
                    ),
                }
            )

    return logs
