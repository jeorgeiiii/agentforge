# Data stores, knowledge and ontology (design)

_Status: decisions taken, waiting for final review · 15 Nov 2026 · owner: Vaibhav · covers PRD B-06 to B-11 (data and knowledge) and the App builder's entities (A-03)_

## Why

Agents today read company data through one kind of connection: a read-only PostgreSQL or MySQL database the customer
already has, described by a data dictionary and masking rules. Three things are missing:

1. **Knowledge with citations (B-11).** Agents cannot answer from policies, SOPs, payer rules or scanned documents.
2. **Stores Hephaestus provides itself.** A customer without a database for a new app, analytics on files, or graph and
   vector search (the Dorados pattern) has nowhere to put it.
3. **One shared model of the business.** "Patient", "appointment", "referral" are defined three times: in the data
   dictionary, in agent prompts, and (soon) in App builder entities.

Success for the first release: the medical pilot's intake agent answers "what does the clinic need for a new Medicare
patient?" from the clinic's own reviewed policy page, quotes it with a link, and falls back to the right scanned form
when the policy page does not cover it.

## What we decided already (14–15 Nov)

- **Knowledge is OKF plus RAG, not one instead of the other.** Curated, reviewed knowledge lives as Open Knowledge Format
  bundles (Markdown files with YAML frontmatter, one mandatory field `type`); long, messy documents go through RAG on
  pgvector. Answers carry citations either way. OKF is new (v0.1 June 2026, v0.2 since), so the format sits behind one
  adapter.
- **HelixDB licence: Apache-2.0** (checked 15 Nov against the `LICENSE` file on `main`, commit `4b0982f`). It can be
  bundled. Its history (GPL-3.0, AGPL-3.0 from May 2025, Apache-2.0 from May 2026) and its query-language changes
  (HQL discontinued; SDK DSLs and an openCypher profile now) mean: pin the version, read the LICENSE of the exact
  version shipped, and keep every query behind one access layer.
- **Dorados is built separately** for 30 Nov; its HelixDB access layer and ontology model should be shaped so Hephaestus
  can adopt them afterwards.

## The four parts

### 1. Data stores (one registry, five kinds)

The existing `data_sources` registry grows from "connect a database" to "a store", each with a kind and a mode:

| Kind | Connect (customer's own) | Provision (Hephaestus creates it) | Used for |
|---|---|---|---|
| PostgreSQL | yes, today | a schema plus a least-privilege role in the deployment's own Postgres | app data, records |
| MySQL | yes, today | only if the deployment has a MySQL admin connection configured | customers on MySQL |
| pgvector | — | always provisioned (needs the `vector` extension in the deployment's Postgres) | knowledge (RAG) |
| DuckDB | upload CSV, Parquet or Excel into it | one file per store in the deployment's storage | analytics, metrics, reports |
| HelixDB | yes (server URL plus key) | a HelixDB container next to the deployment, when enabled | graph and vector search, ontology storage |

Rules that do not change: agents and apps read through the same masking, audit and permission keys
(`build.data.view` / `write` / `manage`); provisioning is `build.data.manage` (owners by default); every store belongs to
one workspace. Provisioned stores are dropped only after a confirmation that names the store, and are kept until the
retention job purges them (same as deleted workspaces).

HelixDB is reached only through **named queries** written by a builder and saved on the store (read-only by default,
parameters bound, never free text from a model). This keeps us independent of HelixDB's query-language changes.

### 2. Knowledge bases (OKF plus RAG)

A knowledge base belongs to a workspace and has two halves:

- **Curated pages (OKF).** Markdown pages with frontmatter (`type`, `title`, `links`, `owner`, `reviewed_at`,
  `sensitivity`). Edited in Hephaestus or imported and exported as an OKF bundle (zip or git folder). Every change is
  a version; a page is used by agents only after a reviewer approves it. Read whole, not chunked.
- **Documents (RAG).** Uploaded files (PDF, Word, scans through the existing document reader) are split, embedded and
  stored in pgvector with their page numbers. Never edited; replaced by uploading a new version.

A new **Knowledge** block for agents (and a knowledge source for the App builder later) answers in two steps:
1. find curated pages by title, type and links (cheap, exact);
2. search documents only for what the pages do not cover;
and returns passages with citations (page title and version, or file, page number and passage). The agent must quote
from them; the run trace keeps what was retrieved.

Embeddings are the sensitive part: document text leaves the deployment when it is embedded. Default: a **local
embedding model** in the worker for documents marked sensitive; a provider model only where a data agreement (BAA)
exists, enforced by the same sensitive-data check that guards AI blocks today.

### 3. Ontology

The ontology is Hephaestus's own model of the business: **object types** (properties, key, sensitivity), **link types**
(between object types) and, later, **actions** (an approved way to change an object, which the App builder's
lifecycles will use). It is stored in Hephaestus's database, versioned, and edited by owners.

Each object type is **mapped** to where its data lives: a table in a connected or provisioned database, a HelixDB node
label, or a DuckDB table. From there:
- the data dictionary's "business concepts" become a view of the ontology (the existing 38 concepts become the starting
  ontology, so nothing is lost);
- agents ask for "patients with an open referral" by object and link names, and the store layer turns that into SQL or
  a HelixDB named query;
- the ontology exports as an OKF bundle (one page per object type) so agents and people read the same definitions;
- the App builder's entities (A-03) are object types: a table or form block can be bound to an object type instead of a
  saved query.

### 4. Security and governance

- New permission keys: `build.knowledge.view`, `build.knowledge.edit`, `build.knowledge.review`,
  `build.ontology.edit`; provisioning stays `build.data.manage`.
- Masking rules attach to ontology properties, so they follow the data into every store.
- Knowledge pages and documents carry a sensitivity; sensitive ones need the same AI-provider agreement as sensitive
  data, and never leave the deployment for embedding without one.
- Everything is audited: provisioning, imports, page approvals, every retrieval (which pages and passages, never the
  question's personal data).
- The route-security test covers every new route from day one.

## Delivery in four slices (each usable on its own)

1. **Knowledge: OKF pages and document RAG** with the Knowledge block, citations, review, local embeddings, pgvector
   in the Postgres image. (B-11; most value for the medical pilot.)
2. **Provisioned PostgreSQL and DuckDB** (create, import files, use from agents and apps).
3. **Ontology** on top of the data dictionary, mapped to stores, exported as OKF, bound in the App builder (A-03).
4. **HelixDB** connector and provisioned container, named queries, ontology objects stored as graph nodes — adopting the
   Dorados access layer where it fits.

## Decisions (15 Nov, from Vaibhav)

1. **Provisioning** means Hephaestus creates a schema and a least-privilege role **inside its own Postgres**. One
   database, one backup. Connecting to customer databases stays as it is.
2. **Embeddings for patient documents** use a **local model in the worker**; no document text leaves the deployment.
   A provider model may be added later for non-sensitive knowledge bases, only where a data agreement exists.
3. **Order:** slice 1 (knowledge: OKF pages plus document RAG) first, then provisioned Postgres and DuckDB, then the
   ontology, then HelixDB.

## Decisions (15 Nov, ontology, from Vaibhav)

4. **Split:** slice 3a is the ontology model, its editor, the agents' Objects block and the OKF export; slice 3b binds
   App builder entities (A-03) and adds actions.
5. **Draft, then publish:** one ontology per workspace; edits are a draft; agents and apps use the published version;
   versions are kept and can be rolled back, like apps.
6. **The ontology replaces the data dictionary's concepts.** Existing mappings are copied into the ontology on upgrade;
   from then on the dictionary's `concepts` are written by publishing the ontology and are read-only in the dictionary
   editor.

## Decisions (15 Nov, ontology slice 3b, from Vaibhav)

7. **Actions:** the owner decides per action whether it runs at once or needs an approver's yes; approval goes
   through a request with a preview (before → after) and the change history, like Update records.
8. **Blocks:** an object table, a record detail with its links, and a form that runs an action.
9. **Where actions write:** Hephaestus stores always; a company's own database only when the owner added a write
   login and listed the table and columns as writable (as for Update records today).
