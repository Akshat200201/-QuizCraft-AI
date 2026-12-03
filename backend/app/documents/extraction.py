"""Server-side text extraction with page/heading metadata (FR-DOC-05).

Extraction is CPU-bound and synchronous; callers run it in a worker thread with
a timeout. Every failure maps to an ``ExtractionError`` with a safe message.
OCR for scanned PDFs is out of MVP scope (FR-DOC-10, P1) — such files are
rejected with an explanation instead of producing an empty quiz source.
"""

import io
import logging
import re
import zipfile
from dataclasses import dataclass, field
from typing import Any

from app.domain.text import clean_text

logger = logging.getLogger(__name__)

TARGET_SECTION_CHARS = 4000
MIN_USEFUL_CHARS = 200
_HEADING_STYLE = re.compile(r"^(heading\s*(\d)|title)$", re.IGNORECASE)
_MD_HEADING = re.compile(r"^#{1,4}\s+(.{1,200})$")


class ExtractionError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class ExtractedSection:
    page: int | None
    heading: str | None
    content: str


@dataclass
class ExtractionResult:
    sections: list[ExtractedSection]
    page_count: int | None
    char_count: int
    meta: dict[str, Any] = field(default_factory=dict)


def _split_long(text: str, limit: int = TARGET_SECTION_CHARS) -> list[str]:
    """Split on paragraph, then sentence, boundaries into chunks of at most ``limit`` chars."""
    if len(text) <= limit:
        return [text]
    chunks: list[str] = []
    current = ""
    for para in text.split("\n\n"):
        pieces = [para] if len(para) <= limit else re.split(r"(?<=[.!?])\s+", para)
        for piece in pieces:
            while len(piece) > limit:  # pathological unbroken text
                chunks.append(piece[:limit])
                piece = piece[limit:]
            sep = "\n\n" if current else ""
            if len(current) + len(sep) + len(piece) > limit and current:
                chunks.append(current)
                current = piece
            else:
                current += sep + piece
    if current:
        chunks.append(current)
    return chunks


def _apply_char_limit(
    sections: list[ExtractedSection], max_chars: int
) -> tuple[list[ExtractedSection], int, bool]:
    kept: list[ExtractedSection] = []
    total = 0
    for section in sections:
        if total + len(section.content) > max_chars:
            remaining = max_chars - total
            if remaining > MIN_USEFUL_CHARS:
                kept.append(
                    ExtractedSection(section.page, section.heading, section.content[:remaining])
                )
                total += remaining
            return kept, total, True
        kept.append(section)
        total += len(section.content)
    return kept, total, False


# ------------------------------------------------------------------------- PDF


def _extract_pdf(data: bytes, max_pages: int) -> tuple[list[ExtractedSection], int, dict[str, Any]]:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
        if reader.is_encrypted:
            # Some PDFs are "encrypted" with an empty user password; those are readable.
            try:
                unlocked = bool(reader.decrypt(""))
            except Exception:
                unlocked = False
            if not unlocked:
                raise ExtractionError(
                    "file_encrypted",
                    "This PDF is password-protected. Remove the password and upload it again.",
                )
        page_count = len(reader.pages)
    except ExtractionError:
        raise
    except (PdfReadError, ValueError, KeyError, TypeError, OSError) as exc:
        raise ExtractionError("file_corrupt", "This PDF appears to be damaged.") from exc

    if page_count == 0:
        raise ExtractionError("file_empty", "This PDF has no pages.")
    if page_count > max_pages:
        raise ExtractionError(
            "too_many_pages",
            f"This PDF has {page_count} pages; the limit is {max_pages}. Split it and try again.",
        )

    sections: list[ExtractedSection] = []
    failed_pages = 0
    for number, page in enumerate(reader.pages, start=1):
        try:
            text = clean_text(page.extract_text() or "")
        except Exception:
            failed_pages += 1
            continue
        for chunk in _split_long(text):
            if chunk.strip():
                sections.append(ExtractedSection(page=number, heading=None, content=chunk))
    return sections, page_count, {"failed_pages": failed_pages}


# ------------------------------------------------------------------------ DOCX


