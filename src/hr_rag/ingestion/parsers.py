from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

FileType = Literal["pdf", "docx", "pptx", "txt", "md"]

SUPPORTED_EXTENSIONS: dict[str, FileType] = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".pptx": "pptx",
    ".txt": "txt",
    ".md": "md",
}

_VERSION_RE = re.compile(r"Version:\s*([0-9A-Za-z._-]+)", re.IGNORECASE)
_EFFECTIVE_RE = re.compile(r"Effective Date:\s*([0-9]{4}-[0-9]{2}-[0-9]{2})", re.IGNORECASE)
_CATEGORY_RE = re.compile(r"Category:\s*([^|\n]+)", re.IGNORECASE)
_HEADING_RE = re.compile(r"^(?:\d+\.\s+[A-Z].{2,80}|#{1,4}\s+.{2,80})$")

_CAT_HINTS = {
    "Leave & Time Off": ("leave", "pto", "vacation", "parental", "holiday"),
    "Remote Work": ("remote", "hybrid", "equipment", "wfh"),
    "Expenses & Travel": ("expense", "travel", "reimburse"),
    "Benefits & Compensation": ("benefit", "wellness", "health", "401k", "comp"),
    "Security & Conduct": ("security", "conduct", "ethics", "ai", "privacy"),
}


@dataclass
class ParsedSection:
    page_or_slide: int
    heading: str
    text: str


@dataclass
class ParsedDocument:
    doc_id: str
    source_file: str
    file_type: FileType
    title: str
    category: str
    version: str
    effective_date: str
    doc_hash: str
    sections: list[ParsedSection] = field(default_factory=list)


def _flush(sections: list[ParsedSection], page: int, heading: str, buf: list[str]) -> None:
    if buf:
        sections.append(ParsedSection(page_or_slide=page, heading=heading, text="\n".join(buf)))
        buf.clear()


def _humanize_title(path: Path) -> str:
    return re.sub(r"[_-]+", " ", path.stem).strip().title()


def _split_lines_into_sections(raw: str, page: int, default_heading: str) -> list[ParsedSection]:
    sections: list[ParsedSection] = []
    heading, buf = default_heading, []
    for line in raw.splitlines():
        clean = line.strip()
        if not clean:
            continue
        if _HEADING_RE.match(clean):
            _flush(sections, page, heading, buf)
            heading = re.sub(r"^#{1,4}\s+", "", clean)
        else:
            buf.append(clean)
    _flush(sections, page, heading, buf)
    return sections


def _parse_pdf(path: Path) -> tuple[str, list[ParsedSection]]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    title = (reader.metadata.title if reader.metadata and reader.metadata.title else "") or _humanize_title(path)
    sections: list[ParsedSection] = []
    for idx, page in enumerate(reader.pages, start=1):
        sections.extend(_split_lines_into_sections(page.extract_text() or "", idx, f"Page {idx}"))
    return title, sections


def _parse_docx(path: Path) -> tuple[str, list[ParsedSection]]:
    from docx import Document

    doc = Document(str(path))
    title = doc.core_properties.title or _humanize_title(path)
    sections: list[ParsedSection] = []
    heading, buf, page = "Overview", [], 1
    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style = (para.style.name if para.style else "").lower()
        if "heading" in style or style == "title":
            _flush(sections, page, heading, buf)
            if sections:
                page += 1
            heading = text
        else:
            buf.append(text)
    _flush(sections, page, heading, buf)

    for idx, table in enumerate(doc.tables, start=1):
        rows = [" | ".join(c.text.strip().replace("\n", " ") for c in r.cells) for r in table.rows]
        rows = [r for r in rows if r.replace("|", "").strip()]
        if rows:
            sections.append(ParsedSection(page_or_slide=page, heading=f"Table {idx}", text="\n".join(rows)))
    return title, sections


def _parse_pptx(path: Path) -> tuple[str, list[ParsedSection]]:
    from pptx import Presentation

    prs = Presentation(str(path))
    title = prs.core_properties.title or _humanize_title(path)
    sections: list[ParsedSection] = []
    for idx, slide in enumerate(prs.slides, start=1):
        heading = slide.shapes.title.text.strip() if slide.shapes.title and slide.shapes.title.text.strip() else f"Slide {idx}"
        parts: list[str] = []
        for shape in slide.shapes:
            if shape == slide.shapes.title:
                continue
            if shape.has_text_frame:
                txt = "\n".join(p.text.strip() for p in shape.text_frame.paragraphs if p.text.strip())
                if txt:
                    parts.append(txt)
            elif shape.has_table:
                for row in shape.table.rows:
                    cells = [c.text.strip().replace("\n", " ") for c in row.cells]
                    if any(cells):
                        parts.append(" | ".join(cells))
        if parts:
            sections.append(ParsedSection(page_or_slide=idx, heading=heading, text="\n".join(parts)))
    return title, sections


def _extract_meta(preview: str, filename: str) -> tuple[str, str, str]:
    low = filename.lower()
    inferred = next((cat for cat, keys in _CAT_HINTS.items() if any(k in low for k in keys)), "General HR")
    cat = _CATEGORY_RE.search(preview)
    ver = _VERSION_RE.search(preview)
    eff = _EFFECTIVE_RE.search(preview)
    return (
        cat.group(1).strip() if cat else inferred,
        ver.group(1).strip() if ver else "1.0",
        eff.group(1).strip() if eff else "",
    )


def parse_policy_file(path: Path) -> ParsedDocument:
    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported policy file format: {ext}")
    file_type = SUPPORTED_EXTENSIONS[ext]

    if file_type == "pdf":
        title, sections = _parse_pdf(path)
    elif file_type == "docx":
        title, sections = _parse_docx(path)
    elif file_type == "pptx":
        title, sections = _parse_pptx(path)
    else:
        title = _humanize_title(path)
        sections = _split_lines_into_sections(path.read_text(encoding="utf-8", errors="ignore"), 1, "Overview")

    category, version, effective_date = _extract_meta("\n".join(s.text for s in sections[:3]), path.name)
    doc_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    doc_id = hashlib.sha256(path.name.lower().encode()).hexdigest()[:16]
    return ParsedDocument(
        doc_id=doc_id,
        source_file=path.name,
        file_type=file_type,
        title=title,
        category=category,
        version=version,
        effective_date=effective_date,
        doc_hash=doc_hash,
        sections=sections,
    )
