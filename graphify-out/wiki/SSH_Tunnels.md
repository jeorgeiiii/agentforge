# SSH Tunnels

> 46 nodes · cohesion 0.08

## Key Concepts

- **tunnels.py** (34 connections) — `Hephaestus/apps/api/app/services/tunnels.py`
- **test_ssh_tunnel.py** (31 connections) — `Hephaestus/apps/api/tests/test_ssh_tunnel.py`
- **generate_key_token()** (14 connections) — `Hephaestus/apps/api/app/services/tunnels.py`
- **open_route()** (13 connections) — `Hephaestus/apps/api/app/services/tunnels.py`
- **private_key_from_token()** (13 connections) — `Hephaestus/apps/api/app/services/tunnels.py`
- **clean_ssh()** (10 connections) — `Hephaestus/apps/api/app/services/tunnels.py`
- **public_view()** (8 connections) — `Hephaestus/apps/api/app/services/tunnels.py`
- **_check_bastion_address()** (7 connections) — `Hephaestus/apps/api/app/services/tunnels.py`
- **fingerprint()** (7 connections) — `Hephaestus/apps/api/app/services/tunnels.py`
- **_transport()** (7 connections) — `Hephaestus/apps/api/app/services/tunnels.py`
- **bastion()** (7 connections) — `Hephaestus/apps/api/tests/test_ssh_tunnel.py`
- **socket** (7 connections)
- **Any** (6 connections)
- **_Bastion** (6 connections) — `Hephaestus/apps/api/tests/test_ssh_tunnel.py`
- **test_the_tunnel_reaches_a_database_only_the_bastion_can_see()** (6 connections) — `Hephaestus/apps/api/tests/test_ssh_tunnel.py`
- **test_a_different_bastion_host_key_is_refused()** (5 connections) — `Hephaestus/apps/api/tests/test_ssh_tunnel.py`
- **test_a_key_the_bastion_does_not_know_is_refused()** (5 connections) — `Hephaestus/apps/api/tests/test_ssh_tunnel.py`
- **test_production_refuses_a_bastion_on_a_private_address()** (5 connections) — `Hephaestus/apps/api/tests/test_ssh_tunnel.py`
- **test_settings_are_checked_and_the_private_key_is_never_shown()** (5 connections) — `Hephaestus/apps/api/tests/test_ssh_tunnel.py`
- **_pipe()** (4 connections) — `Hephaestus/apps/api/app/services/tunnels.py`
- **_route()** (4 connections) — `Hephaestus/apps/api/tests/test_ssh_tunnel.py`
- **public_key()** (3 connections) — `Hephaestus/apps/api/app/services/tunnels.py`
- **serve_ssh()** (3 connections) — `Hephaestus/apps/api/tests/test_ssh_tunnel.py`
- **test_the_key_endpoint_is_for_owners_and_never_returns_the_private_key()** (3 connections) — `Hephaestus/apps/api/tests/test_ssh_tunnel.py`
- **serve()** (2 connections) — `Hephaestus/apps/api/app/services/tunnels.py`
- *... and 21 more nodes in this community*

## Relationships

- [Company Database Connections](Company_Database_Connections.md) (17 shared connections)
- [Settings & Rate Limiting](Settings_&_Rate_Limiting.md) (6 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (6 shared connections)
- [MFA & Signed Downloads](MFA_&_Signed_Downloads.md) (5 shared connections)
- [Managed Data Stores](Managed_Data_Stores.md) (5 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (4 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (4 shared connections)
- [Document Text Extraction](Document_Text_Extraction.md) (3 shared connections)
- [Credentials & OAuth Routes](Credentials_&_OAuth_Routes.md) (3 shared connections)
- [Core API Tests](Core_API_Tests.md) (3 shared connections)
- [File Storage & Downloads](File_Storage_&_Downloads.md) (2 shared connections)
- [Data Source Routes](Data_Source_Routes.md) (2 shared connections)

## Source Files

- `Hephaestus/apps/api/app/services/tunnels.py`
- `Hephaestus/apps/api/tests/test_ssh_tunnel.py`

## Audit Trail

- EXTRACTED: 147 (97%)
- INFERRED: 5 (3%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*