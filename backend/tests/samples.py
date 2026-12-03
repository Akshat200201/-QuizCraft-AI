"""Builds small sample documents in memory for upload/extraction tests."""

import io

import docx


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def make_pdf(pages: list[list[str]], *, encrypt_marker: bool = False) -> bytes:
    """Minimal valid PDF with one Helvetica text line per entry on each page."""
    objects: list[bytes] = []
    n_pages = len(pages)
    font_id = 3 + 2 * n_pages
    page_ids = [3 + 2 * i for i in range(n_pages)]
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {n_pages} >>".encode())
    for i, lines in enumerate(pages):
        stream = (
            "BT /F1 11 Tf 50 750 Td 14 TL "
            + " ".join(f"({_escape(line)}) Tj T*" for line in lines)
            + " ET"
        )
        content = stream.encode("latin-1")
        objects.append(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                f"/Resources << /Font << /F1 {font_id} 0 R >> >> /Contents {page_ids[i] + 1} 0 R >>"
            ).encode()
        )
        objects.append(
            f"<< /Length {len(content)} >>\nstream\n".encode() + content + b"\nendstream"
        )
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(out.tell())
        out.write(f"{number} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = out.tell()
    out.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for off in offsets:
        out.write(f"{off:010d} 00000 n \n".encode())
    trailer = f"<< /Size {len(objects) + 1} /Root 1 0 R"
    if encrypt_marker:
        trailer += " /Encrypt << /Filter /Standard /V 1 /R 2 /O (x) /U (y) /P -4 >>"
    out.write(f"trailer\n{trailer} >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return out.getvalue()


BIOLOGY_LINES = [
    "Photosynthesis converts light energy into chemical energy in green plants.",
    "Chlorophyll absorbs mostly blue and red light and reflects green light.",
    "The light-dependent reactions take place in the thylakoid membranes.",
    "The Calvin cycle fixes carbon dioxide into sugars in the stroma.",
]


def sample_pdf() -> bytes:
    return make_pdf([BIOLOGY_LINES, [*reversed(BIOLOGY_LINES)]])


def sample_docx() -> bytes:
    document = docx.Document()
    document.add_heading("Cell biology", level=1)
    document.add_paragraph(
        "Mitochondria are the powerhouse of the cell and produce ATP through respiration. " * 3
    )
    document.add_heading("Genetics", level=1)
    document.add_paragraph(
        "DNA carries genetic instructions; genes are segments of DNA that code for proteins. " * 3
    )
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Organelle"
    table.cell(0, 1).text = "Function"
    table.cell(1, 0).text = "Ribosome"
    table.cell(1, 1).text = "Protein synthesis"
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def sample_txt() -> bytes:
    return (
        b"# Volcanoes\n\nA volcano is an opening in the crust where molten rock escapes. "
        b"Shield volcanoes have gentle slopes built by fluid basaltic lava.\n\n"
        b"# Earthquakes\n\nEarthquakes occur when stress along faults is suddenly released, "
        b"sending seismic waves through the ground. Magnitude scales are logarithmic.\n"
    )
