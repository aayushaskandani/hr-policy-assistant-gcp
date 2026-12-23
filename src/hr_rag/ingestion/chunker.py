from __future__ import annotations

import hashlib
import uuid

from hr_rag.ingestion.parsers import ParsedDocument
from hr_rag.schemas import PolicyChunk


def _split_overlap(text: str, max_chars: int = 1100, overlap_chars: int = 180) -> list[str]:
    cleaned = " ".join(text.split())
    if len(cleaned) <= max_chars:
        return [cleaned] if cleaned else []

    chunks, start, n = [], 0, len(cleaned)
    while start < n:
        end = min(start + max_chars, n)
        if end < n:
            cut = max(cleaned.rfind(". ", start, end), cleaned.rfind(" ", start, end))
            if cut > start + max_chars // 2:
                end = cut + (1 if cleaned[cut] == "." else 0)
        if piece := cleaned[start:end].strip():
            chunks.append(piece)
        if end >= n:
            break
        start = max(end - overlap_chars, start + 1)
    return chunks


def chunk_document(doc: ParsedDocument, max_chars: int = 1100, overlap_chars: int = 180) -> list[PolicyChunk]:
    out: list[PolicyChunk] = []
    idx = 0
    for sec in doc.sections:
        for piece in _split_overlap(sec.text, max_chars=max_chars, overlap_chars=overlap_chars):
            digest = hashlib.sha256(f"{doc.title}|{sec.heading}|{piece}".encode()).hexdigest()[:24]
            cid = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{doc.doc_id}:{idx}:{digest}"))
            out.append(
                PolicyChunk(
                    chunk_id=cid,
                    doc_id=doc.doc_id,
                    source_file=doc.source_file,
                    file_type=doc.file_type,
                    title=doc.title,
                    category=doc.category,
                    version=doc.version,
                    effective_date=doc.effective_date,
                    page_or_slide=sec.page_or_slide,
                    section_heading=sec.heading,
                    chunk_index=idx,
                    text=piece,
                    content_hash=digest,
                    doc_hash=doc.doc_hash,
                )
            )
            idx += 1
    return out
