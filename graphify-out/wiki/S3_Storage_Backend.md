# S3 Storage Backend

> 18 nodes · cohesion 0.11

## Key Concepts

- **S3Storage** (13 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **StorageBackend** (11 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **.__init__()** (3 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **.get()** (2 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **.presigned_get()** (2 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **AWS S3 or any S3-compatible service (Cloudflare R2, MinIO, Backblaze B2, ...).** (1 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **.delete()** (1 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **.exists()** (1 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **.presigned_put()** (1 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **.put()** (1 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **.size()** (1 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **.delete()** (1 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **.exists()** (1 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **.get()** (1 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **.presigned_get()** (1 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **.presigned_put()** (1 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **.put()** (1 connections) — `Hephaestus/apps/api/app/services/storage.py`
- **.size()** (1 connections) — `Hephaestus/apps/api/app/services/storage.py`

## Relationships

- [MFA & Signed Downloads](MFA_&_Signed_Downloads.md) (4 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (3 shared connections)
- [File Storage & Downloads](File_Storage_&_Downloads.md) (2 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/api/app/services/storage.py`

## Audit Trail

- EXTRACTED: 26 (96%)
- INFERRED: 1 (4%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*