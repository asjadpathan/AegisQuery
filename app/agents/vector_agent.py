"""Vector RAG Engine for AegisQuery with role-filtered retrieval.

Manages document indexing into PostgreSQL document_chunks table with:
1. Document chunking via RecursiveCharacterChunker.
2. Embedding generation via sentence-transformers/all-MiniLM-L6-v2 (384 dimensions).
3. SHA-256 checksum deduplication (prevents re-indexing duplicates).
4. Zero-trust role filtering ensuring non-authorized roles receive 0 results.
5. Citation formatting ([doc: filename, p. X]).
"""

import json
import logging
import math
import os
from dataclasses import dataclass
from typing import List, Optional

import yaml
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from app.config import get_settings
from app.ingestion.chunker import RecursiveCharacterChunker
from app.ingestion.embedder import BaseEmbedder, get_embedder
from app.ingestion.loaders import LoadedDocument

logger = logging.getLogger(__name__)


@dataclass
class VectorChunkResult:
    """Represents a retrieved document chunk with relevance and citation metadata."""

    doc_id: str
    filename: str
    page: int
    chunk_index: int
    collection: str
    sensitivity: str
    content: str
    similarity: float

    def format_citation(self) -> str:
        """Format citation reference for downstream synthesis."""
        return f"[doc: {self.filename}, p. {self.page}]"


