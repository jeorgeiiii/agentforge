# SSO Login Tests

> 20 nodes · cohesion 0.15

## Key Concepts

- **test_sso.py** (27 connections) — `Hephaestus/apps/api/tests/test_sso.py`
- **test_connection_save_secret_hidden_and_rules()** (8 connections) — `Hephaestus/apps/api/tests/test_sso.py`
- **_ws()** (8 connections) — `Hephaestus/apps/api/tests/test_sso.py`
- **test_required_company_login_blocks_passwords_except_owners()** (7 connections) — `Hephaestus/apps/api/tests/test_sso.py`
- **test_sso_switched_off_means_plain_passwords()** (7 connections) — `Hephaestus/apps/api/tests/test_sso.py`
- **_add_and_verify()** (5 connections) — `Hephaestus/apps/api/tests/test_sso.py`
- **test_login_discovery()** (5 connections) — `Hephaestus/apps/api/tests/test_sso.py`
- **dns()** (4 connections) — `Hephaestus/apps/api/tests/test_sso.py`
- **sso_on()** (4 connections) — `Hephaestus/apps/api/tests/test_sso.py`
- **test_domain_claim_verify_and_dns_instructions()** (4 connections) — `Hephaestus/apps/api/tests/test_sso.py`
- **test_only_owners_manage_sso()** (4 connections) — `Hephaestus/apps/api/tests/test_sso.py`
- **fixture** (2 connections)
- **discover()** (2 connections) — `Hephaestus/apps/api/tests/test_sso.py`
- **password_login()** (2 connections) — `Hephaestus/apps/api/tests/test_sso.py`
- **fake_lookup()** (1 connections) — `Hephaestus/apps/api/tests/test_sso.py`
- **SSO step 1: company login settings, domain claims + DNS verification, login…** (1 connections) — `Hephaestus/apps/api/tests/test_sso.py`
- **SSO is paused by default (SSO_ENABLED=false); these tests switch it on.** (1 connections) — `Hephaestus/apps/api/tests/test_sso.py`
- **SSO step 2: with "require company login" on, staff can't use passwords; owners…** (1 connections) — `Hephaestus/apps/api/tests/test_sso.py`
- **SSO_ENABLED=false (the default): all SSO endpoints 404, and a "required"…** (1 connections) — `Hephaestus/apps/api/tests/test_sso.py`
- **Fake DNS: tests put TXT values into this dict, keyed by record name.** (1 connections) — `Hephaestus/apps/api/tests/test_sso.py`

## Relationships

- [Account Management Tests](Account_Management_Tests.md) (11 shared connections)
- [Core API Tests](Core_API_Tests.md) (8 shared connections)
- [SSO Connections & Domains](SSO_Connections_&_Domains.md) (5 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (3 shared connections)
- [Hash-Chained Audit Log](Hash-Chained_Audit_Log.md) (2 shared connections)
- [Company Database Connections](Company_Database_Connections.md) (2 shared connections)
- [Node Execution & Classify Tests](Node_Execution_&_Classify_Tests.md) (1 shared connections)
- [Test Fixtures & SSRF Guard](Test_Fixtures_&_SSRF_Guard.md) (1 shared connections)
- [Database Init & Seeding](Database_Init_&_Seeding.md) (1 shared connections)
- [Database Models](Database_Models.md) (1 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (1 shared connections)
- [Credentials & OAuth Routes](Credentials_&_OAuth_Routes.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/api/tests/test_sso.py`

## Audit Trail

- EXTRACTED: 63 (95%)
- INFERRED: 3 (5%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*