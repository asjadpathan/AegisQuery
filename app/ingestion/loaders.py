"""Document loaders for AegisQuery supporting Markdown, Text, PDF, and DOCX."""

import hashlib
import os
from dataclasses import dataclass, field
from typing import List, Optional

import docx
import pypdf


@dataclass
class LoadedPage:
    """Represents text extracted from a specific page or section."""

    text: str
    page_number: int = 1


@dataclass
class LoadedDocument:
    """Standardized representation of a loaded document."""

    doc_id: str
    filename: str
    filepath: str
    checksum: str
    pages: List[LoadedPage] = field(default_factory=list)
    total_chars: int = 0


def compute_file_checksum(filepath: str) -> str:
    """Compute SHA-256 checksum of raw file bytes for deduplication."""
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def load_document(filepath: str, doc_id: Optional[str] = None) -> LoadedDocument:
    """Load text and page information from a supported document file."""
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"File not found: {filepath}")

    filename = os.path.basename(filepath)
    ext = os.path.splitext(filename)[1].lower()
    checksum = compute_file_checksum(filepath)
    document_id = doc_id or f"DOC-{checksum[:12]}"
    pages: List[LoadedPage] = []

    if ext in {".md", ".txt"}:
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
        pages.append(LoadedPage(text=content, page_number=1))

    elif ext == ".pdf":
        reader = pypdf.PdfReader(filepath)
        for idx, page in enumerate(reader.pages, start=1):
            page_text = page.extract_text() or ""
            if page_text.strip():
                pages.append(LoadedPage(text=page_text, page_number=idx))

    elif ext == ".docx":
        doc = docx.Document(filepath)
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        full_text = "\n\n".join(paragraphs)
        pages.append(LoadedPage(text=full_text, page_number=1))

    else:
        raise ValueError(f"Unsupported document format '{ext}'. Supported: .md, .txt, .pdf, .docx")

    total_chars = sum(len(p.text) for p in pages)
    return LoadedDocument(
        doc_id=document_id,
        filename=filename,
        filepath=os.path.abspath(filepath),
        checksum=checksum,
        pages=pages,
        total_chars=total_chars,
    )


def load_directory(dirpath: str, recursive: bool = True) -> List[LoadedDocument]:
    """Batch-load all supported documents from a directory."""
    loaded_docs: List[LoadedDocument] = []
    supported_extensions = {".md", ".txt", ".pdf", ".docx"}

    if recursive:
        for root, _, files in os.walk(dirpath):
            for file in sorted(files):
                if os.path.splitext(file)[1].lower() in supported_extensions:
                    full_path = os.path.join(root, file)
                    try:
                        loaded_docs.append(load_document(full_path))
                    except Exception as exc:
                        print(f"[!] Error loading {full_path}: {exc}")
    else:
        for file in sorted(os.listdir(dirpath)):
            full_path = os.path.join(dirpath, file)
            if (
                os.path.isfile(full_path)
                and os.path.splitext(file)[1].lower() in supported_extensions
            ):
                try:
                    loaded_docs.append(load_document(full_path))
                except Exception as exc:
                    print(f"[!] Error loading {full_path}: {exc}")

    return loaded_docs
