"""CLI runner to ingest and index document collections into AegisQuery vector store."""

import argparse
import os
import sys
import time

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from app.agents.vector_agent import VectorAgent
from app.ingestion.loaders import load_directory

COLLECTION_SENSITIVITY = {
    "public_wiki": "Low",
    "hr_handbook": "Medium",
    "hr_confidential": "High",
    "engineering_docs": "Medium",
    "compliance": "Medium",
}


def ingest_folder(base_path: str, db_url: str = None) -> int:
    """Scan and ingest all document subfolders into their respective collections."""
    agent = VectorAgent(db_url=db_url)
    total_chunks = 0
    start_time = time.perf_counter()

    print(f"[*] Starting document ingestion from: {base_path}")

    if not os.path.exists(base_path):
        print(f"[!] Path does not exist: {base_path}")
        return 0

    # Check for subdirectories representing collections
    subdirs = [d for d in os.listdir(base_path) if os.path.isdir(os.path.join(base_path, d))]

    if subdirs:
        for collection in sorted(subdirs):
            col_path = os.path.join(base_path, collection)
            sensitivity = COLLECTION_SENSITIVITY.get(collection, "Medium")
            docs = load_directory(col_path, recursive=True)
            col_chunks = 0
            for doc in docs:
                chunks_added = agent.ingest_document(
                    document=doc,
                    collection=collection,
                    sensitivity=sensitivity,
                )
                col_chunks += chunks_added
                print(f"  [{collection}] {doc.filename}: {chunks_added} chunks indexed")
            total_chunks += col_chunks
    else:
        # Flat directory default to public_wiki
        docs = load_directory(base_path, recursive=False)
        for doc in docs:
            chunks_added = agent.ingest_document(
                document=doc,
                collection="public_wiki",
                sensitivity="Low",
            )
            total_chunks += chunks_added
            print(f"  [public_wiki] {doc.filename}: {chunks_added} chunks indexed")

    elapsed = round(time.perf_counter() - start_time, 2)
    print(f"\n[OK] Ingestion complete: {total_chunks} total chunks indexed in {elapsed}s.")
    return total_chunks


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Ingest document folders into AegisQuery vector store."
    )
    parser.add_argument(
        "--path", type=str, default="data/sample_docs", help="Path to document directory."
    )
    parser.add_argument("--url", type=str, default=None, help="Database URL override.")
    args = parser.parse_args()

    ingest_folder(args.path, db_url=args.url)
