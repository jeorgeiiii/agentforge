# Document Text Extraction

> 42 nodes · cohesion 0.10

## Key Concepts

- **io** (28 connections)
- **test_read_document_node.py** (24 connections) — `Hephaestus/apps/worker/tests/test_read_document_node.py`
- **documents.py** (19 connections) — `Hephaestus/apps/worker/documents.py`
- **zipfile** (13 connections)
- **read()** (12 connections) — `Hephaestus/apps/worker/documents.py`
- **knowledge_text.py** (9 connections) — `Hephaestus/apps/api/app/services/knowledge_text.py`
- **extract_pages()** (8 connections) — `Hephaestus/apps/api/app/services/knowledge_text.py`
- **_docx()** (7 connections) — `Hephaestus/apps/worker/documents.py`
- **_pdf()** (7 connections) — `Hephaestus/apps/worker/documents.py`
- **Document** (6 connections) — `Hephaestus/apps/worker/documents.py`
- **_images()** (6 connections) — `Hephaestus/apps/worker/documents.py`
- **Page** (6 connections) — `Hephaestus/apps/worker/documents.py`
- **make_pdf()** (6 connections) — `Hephaestus/apps/worker/tests/test_read_document_node.py`
- **_run()** (6 connections) — `Hephaestus/apps/worker/tests/test_read_document_node.py`
- **setup()** (6 connections) — `Hephaestus/apps/worker/tests/test_read_document_node.py`
- **_docx()** (5 connections) — `Hephaestus/apps/api/app/services/knowledge_text.py`
- **_text()** (5 connections) — `Hephaestus/apps/worker/documents.py`
- **_png()** (4 connections) — `Hephaestus/apps/worker/documents.py`
- **test_fax_tiff_pages_and_word_files()** (4 connections) — `Hephaestus/apps/worker/tests/test_read_document_node.py`
- **_pdf()** (3 connections) — `Hephaestus/apps/api/app/services/knowledge_text.py`
- **data_url()** (3 connections) — `Hephaestus/apps/worker/documents.py`
- **make_fax_tiff()** (3 connections) — `Hephaestus/apps/worker/tests/test_read_document_node.py`
- **test_fields_must_be_backed_by_the_document()** (3 connections) — `Hephaestus/apps/worker/tests/test_read_document_node.py`
- **test_pdf_text_pages_and_scanned_pages_are_told_apart()** (3 connections) — `Hephaestus/apps/worker/tests/test_read_document_node.py`
- **test_scanned_fax_is_read_by_the_vision_model()** (3 connections) — `Hephaestus/apps/worker/tests/test_read_document_node.py`
- *... and 17 more nodes in this community*

## Relationships

- [Data Cleaning Blocks](Data_Cleaning_Blocks.md) (7 shared connections)
- [Knowledge Base Service](Knowledge_Base_Service.md) (7 shared connections)
- [Knowledge Tests & Env Config](Knowledge_Tests_&_Env_Config.md) (6 shared connections)
- [Worker Activities & Connectors](Worker_Activities_&_Connectors.md) (5 shared connections)
- [Node Execution & Classify Tests](Node_Execution_&_Classify_Tests.md) (5 shared connections)
- [HIPAA Access Reports](HIPAA_Access_Reports.md) (4 shared connections)
- [Managed Data Stores](Managed_Data_Stores.md) (4 shared connections)
- [SSH Tunnels](SSH_Tunnels.md) (3 shared connections)
- [Credentials & OAuth Routes](Credentials_&_OAuth_Routes.md) (2 shared connections)
- [Database Models](Database_Models.md) (2 shared connections)
- [MFA & Signed Downloads](MFA_&_Signed_Downloads.md) (2 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (2 shared connections)

## Source Files

- `Hephaestus/apps/api/app/services/knowledge_text.py`
- `Hephaestus/apps/api/tests/test_knowledge.py`
- `Hephaestus/apps/worker/documents.py`
- `Hephaestus/apps/worker/tests/test_read_document_node.py`

## Audit Trail

- EXTRACTED: 136 (97%)
- INFERRED: 4 (3%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*