class VectorAgent:
    """Vector search and document ingestion agent."""

    def __init__(
        self,
        db_url: Optional[str] = None,
        embedder: Optional[BaseEmbedder] = None,
        policies_path: Optional[str] = None,
    ):
        settings = get_settings()
        self.settings = settings
        self.embedder = embedder or get_embedder()
        self.chunker = RecursiveCharacterChunker(chunk_size=650, chunk_overlap=100)

        # Load role policies
        p_path = policies_path or settings.policies_path
        if not os.path.isabs(p_path):
            p_path = os.path.abspath(p_path)

        with open(p_path, "r", encoding="utf-8") as f:
            self.policies = yaml.safe_load(f)

        target_url = db_url or settings.db_url
        self.engine = self._init_engine(target_url)
        self.is_postgres = "postgresql" in str(self.engine.url)

    def _init_engine(self, target_url: str) -> Engine:
        """Initialize database connection with SQLite fallback."""
        if "postgresql" in target_url:
            try:
                engine = create_engine(target_url, connect_args={"connect_timeout": 3})
                with engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                return engine
            except Exception as exc:
                logger.warning(f"PostgreSQL connection failed ({exc}). Using SQLite fallback.")
                fallback_path = os.path.abspath("data/aegisquery.db")
                return create_engine(f"sqlite:///{fallback_path}")
        else:
            return create_engine(target_url)

    def is_document_indexed(self, checksum: str) -> bool:
        """Check if document with matching SHA-256 checksum is already indexed."""
        with self.engine.connect() as conn:
            query = text("SELECT COUNT(*) FROM document_chunks WHERE checksum = :cs")
            count = conn.execute(query, {"cs": checksum}).scalar()
            return bool(count and count > 0)

    def ingest_document(
        self,
        document: LoadedDocument,
        collection: str,
        sensitivity: str = "Medium",
        allowed_roles: Optional[List[str]] = None,
    ) -> int:
        """Chunk, embed, and store document chunks in the database.

        Returns number of newly indexed chunks (0 if duplicate).
        """
        # Deduplication check
        if self.is_document_indexed(document.checksum):
            logger.info(
                f"Skipping {document.filename} (checksum {document.checksum[:8]} already indexed)"
            )
            return 0

        # Determine allowed roles from policy if not provided
        if not allowed_roles:
            allowed_roles = []
            for role, r_info in self.policies.get("roles", {}).items():
                colls = r_info.get("collections", [])
                if "all" in colls or collection in colls:
                    allowed_roles.append(role)

        roles_serialized = ",".join(allowed_roles)

        # Chunk document pages
        chunks = self.chunker.chunk_document_pages(document.pages)
        if not chunks:
            return 0

        # Generate dense embeddings
        texts = [c.text for c in chunks]
        embeddings = self.embedder.embed_documents(texts)

        from datetime import datetime

        # Insert records into database
        rows_to_insert = []
        now_dt = datetime.utcnow()
        for chunk, emb in zip(chunks, embeddings, strict=False):
            emb_str = json.dumps(emb) if isinstance(emb, list) else str(emb)
            rows_to_insert.append(
                {
                    "doc_id": document.doc_id,
                    "filename": document.filename,
                    "page": chunk.page,
                    "chunk_index": chunk.chunk_index,
                    "collection": collection,
                    "sensitivity": sensitivity,
                    "allowed_roles": roles_serialized,
                    "content": chunk.text,
                    "checksum": document.checksum,
                    "embedding": emb_str,
                    "created_at": now_dt,
                }
            )

        with self.engine.begin() as conn:
            stmt = text("""
                INSERT INTO document_chunks
                (doc_id, filename, page, chunk_index, collection, sensitivity, allowed_roles, content, checksum, embedding, created_at)
                VALUES
                (:doc_id, :filename, :page, :chunk_index, :collection, :sensitivity, :allowed_roles, :content, :checksum, :embedding, :created_at)
                """)
            conn.execute(stmt, rows_to_insert)

        logger.info(
            f"Indexed {len(rows_to_insert)} chunks from {document.filename} into '{collection}'"
        )
        return len(rows_to_insert)

    def search(
        self,
        query: str,
        role: str,
        top_k: int = 5,
        target_collection: Optional[str] = None,
    ) -> List[VectorChunkResult]:
        """Search top-k most relevant chunks authorized for the caller's role."""
        role_info = self.policies.get("roles", {}).get(role, {})
        allowed_collections = role_info.get("collections", [])

        # If role has no allowed collections, return empty immediately
        if not allowed_collections:
            return []

        query_embedding = self.embedder.embed_query(query)
        results: List[VectorChunkResult] = []

        with self.engine.connect() as conn:
            # Query candidate chunks
            stmt = text("""
                SELECT doc_id, filename, page, chunk_index, collection, sensitivity, allowed_roles, content, embedding
                FROM document_chunks
                """)
            rows = conn.execute(stmt).fetchall()

            for row in rows:
                col = row.collection
                # 1. Collection check
                if "all" not in allowed_collections and col not in allowed_collections:
                    continue

                if target_collection and col != target_collection:
                    continue

                # 2. Allowed roles check
                chunk_roles = [r.strip() for r in (row.allowed_roles or "").split(",")]
                if role not in chunk_roles and "all" not in chunk_roles:
                    continue

                # 3. Compute cosine similarity
                chunk_emb_data = row.embedding
                if isinstance(chunk_emb_data, str):
                    try:
                        chunk_emb = json.loads(chunk_emb_data)
                    except Exception:
                        chunk_emb = [
                            float(x) for x in chunk_emb_data.strip("[]").split(",") if x.strip()
                        ]
                elif isinstance(chunk_emb_data, list):
                    chunk_emb = chunk_emb_data
                else:
                    continue

                sim = self._cosine_similarity(query_embedding, chunk_emb)
                results.append(
                    VectorChunkResult(
                        doc_id=row.doc_id,
                        filename=row.filename,
                        page=row.page or 1,
                        chunk_index=row.chunk_index,
                        collection=col,
                        sensitivity=row.sensitivity,
                        content=row.content,
                        similarity=round(sim, 4),
                    )
                )

        # Sort by similarity descending
        results.sort(key=lambda x: x.similarity, reverse=True)
        return results[:top_k]

    @staticmethod
    def _cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
        """Compute cosine similarity between two float vectors."""
        if len(vec_a) != len(vec_b) or not vec_a:
            return 0.0

        dot = sum(a * b for a, b in zip(vec_a, vec_b, strict=False))
        norm_a = math.sqrt(sum(a * a for a in vec_a))
        norm_b = math.sqrt(sum(b * b for b in vec_b))

        if norm_a < 1e-9 or norm_b < 1e-9:
            return 0.0

        return max(0.0, min(1.0, dot / (norm_a * norm_b)))

    query = search
