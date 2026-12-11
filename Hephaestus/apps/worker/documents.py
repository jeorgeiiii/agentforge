"""#2 Read documents - turning file bytes into text pages (no AI here).

PDF  -> text per page with pypdf; pages with (almost) no text are scans -> rendered to PNG (pypdfium2) for OCR
Word -> .docx text straight from its XML (no extra library)
Images / faxes (PNG, JPEG, TIFF incl. multi-page fax TIFFs) -> PNG pages for OCR (Pillow)
Plain text / CSV / HTML -> as is
"""

from __future__ import annotations

import base64
import io
import re
import zipfile
from dataclasses import dataclass, field
from html import unescape

MAX_BYTES = 25 * 1024 * 1024
MAX_PAGES = 100
MIN_TEXT_CHARS = 25  # a PDF page with less real text than this is treated as a scan
RENDER_SCALE = 2.0   # ~144 dpi - readable for OCR, small enough to send
MAX_IMAGE_SIDE = 2000


@dataclass
class Page:
    number: int
    text: str = ""
    image_png: bytes | None = None  # set when the page needs OCR
    method: str = "text"            # text | ocr | ocr_skipped


@dataclass
class Document:
    kind: str
    pages: list[Page] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def detect_kind(data: bytes, mime: str = "", name: str = "") -> str:
    lower = name.lower()
    if data[:5] == b"%PDF-" or mime == "application/pdf":
        return "pdf"
    if data[:4] == b"PK\x03\x04" and (lower.endswith(".docx") or "wordprocessingml" in mime):
        return "docx"
    if data[:8] == b"\x89PNG\r\n\x1a\n" or data[:3] == b"\xff\xd8\xff" or data[:4] in (b"II*\x00", b"MM\x00*") \
            or mime.startswith("image/"):
        return "image"
    if mime.startswith("text/") or lower.endswith((".txt", ".csv", ".md", ".html", ".htm", ".json", ".xml")):
        return "text"
    raise ValueError(f"Can't read this kind of file ({mime or 'unknown type'}). Use PDF, Word (.docx), an image "
                     "(PNG, JPEG, TIFF fax) or a text file.")


def _png(image) -> bytes:
    from PIL import Image

    image = image.convert("L") if image.mode not in ("L", "RGB") else image  # faxes: 1-bit -> greyscale
    if max(image.size) > MAX_IMAGE_SIDE:
        image.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE), Image.LANCZOS)
    out = io.BytesIO()
    image.save(out, format="PNG", optimize=True)
    return out.getvalue()


def _pdf(data: bytes, ocr: str) -> Document:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise ValueError("This PDF is password-protected - save an unlocked copy and try again.")
        texts = [(page.extract_text() or "") for page in reader.pages[:MAX_PAGES]]
    except PdfReadError as error:
        raise ValueError(f"This PDF could not be read ({error}).") from error
    document = Document("pdf", [Page(i + 1, t.strip()) for i, t in enumerate(texts)])
    if len(reader.pages) > MAX_PAGES:
        document.warnings.append(f"only the first {MAX_PAGES} of {len(reader.pages)} pages were read")
    scans = [p for p in document.pages if ocr == "always" or len(re.sub(r"\s", "", p.text)) < MIN_TEXT_CHARS]
    if scans and ocr != "off":
        import pypdfium2 as pdfium

        pdf = pdfium.PdfDocument(data)
        try:
            for page in scans:
                bitmap = pdf[page.number - 1].render(scale=RENDER_SCALE)
                page.image_png, page.method = _png(bitmap.to_pil()), "ocr"
        finally:
            pdf.close()
    elif scans:
        for page in scans:
            page.method = "ocr_skipped"
    return document


def _images(data: bytes) -> Document:
    from PIL import Image, ImageSequence, UnidentifiedImageError

    try:
        image = Image.open(io.BytesIO(data))
        frames = [_png(frame.copy()) for frame in list(ImageSequence.Iterator(image))[:MAX_PAGES]]
    except (UnidentifiedImageError, OSError) as error:
        raise ValueError("This image could not be opened.") from error
    return Document("image", [Page(i + 1, "", png, "ocr") for i, png in enumerate(frames)])


def _docx(data: bytes) -> Document:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            xml = archive.read("word/document.xml").decode("utf-8", "replace")
    except (zipfile.BadZipFile, KeyError) as error:
        raise ValueError("This Word file could not be read.") from error
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab/>", "\t", xml)
    text = unescape(re.sub(r"<[^>]+>", "", xml))
    return Document("docx", [Page(1, re.sub(r"\n{3,}", "\n\n", text).strip())])


def _text(data: bytes, name: str) -> Document:
    text = data.decode("utf-8", "replace")
    if name.lower().endswith((".html", ".htm")):
        text = unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style).*?</\1>", "", text)))
    return Document("text", [Page(1, text.strip())])


def read(data: bytes, mime: str = "", name: str = "", ocr: str = "auto") -> Document:
    """ocr: auto (scanned pages only) | always (every page, e.g. mixed handwriting) | off."""
    if not data:
        raise ValueError("The file is empty.")
    if len(data) > MAX_BYTES:
        raise ValueError(f"The file is {len(data) // (1024 * 1024)} MB; the limit is {MAX_BYTES // (1024 * 1024)} MB.")
    kind = detect_kind(data, mime, name)
    if kind == "pdf":
        return _pdf(data, ocr)
    if kind == "image":
        document = _images(data)
        if ocr == "off":
            for page in document.pages:
                page.method, page.image_png = "ocr_skipped", None
        return document
    return _docx(data) if kind == "docx" else _text(data, name)


def data_url(png: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(png).decode()
