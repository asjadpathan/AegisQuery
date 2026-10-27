"""Recursive character text splitter for AegisQuery document chunking.

Target chunk size: 500 - 800 characters with 10 - 20% overlap.
Preserves sentence and paragraph boundaries recursively.
"""

from dataclasses import dataclass
from typing import Any, List


@dataclass
class TextChunk:
    """Represents a split chunk of text with position metadata."""

    text: str
    chunk_index: int
    page: int
    char_count: int


class RecursiveCharacterChunker:
    """Plain-Python recursive text splitter adhering to PRD FR-V1."""

    def __init__(
        self,
        chunk_size: int = 650,
        chunk_overlap: int = 100,
        separators: List[str] = None,
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.separators = separators or ["\n\n", "\n", ". ", "? ", "! ", " ", ""]

    def split_text(self, text: str) -> List[str]:
        """Split a long string of text into overlapping chunks."""
        text = text.strip()
        if not text:
            return []
        if len(text) <= self.chunk_size:
            return [text]

        return self._recursive_split(text, self.separators)

    def _recursive_split(self, text: str, separators: List[str]) -> List[str]:
        final_chunks: List[str] = []
        separator = separators[-1]
        next_separators: List[str] = []

        for i, sep in enumerate(separators):
            if sep == "":
                separator = ""
                break
            if sep in text:
                separator = sep
                next_separators = separators[i + 1 :]
                break

        splits = text.split(separator) if separator else list(text)

        current_doc: List[str] = []
        total_len = 0

        for split in splits:
            split_len = len(split) + (len(separator) if current_doc else 0)

            if total_len + split_len > self.chunk_size and current_doc:
                merged = separator.join(current_doc).strip()
                if len(merged) > self.chunk_size and next_separators:
                    final_chunks.extend(self._recursive_split(merged, next_separators))
                elif merged:
                    final_chunks.append(merged)

                # Maintain overlap from the end of the previous chunk
                while total_len > self.chunk_overlap and current_doc:
                    popped = current_doc.pop(0)
                    total_len -= len(popped) + len(separator)

            current_doc.append(split)
            total_len += split_len

        if current_doc:
            merged = separator.join(current_doc).strip()
            if len(merged) > self.chunk_size and next_separators:
                final_chunks.extend(self._recursive_split(merged, next_separators))
            elif merged:
                final_chunks.append(merged)

        return [c for c in final_chunks if c]

    def chunk_document_pages(self, pages: List[Any]) -> List[TextChunk]:
        """Split document pages into indexed TextChunk objects."""
        chunks: List[TextChunk] = []
        global_idx = 0

        for page in pages:
            raw_text = page.text if hasattr(page, "text") else str(page)
            page_no = page.page_number if hasattr(page, "page_number") else 1

            page_splits = self.split_text(raw_text)
            for split in page_splits:
                chunks.append(
                    TextChunk(
                        text=split,
                        chunk_index=global_idx,
                        page=page_no,
                        char_count=len(split),
                    )
                )
                global_idx += 1

        return chunks