def _extract_docx(data: bytes) -> tuple[list[ExtractedSection], dict[str, Any]]:
    import docx
    from docx.opc.exceptions import PackageNotFoundError

    try:
        document = docx.Document(io.BytesIO(data))
    except (PackageNotFoundError, zipfile.BadZipFile, KeyError, ValueError) as exc:
        raise ExtractionError("file_corrupt", "This DOCX file appears to be damaged.") from exc
    except Exception as exc:  # lxml errors etc.
        raise ExtractionError("file_corrupt", "This DOCX file appears to be damaged.") from exc

    blocks: list[tuple[str | None, str]] = []  # (heading, paragraph)
    heading: str | None = None
    for para in document.paragraphs:
        text = clean_text(para.text)
        if not text:
            continue
        style = (para.style.name if para.style is not None else "") or ""
        if _HEADING_STYLE.match(style.strip()):
            heading = text[:300]
            blocks.append((heading, text))
        else:
            blocks.append((heading, text))
    table_count = 0
    for table in document.tables:
        table_count += 1
        rows = []
        for row in table.rows:
            cells = [clean_text(c.text) for c in row.cells]
            if any(cells):
                rows.append(" | ".join(cells))
        if rows:
            blocks.append((heading, "\n".join(rows)))

    sections: list[ExtractedSection] = []
    current_heading: str | None = None
    buffer: list[str] = []

    def flush() -> None:
        if buffer:
            for chunk in _split_long("\n\n".join(buffer)):
                sections.append(ExtractedSection(page=None, heading=current_heading, content=chunk))
            buffer.clear()

    for block_heading, text in blocks:
        if block_heading != current_heading:
            flush()
            current_heading = block_heading
        buffer.append(text)
    flush()
    return sections, {"tables": table_count}


# ------------------------------------------------------------------------- TXT


def decode_text(data: bytes) -> tuple[str, str]:
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:].decode("utf-8", errors="replace"), "utf-8-sig"
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return data.decode("utf-16"), "utf-16"
        except UnicodeDecodeError as exc:
            raise ExtractionError("file_corrupt", "This text file couldn't be decoded.") from exc
    if b"\x00" in data:
        raise ExtractionError("unsupported_file_type", "This doesn't look like a plain text file.")
    try:
        return data.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace"), "cp1252"


def _extract_txt(data: bytes) -> tuple[list[ExtractedSection], dict[str, Any]]:
    text, encoding = decode_text(data)
    text = clean_text(text)
    sections: list[ExtractedSection] = []
    heading: str | None = None
    buffer: list[str] = []

    def flush() -> None:
        if buffer:
            for chunk in _split_long("\n".join(buffer).strip()):
                if chunk.strip():
                    sections.append(ExtractedSection(page=None, heading=heading, content=chunk))
            buffer.clear()

    for line in text.split("\n"):
        match = _MD_HEADING.match(line)
        if match:
            flush()
            heading = match.group(1).strip()
        buffer.append(line)
    flush()
    return sections, {"encoding": encoding}


# ------------------------------------------------------------------------ entry


def extract_document(kind: str, data: bytes, *, max_pages: int, max_chars: int) -> ExtractionResult:
    page_count: int | None = None
    if kind == "pdf":
        sections, page_count, meta = _extract_pdf(data, max_pages)
    elif kind == "docx":
        sections, meta = _extract_docx(data)
    elif kind == "txt":
        sections, meta = _extract_txt(data)
    else:
        raise ExtractionError("unsupported_file_type", "Unsupported file type.")

    sections = [s for s in sections if s.content.strip()]
    total = sum(len(s.content) for s in sections)
    if total < MIN_USEFUL_CHARS:
        if kind == "pdf":
            raise ExtractionError(
                "no_extractable_text",
                "We couldn't find selectable text in this PDF. It may be a scanned image; "
                "OCR isn't supported yet. Try a text-based PDF, DOCX or TXT file.",
            )
        raise ExtractionError(
            "insufficient_text", "This document doesn't contain enough text to build a quiz."
        )

    sections, total, truncated = _apply_char_limit(sections, max_chars)
    meta["truncated"] = truncated
    if truncated:
        meta["char_limit"] = max_chars
    return ExtractionResult(sections=sections, page_count=page_count, char_count=total, meta=meta)
