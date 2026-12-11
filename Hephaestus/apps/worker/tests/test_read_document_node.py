"""#2 Read document: real PDF / fax TIFF / Word files, a fake AI for scanned pages and field extraction."""

import io
import json
import sys
import zipfile
from pathlib import Path

import httpx
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import activities  # noqa: E402
import documents  # noqa: E402
from activities import execute_node  # noqa: E402

pytestmark = pytest.mark.asyncio
REFERRAL = "Referral for Jane Doe DOB 01/02/1980 from Dr Smith, reason: chest pain"


def make_pdf(page_texts: list[str]) -> bytes:
    """A real PDF; an empty string makes a page with no text (like a scan)."""
    objects = ["<</Type/Catalog/Pages 2 0 R>>", ""]
    kids = []
    for text in page_texts:
        page_id, content_id = len(objects) + 1, len(objects) + 2
        kids.append(f"{page_id} 0 R")
        stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET" if text else ""
        objects.append(f"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents {content_id} 0 R"
                       f"/Resources<</Font<</F1 {len(page_texts) * 2 + 3} 0 R>>>>>>")
        objects.append(f"<</Length {len(stream)}>>stream\n{stream}\nendstream")
    objects[1] = f"<</Type/Pages/Kids[{' '.join(kids)}]/Count {len(kids)}>>"
    objects.append("<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>")
    out, offsets = io.BytesIO(), []
    out.write(b"%PDF-1.4\n")
    for number, body in enumerate(objects, 1):
        offsets.append(out.tell())
        out.write(f"{number} 0 obj{body}endobj\n".encode())
    xref = out.tell()
    out.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets:
        out.write(f"{offset:010d} 00000 n \n".encode())
    out.write(f"trailer<</Size {len(objects) + 1}/Root 1 0 R>>\nstartxref\n{xref}\n%%EOF".encode())
    return out.getvalue()


def make_fax_tiff(pages: int) -> bytes:
    frames = [Image.new("1", (800, 1000), 1) for _ in range(pages)]
    out = io.BytesIO()
    frames[0].save(out, format="TIFF", save_all=True, append_images=frames[1:], compression="group4")
    return out.getvalue()


def make_docx(paragraphs: list[str]) -> bytes:
    body = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr("word/document.xml", f'<w:document xmlns:w="x"><w:body>{body}</w:body></w:document>')
    return out.getvalue()


# ----------------------------------------------------------------------- file reading (no AI)

def test_pdf_text_pages_and_scanned_pages_are_told_apart():
    doc = documents.read(make_pdf([REFERRAL, ""]), "application/pdf", "referral.pdf")
    assert doc.kind == "pdf" and [p.method for p in doc.pages] == ["text", "ocr"]
    assert "Jane Doe" in doc.pages[0].text and doc.pages[1].image_png.startswith(b"\x89PNG")


def test_fax_tiff_pages_and_word_files():
    fax = documents.read(make_fax_tiff(3), "image/tiff", "fax.tif")
    assert fax.kind == "image" and len(fax.pages) == 3 and all(p.image_png for p in fax.pages)
    word = documents.read(make_docx(["Discharge summary", "Follow up in 2 weeks"]), "", "summary.docx")
    assert word.pages[0].text == "Discharge summary\nFollow up in 2 weeks"


def test_unreadable_files_are_explained():
    with pytest.raises(ValueError, match="Can't read this kind of file"):
        documents.read(b"\x00\x01binary", "application/octet-stream", "x.bin")
    with pytest.raises(ValueError, match="empty"):
        documents.read(b"", "application/pdf")


# ----------------------------------------------------------------------- the block, with a fake AI

@pytest.fixture
def setup(monkeypatch):
    state = {"file": b"", "mime": "", "calls": [], "fields": {}}

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        state["calls"].append(body)
        content = body["messages"][-1]["content"]
        if isinstance(content, list):  # an image page -> OCR
            answer = "FAX COVER - Patient: Omar Haddad\nMRN 55102 [unreadable]"
        else:
            answer = json.dumps({"fields": state["fields"], "notes": ""})
        return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": answer},
                                                      "finish_reason": "stop"}],
                                         "usage": {"prompt_tokens": 50, "completion_tokens": 20}})

    async def fake_api(method, path, json=None, timeout=10):
        return {"type": "api_key", "data": {"api_key": "sk-test"}}

    async def fake_file(ref, workflow_id):
        return state["file"], state["mime"]

    async def public_ok(url):
        return None

    monkeypatch.setattr(activities, "_llm_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(activities.api_client, "call", fake_api)
    monkeypatch.setattr(activities, "read_file_ref", fake_file)
    monkeypatch.setattr(activities, "validate_public_http_url", public_ok)
    return state


def _run(config):
    return execute_node({"node": {"id": "r", "type": "read_document", "config": {"file": 7, **config}},
                         "input": None, "run_input": {}, "run": {"workflow_id": "wf-r"}})


async def test_text_pdf_needs_no_ai(setup):
    setup["file"], setup["mime"] = make_pdf([REFERRAL]), "application/pdf"
    out = (await _run({}))["outputs"]["main"]
    assert "Jane Doe" in out["text"] and out["warnings"] == [] and setup["calls"] == []


async def test_scanned_fax_is_read_by_the_vision_model(setup):
    setup["file"], setup["mime"] = make_fax_tiff(2), "image/tiff"
    out = (await _run({"model": "m", "vision_model": "vision-m", "credential_id": 1}))["outputs"]["main"]
    assert [p["method"] for p in out["pages"]] == ["ocr", "ocr"] and "--- page 2 ---" in out["text"]
    assert all(c["model"] == "vision-m" for c in setup["calls"])
    image = setup["calls"][0]["messages"][0]["content"][1]["image_url"]["url"]
    assert image.startswith("data:image/png;base64,")
    assert "2 part(s) could not be read" in out["warnings"][0] and out["needs_attention"]


async def test_scans_without_an_ai_model_are_reported_not_guessed(setup):
    setup["file"], setup["mime"] = make_pdf([REFERRAL, ""]), "application/pdf"
    out = (await _run({}))["outputs"]["main"]
    assert out["pages"][1]["method"] == "ocr_skipped"
    assert "1 scanned page(s) were not read" in out["warnings"][0]


async def test_fields_must_be_backed_by_the_document(setup):
    setup["file"], setup["mime"] = make_pdf([REFERRAL]), "application/pdf"
    setup["fields"] = {
        "patient_name": {"value": "Jane Doe", "quote": "Referral for Jane Doe"},
        "date_of_birth": {"value": "01/02/1980", "quote": "DOB 01/02/1980"},
        "referring_doctor": {"value": "Dr John Smith", "quote": "from Dr John Smith"},  # 'John' is invented
        "insurance_id": {"value": None, "quote": None},
    }
    out = (await _run({"action": "extract", "model": "m", "credential_id": 1,
                       "fields": ["patient_name", "date_of_birth", "referring_doctor", "insurance_id"]}))["outputs"]["main"]
    assert out["values"] == {"patient_name": "Jane Doe", "date_of_birth": "01/02/1980",
                             "referring_doctor": "Dr John Smith", "insurance_id": None}
    assert out["fields"]["patient_name"]["verified"] and not out["fields"]["referring_doctor"]["verified"]
    assert any("referring_doctor" in w for w in out["warnings"]) and any("insurance_id" in w for w in out["warnings"])
    assert "<document>" in setup["calls"][0]["messages"][1]["content"]  # the document is fenced as data
