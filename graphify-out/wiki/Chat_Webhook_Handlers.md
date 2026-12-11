# Chat Webhook Handlers

> 7 nodes · cohesion 0.33

## Key Concepts

- **handle_incoming_webhook()** (7 connections) — `Hephaestus/apps/api/app/routes/public_triggers.py`
- **handle_chat_message()** (5 connections) — `Hephaestus/apps/api/app/routes/public_triggers.py`
- **_read_body()** (5 connections) — `Hephaestus/apps/api/app/routes/public_triggers.py`
- **Request** (2 connections)
- **Session** (2 connections)
- **api_route** (1 connections)
- **post** (1 connections)

## Relationships

- [Triggers & Run Starting](Triggers_&_Run_Starting.md) (3 shared connections)
- [API Auth Dependencies](API_Auth_Dependencies.md) (3 shared connections)
- [Hephaestus API Routes](Hephaestus_API_Routes.md) (1 shared connections)
- [Object Explorer & Service Errors](Object_Explorer_&_Service_Errors.md) (1 shared connections)
- [Role Templates & FHIR Simulator](Role_Templates_&_FHIR_Simulator.md) (1 shared connections)

## Source Files

- `Hephaestus/apps/api/app/routes/public_triggers.py`

## Audit Trail

- EXTRACTED: 15 (94%)
- INFERRED: 1 (6%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [index](index.md) to navigate.*