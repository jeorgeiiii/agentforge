"""Text of uploaded knowledge documents, split into passages that keep their page number.

PDF (text layer, via pypdf), Word (.docx) and plain text or Markdown. Scanned pages with no text layer are reported,
not read: OCR would send page images to a vision model, which for patient documents needs the BAA path (later).
"""

from __future__ import annotations

import io
import re
import zipfile
from html import unescape

MAX_PAGES = 400
CHUNK_CHARS, OVERLAP = 900, 150
MIN_PAGE_TEXT = 20  # fewer characters than this on a PDF page = probably a scan


def extract_pages(data: bytes, name: str, mime: str) -> tuple[list[tuple[int, str]], list[str]]:
    lower = name.lower()
    if data[:5] == b"%PDF-" or mime == "application/pdf":
        return _pdf(data)
    if data[:4] == b"PK\x03\x04" and (lower.endswith(".docx") or "wordprocessingml" in mime):
        return _docx(data), []
    if mime.startswith("text/") or lower.endswith((".txt", ".md", ".markdown", ".csv", ".html", ".htm")):
        text = data.decode("utf-8", "replace")
        if lower.endswith((".html", ".htm")):
            text = unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style).*?</\1>", "", text)))
        return [(1, text.strip())], []
    raise ValueError("Use a PDF, a Word file (.docx) or a text file. Scans and images come later.")


def _pdf(data: bytes) -> tuple[list[tuple[int, str]], list[str]]:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise ValueError("This PDF is password-protected. Upload an unprotected copy.")
        count = len(reader.pages)
    except PdfReadError as error:
        raise ValueError("This PDF could not be read.") from error
    if count > MAX_PAGES:
        raise ValueError(f"This PDF has {count} pages; the limit is {MAX_PAGES}. Split it first.")
    pages, warnings = [], []
    for number, page in enumerate(reader.pages, 1):
        text = (page.extract_text() or "").strip()
        if len(text) < MIN_PAGE_TEXT:
            warnings.append(f"page {number} looks scanned (no text layer): needs OCR, not read")
            continue
        pages.append((number, text))
    return pages, warnings


MAX_DOCX_XML = 40 * 1024 * 1024  # unpacked text of one Word file


def _docx(data: bytes) -> list[tuple[int, str]]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if archive.getinfo("word/document.xml").file_size > MAX_DOCX_XML:
                raise ValueError("This Word file is too large once unpacked; split it into smaller files.")
            xml = archive.read("word/document.xml").decode("utf-8", "replace")
    except (zipfile.BadZipFile, KeyError) as error:
        raise ValueError("This Word file could not be read.") from error
    xml = re.sub(r"</w:p>", "\n", re.sub(r"<w:tab/>", "\t", xml))
    text = unescape(re.sub(r"<[^>]+>", "", xml))
    return [(1, re.sub(r"\n{3,}", "\n\n", text).strip())]


def chunk(pages: list[tuple[int, str]]) -> list[tuple[int, int, str]]:
    """(page number, ordinal, text). Splits on paragraph breaks where it can; neighbours overlap a little."""
    out: list[tuple[int, int, str]] = []
    for page_no, text in pages:
        text = re.sub(r"[ \t]+", " ", text).strip()
        start, ordinal = 0, 0
        while start < len(text):
            end = min(len(text), start + CHUNK_CHARS)
            if end < len(text):
                cut = max(text.rfind("\n\n", start, end), text.rfind(". ", start, end))
                if cut > start + CHUNK_CHARS // 2:
                    end = cut + 1
            piece = text[start:end].strip()
            if piece:
                out.append((page_no, ordinal, piece))
                ordinal += 1
            if end >= len(text):
                break
            start = max(end - OVERLAP, start + 1)
    return out
