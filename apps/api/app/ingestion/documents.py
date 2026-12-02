"""Document text extraction for PDF / DOCX / TXT / MD. Heavy parsers are
lazy-imported so TXT/MD ingestion needs no extra dependencies."""

from __future__ import annotations

import io

SUPPORTED = {"pdf", "docx", "txt", "md", "markdown", "text"}


class DocumentError(ValueError):
    pass


def extract_text(
    data: bytes, *, filename: str, ext: str | None = None, max_size_mb: int = 25
) -> str:
    if not data:
        raise DocumentError("Uploaded document is empty.")
    if len(data) / (1024 * 1024) > max_size_mb:
        raise DocumentError(f"Document exceeds {max_size_mb} MB limit.")
    ext = (ext or filename.rsplit(".", 1)[-1] if "." in filename else "").lower()

    if ext in ("txt", "md", "markdown", "text", ""):
        return _decode(data)
    if ext == "pdf":
        return _extract_pdf(data)
    if ext == "docx":
        return _extract_docx(data)
    raise DocumentError(f"Unsupported document type: .{ext}")


def _decode(data: bytes) -> str:
    for enc in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    raise DocumentError("Could not decode text document.")


def _extract_pdf(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    parts = [page.extract_text() or "" for page in reader.pages]
    text = "\n".join(parts).strip()
    if not text:
        raise DocumentError("No extractable text in PDF (it may be scanned images).")
    return text


def _extract_docx(data: bytes) -> str:
    import docx

    document = docx.Document(io.BytesIO(data))
    text = "\n".join(p.text for p in document.paragraphs).strip()
    if not text:
        raise DocumentError("No extractable text in DOCX.")
    return text
