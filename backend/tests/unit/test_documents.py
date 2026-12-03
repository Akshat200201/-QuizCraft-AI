import io
import zipfile

import pytest

from app.documents.extraction import ExtractionError, _split_long, decode_text, extract_document
from app.documents.validation import UploadRejectedError, detect_file, safe_filename
from tests.samples import make_pdf, sample_docx, sample_pdf, sample_txt

LIMITS = {"max_pages": 50, "max_chars": 100_000}


@pytest.mark.parametrize(
    ("name", "mime", "data", "kind"),
    [
        ("notes.pdf", "application/pdf", sample_pdf(), "pdf"),
        ("notes.docx", "application/octet-stream", sample_docx(), "docx"),
        ("notes.txt", "text/plain", sample_txt(), "txt"),
        ("notes.md", "", b"# Title\nSome text", "txt"),
    ],
)
def test_detect_supported_files(name: str, mime: str, data: bytes, kind: str) -> None:
    assert detect_file(name, mime, data).kind == kind


@pytest.mark.parametrize(
    ("name", "mime", "data", "code"),
    [
        ("empty.pdf", "application/pdf", b"", "file_empty"),
        ("evil.exe", "application/octet-stream", b"MZ\x90\x00", "unsupported_file_type"),
        ("fake.pdf", "application/pdf", b"hello world, not a pdf", "file_type_mismatch"),
        ("real.txt", "text/plain", sample_pdf(), "file_type_mismatch"),
        ("image.pdf", "application/pdf", b"\x89PNG\r\n\x1a\n\x00\x00\x00", "unsupported_file_type"),
        (
            "old.docx",
            "application/msword",
            b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",
            "unsupported_file_type",
        ),
        ("doc.pdf", "image/png", sample_pdf(), "file_type_mismatch"),
        ("binary.txt", "text/plain", b"abc\x00\x01\x02def", "unsupported_file_type"),
    ],
)
def test_detect_rejects(name: str, mime: str, data: bytes, code: str) -> None:
    with pytest.raises(UploadRejectedError) as exc:
        detect_file(name, mime, data)
    assert exc.value.code == code


def _zip(entries: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in entries.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def test_docx_zip_checks() -> None:
    with pytest.raises(UploadRejectedError) as exc:
        detect_file("x.docx", "", _zip({"hello.txt": b"hi"}))
    assert exc.value.code == "unsupported_file_type"
    bomb = _zip({"[Content_Types].xml": b"x", "word/document.xml": b"0" * 50_000_000})
    with pytest.raises(UploadRejectedError) as exc:
        detect_file("bomb.docx", "", bomb)
    assert exc.value.code == "file_too_complex"


def test_safe_filename() -> None:
    assert safe_filename("../../etc/passwd.pdf") == "passwd.pdf"
    assert safe_filename("C:\\Users\\me\\My <Notes>.docx") == "My _Notes_.docx"
    assert safe_filename("") == "document"


def test_extract_pdf_pages() -> None:
    result = extract_document("pdf", sample_pdf(), **LIMITS)
    assert result.page_count == 2
    assert [s.page for s in result.sections] == [1, 2]
    assert "Photosynthesis" in result.sections[0].content


def test_extract_pdf_failures() -> None:
    with pytest.raises(ExtractionError) as exc:
        extract_document("pdf", make_pdf([[""], [""]]), **LIMITS)
    assert exc.value.code == "no_extractable_text"
    with pytest.raises(ExtractionError) as exc:
        extract_document("pdf", sample_pdf(), max_pages=1, max_chars=100_000)
    assert exc.value.code == "too_many_pages"
    with pytest.raises(ExtractionError) as exc:
        extract_document("pdf", b"%PDF-1.4\ngarbage", **LIMITS)
    assert exc.value.code == "file_corrupt"


def test_extract_docx_headings_and_tables() -> None:
    result = extract_document("docx", sample_docx(), **LIMITS)
    headings = [s.heading for s in result.sections]
    assert "Cell biology" in headings and "Genetics" in headings
    assert any("Ribosome | Protein synthesis" in s.content for s in result.sections)


def test_extract_txt_and_limits() -> None:
    result = extract_document("txt", sample_txt(), **LIMITS)
    assert [s.heading for s in result.sections] == ["Volcanoes", "Earthquakes"]
    truncated = extract_document("txt", ("word " * 5000).encode(), max_pages=1, max_chars=1000)
    assert truncated.meta["truncated"] is True and truncated.char_count <= 1000
    with pytest.raises(ExtractionError) as exc:
        extract_document("txt", b"too short", **LIMITS)
    assert exc.value.code == "insufficient_text"


def test_decode_text_variants() -> None:
    assert decode_text("héllo".encode("utf-16"))[1] == "utf-16"
    assert decode_text(b"\xef\xbb\xbfhi") == ("hi", "utf-8-sig")
    assert decode_text("caf\u00e9".encode("cp1252")) == ("caf\u00e9", "cp1252")


def test_split_long_respects_limit() -> None:
    chunks = _split_long(("Sentence number one. " * 100 + "\n\n") * 5, limit=500)
    assert all(len(c) <= 500 for c in chunks)
    assert len(chunks) > 5
