# Production Settings Checks

> 22 nodes · cohesion 0.18

## Key Concepts

- **test_production.py** (15 connections) — `Hephaestus/apps/api/tests/test_production.py`
- **production.py** (13 connections) — `Hephaestus/apps/api/app/services/production.py`
- **review_settings()** (13 connections) — `Hephaestus/apps/api/app/services/production.py`
- **check_production_settings()** (11 connections) — `Hephaestus/apps/api/app/services/production.py`
- **Settings** (10 connections) — `Hephaestus/apps/api/app/config.py`
- **_settings()** (8 connections) — `Hephaestus/apps/api/tests/test_production.py`
- **test_each_unsafe_setting_blocks_startup()** (4 connections) — `Hephaestus/apps/api/tests/test_production.py`
- **_is_local_or_plain_http()** (3 connections) — `Hephaestus/apps/api/app/services/production.py`
- **Report** (3 connections) — `Hephaestus/apps/api/app/services/production.py`
- **test_memory_url_refused_in_production()** (3 connections) — `Hephaestus/apps/api/tests/test_helix.py`
- **test_all_blockers_are_listed_at_once_and_warnings_are_soft()** (3 connections) — `Hephaestus/apps/api/tests/test_production.py`
- **test_development_never_blocks()** (3 connections) — `Hephaestus/apps/api/tests/test_production.py`
- **test_safe_production_settings_pass_without_warnings()** (3 connections) — `Hephaestus/apps/api/tests/test_production.py`
- **.cors_origin_list()** (2 connections) — `Hephaestus/apps/api/app/config.py`
- **BaseSettings** (1 connections)
- **Production safety checks: refuse to start with settings that are only OK on a…** (1 connections) — `Hephaestus/apps/api/app/services/production.py`
- **True for http:// links and links to this machine - they don't work for real…** (1 connections) — `Hephaestus/apps/api/app/services/production.py`
- **Checks the settings without side effects (easy to test). Messages name the env…** (1 connections) — `Hephaestus/apps/api/app/services/production.py`
- **Called at startup. In production, raises RuntimeError listing every blocker.** (1 connections) — `Hephaestus/apps/api/app/services/production.py`
- **parametrize** (1 connections)
- **Production readiness: startup safety checks, security headers, health/readiness…** (1 connections) — `Hephaestus/apps/api/tests/test_production.py`
- **test_security_headers_and_probes()** (1 connections) — `Hephaestus/apps/api/tests/test_production.py`

## Relationships

- [HelixDB Store Tests](HelixDB_Store_Tests.md) (5 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (4 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (3 shared connections)
- [Core API Tests](Core_API_Tests.md) (2 shared connections)
- [HelixDB Graph Sync](HelixDB_Graph_Sync.md) (1 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (1 shared connections)
- [Credentials & OAuth Routes](Credentials_&_OAuth_Routes.md) (1 shared connections)
- [Test Fixtures & SSRF Guard](Test_Fixtures_&_SSRF_Guard.md) (1 shared connections)
- [Database Readiness Tests](Database_Readiness_Tests.md) (1 shared connections)
- [Security Headers Tests](Security_Headers_Tests.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/api/app/config.py`
- `Hephaestus/apps/api/app/services/production.py`
- `Hephaestus/apps/api/tests/test_helix.py`
- `Hephaestus/apps/api/tests/test_production.py`

## Audit Trail

- EXTRACTED: 58 (95%)
- INFERRED: 3 (5%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*