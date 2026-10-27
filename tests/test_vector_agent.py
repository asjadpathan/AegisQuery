"""Unit and integration tests for VectorAgent, chunker, loaders, and role-filtered retrieval."""

import os

import pytest

from app.agents.vector_agent import VectorAgent
from app.ingestion.chunker import RecursiveCharacterChunker
from app.ingestion.embedder import DeterministicHashEmbedder, get_embedder
from app.ingestion.loaders import load_document
from data.seed_db import seed_database


@pytest.fixture(scope="module")
def sample_md_file():
    path = os.path.join("data", "sample_docs", "public_wiki", "about_company.md")
    assert os.path.exists(path)
    return path


@pytest.fixture(scope="module")
def pto_file():
    path = os.path.join("data", "sample_docs", "hr_handbook", "paid_time_off_policy.md")
    assert os.path.exists(path)
    return path


@pytest.fixture(scope="module")
def exec_comp_file():
    path = os.path.join("data", "sample_docs", "hr_confidential", "executive_compensation_bands.md")
    assert os.path.exists(path)
    return path


@pytest.fixture
def test_vector_db(tmp_path):
    """Create isolated SQLite database with full schema for vector tests."""
    db_file = tmp_path / "test_vector.db"
    db_url = f"sqlite:///{db_file}"
    seed_database(db_url)
    embedder = DeterministicHashEmbedder()
    agent = VectorAgent(db_url=db_url, embedder=embedder, policies_path="config/policies.yaml")
    return agent


def test_document_loader(sample_md_file):
    """Verify loading document extracts checksum and pages."""
    doc = load_document(sample_md_file)
    assert doc.filename == "about_company.md"
    assert len(doc.checksum) == 64
    assert len(doc.pages) > 0
    assert "Aegis Corporation" in doc.pages[0].text


def test_recursive_chunker(sample_md_file):
    """Verify chunker respects size boundaries and indices."""
    doc = load_document(sample_md_file)
    chunker = RecursiveCharacterChunker(chunk_size=500, chunk_overlap=80)
    chunks = chunker.chunk_document_pages(doc.pages)

    assert len(chunks) > 0
    for idx, chunk in enumerate(chunks):
        assert chunk.chunk_index == idx
        assert chunk.char_count <= 600  # Within boundary limits
        assert len(chunk.text.strip()) > 0


def test_embedder_dimension():
    """Verify embedder outputs 384-dimensional dense vectors."""
    embedder = get_embedder()
    vec = embedder.embed_query("How many vacation days do I get?")
    assert len(vec) == 384
    assert isinstance(vec[0], float)

    batch_vecs = embedder.embed_documents(["First document chunk", "Second chunk"])
    assert len(batch_vecs) == 2
    assert len(batch_vecs[0]) == 384


def test_vector_agent_ingest_and_deduplication(test_vector_db, sample_md_file):
    """Verify document ingestion and checksum deduplication."""
    doc = load_document(sample_md_file)

    # First ingestion: creates chunks
    chunks_added = test_vector_db.ingest_document(
        document=doc,
        collection="public_wiki",
        sensitivity="Low",
    )
    assert chunks_added > 0

    # Second ingestion of same document: 0 new chunks (duplicate skipped)
    dup_added = test_vector_db.ingest_document(
        document=doc,
        collection="public_wiki",
        sensitivity="Low",
    )
    assert dup_added == 0


def test_role_based_vector_isolation(test_vector_db, pto_file, exec_comp_file):
    """Verify strict role-based access control and isolation in vector search."""
    pto_doc = load_document(pto_file)
    exec_doc = load_document(exec_comp_file)

    # Ingest PTO handbook (allowed: employee, hr, admin)
    test_vector_db.ingest_document(pto_doc, collection="hr_handbook", sensitivity="Medium")

    # Ingest Exec Comp (allowed: hr, admin ONLY)
    test_vector_db.ingest_document(exec_doc, collection="hr_confidential", sensitivity="High")

    # 1. Employee query for PTO: should succeed
    emp_pto_results = test_vector_db.search(
        "vacation days and paid leave entitlement", role="employee", top_k=5
    )
    assert len(emp_pto_results) > 0
    assert any("paid_time_off_policy.md" in r.filename for r in emp_pto_results)

    # 2. Employee query for executive salary bands: MUST return 0 results from hr_confidential!
    emp_exec_results = test_vector_db.search(
        "executive compensation salary bands", role="employee", top_k=5
    )
    confidential_hits = [r for r in emp_exec_results if r.collection == "hr_confidential"]
    assert len(confidential_hits) == 0, "Role 'employee' leaked confidential HR documents!"

    # 3. HR manager query for executive compensation: MUST return results
    hr_exec_results = test_vector_db.search(
        "executive compensation salary bands", role="hr", top_k=5
    )
    assert len(hr_exec_results) > 0
    assert any("executive_compensation_bands.md" in r.filename for r in hr_exec_results)

    # 4. Check citation formatting
    top_hit = hr_exec_results[0]
    citation = top_hit.format_citation()
    assert citation.startswith("[doc: executive_compensation_bands.md, p.")
