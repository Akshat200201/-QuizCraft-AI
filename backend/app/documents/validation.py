"""Upload type detection by content signature (FR-DOC-01, FR-DOC-03, FR-DOC-04).

The extension and browser-declared MIME type are only used as a consistency
check; the file signature decides the kind. Anything else is rejected.
"""

import io
import re
import zipfile
from dataclasses import dataclass

PDF_MIME = "application/pdf"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
TXT_MIME = "text/plain"

KIND_MIME = {"pdf": PDF_MIME, "docx": DOCX_MIME, "txt": TXT_MIME}
EXTENSION_KIND = {".pdf": "pdf", ".docx": "docx", ".txt": "txt", ".text": "txt", ".md": "txt"}
#: Browsers/OSes vary; these declared types are accepted for each kind.
ACCEPTED_DECLARED_MIME = {
    "pdf": {PDF_MIME, "application/x-pdf", "application/octet-stream", ""},
    "docx": {DOCX_MIME, "application/zip", "application/octet-stream", ""},
    "txt": {TXT_MIME, "text/markdown", "text/x-markdown", "application/octet-stream", ""},
}

# Zip-bomb guards for DOCX (a DOCX is a zip archive).
MAX_ZIP_ENTRIES = 2000
MAX_ZIP_UNCOMPRESSED_BYTES = 200 * 1024 * 1024
MAX_ZIP_RATIO = 200

_UNSAFE_NAME_CHARS = re.compile(r"[^\w .()\[\]-]+", re.UNICODE)


class UploadRejectedError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class DetectedFile:
    kind: str
    mime_type: str
    filename: str


def safe_filename(name: str | None) -> str:
    """Display-only filename: strip any path, unsafe characters and limit length."""
    base = (name or "").replace("\\", "/").rsplit("/", 1)[-1]
    base = _UNSAFE_NAME_CHARS.sub("_", base).strip(" .") or "document"
    if len(base) > 200:
        stem, dot, ext = base.rpartition(".")
        base = (stem[: 200 - len(ext) - 1] + dot + ext) if dot and len(ext) <= 10 else base[:200]
    return base


def _extension(name: str) -> str:
    dot = name.rfind(".")
    return name[dot:].lower() if dot >= 0 else ""


def _check_docx_zip(data: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            infos = archive.infolist()
            if len(infos) > MAX_ZIP_ENTRIES:
                raise UploadRejectedError(
                    "file_corrupt", "This DOCX file has an unusual structure."
                )
            names = {i.filename for i in infos}
            if "word/document.xml" not in names or "[Content_Types].xml" not in names:
                raise UploadRejectedError(
                    "unsupported_file_type",
                    "This file is not a Word (.docx) document. Upload a PDF, DOCX or TXT file.",
                )
            if any(i.flag_bits & 0x1 for i in infos):
                raise UploadRejectedError(
                    "file_encrypted", "Password-protected documents are not supported."
                )
            total = sum(i.file_size for i in infos)
            compressed = sum(i.compress_size for i in infos) or 1
            if total > MAX_ZIP_UNCOMPRESSED_BYTES or total / compressed > MAX_ZIP_RATIO:
                raise UploadRejectedError(
                    "file_too_complex", "This document is too large to process once unpacked."
                )
    except zipfile.BadZipFile as exc:
        raise UploadRejectedError("file_corrupt", "This DOCX file appears to be damaged.") from exc


def _looks_like_text(data: bytes) -> bool:
    if data.startswith((b"\xef\xbb\xbf", b"\xff\xfe", b"\xfe\xff")):
        return True
    sample = data[:8192]
    if b"\x00" in sample:
        return False
    controls = sum(1 for b in sample if b < 32 and b not in (9, 10, 12, 13))
    return controls <= max(1, len(sample) // 100)


def detect_file(filename: str | None, declared_mime: str | None, data: bytes) -> DetectedFile:
    """Return the verified kind or raise ``UploadRejectedError`` with a safe, actionable message."""
    name = safe_filename(filename)
    if not data:
        raise UploadRejectedError("file_empty", "The file is empty.")

    ext_kind = EXTENSION_KIND.get(_extension(name))
    if ext_kind is None:
        raise UploadRejectedError(
            "unsupported_file_type", "Unsupported file type. Upload a PDF, DOCX or TXT file."
        )

    if data.startswith(b"%PDF-"):
        kind = "pdf"
    elif data.startswith(b"PK\x03\x04"):
        kind = "docx"
    elif data.startswith(b"\xd0\xcf\x11\xe0"):
        raise UploadRejectedError(
            "unsupported_file_type",
            "Legacy Word (.doc) files are not supported. Save it as .docx or PDF and try again.",
        )
    elif _looks_like_text(data):
        kind = "txt"
    else:
        raise UploadRejectedError(
            "unsupported_file_type",
            "We couldn't recognise this file. Upload a PDF, DOCX or TXT file.",
        )

    if kind != ext_kind:
        raise UploadRejectedError(
            "file_type_mismatch",
            f"The file contents don't match its .{ext_kind} extension.",
        )
    declared = (declared_mime or "").split(";")[0].strip().lower()
    if declared not in ACCEPTED_DECLARED_MIME[kind]:
        raise UploadRejectedError(
            "file_type_mismatch", "The file type reported by your browser doesn't match the file."
        )
    if kind == "docx":
        _check_docx_zip(data)
    return DetectedFile(kind=kind, mime_type=KIND_MIME[kind], filename=name)
