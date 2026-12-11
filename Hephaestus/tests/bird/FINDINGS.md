# Hephaestus on real databases: test findings and fixes

**Date:** 2026-11-19 · **Tested:** local Hephaestus (API + worker) · **AI used:** none - Hephaestus's own code builds
every query, and every answer is checked against the database read directly.

## Summary

| | First run | After the fixes |
|---|---|---|
| SQLite (11 databases) | 303 / 366 passed | **431 / 431** |
| PostgreSQL (the same data, 75 tables in one database) | 393 / 403 (run 2, first Postgres run) | **401 / 401** |

Six problems were found; **all six are fixed** with general rules (nothing tuned to this test data), each with tests
in the project's own test suites. Running the same test on PostgreSQL was essential: it found two problems SQLite hid.

| # | Problem | Severity | Fix | Where |
|---|---|---|---|---|
| 1 | A search cut off at its limit said "that's all" (`truncated: false`) | High | Asks for one row more than the limit, so "more exist" is reported | `apps/api/app/services/objects.py` |
| 2 | Column names with spaces broke every query on that table | High | Real column names (from the database's stored structure) are quoted; only other values are formulas | `objects.py` |
| 3 | Tables named like a standard concept (`loan`, `order`, `Patient`) were skipped | Medium | An empty standard concept gets the table linked to it; a type that already has data is never replaced - the table gets its own name | `apps/core/agentforge_core/discovery.py` |
| 4 | Tables without a single key column were proposed, then refused at publish | Medium | Combined keys from a composite primary key, or link columns unique together; tables with no key at all are skipped with the reason | `discovery.py`, `apps/api/app/services/discovery.py` |
| 5 | "Largest first" put empty values first on PostgreSQL | High | Empty values last on every database (`NULLS LAST`; MySQL: `(col IS NULL), col`) | `objects.py` |
| 6 | Links pointing at a column other than the target's key compared unlike values (Postgres: error; SQLite and same-type columns: **silently wrong records**) | High | Such links are not proposed; they are listed with the reason | `discovery.py` |

Also added: **paging** past the first 200 records (`next_page` marker) - see the end.

## The test data

[BIRD mini-dev](https://github.com/bird-bench/mini_dev): 11 public databases from different industries, 11k to 1M rows
each, connected read-only. The PostgreSQL copy is BIRD's own dump of the same data, loaded into a separate local
database (`bird`), all 75 tables in one schema.

| Database | Industry | Tables | Rows |
|---|---|---|---|
| financial | Banking | 8 | 1.08M |
| debit_card_specializing | Payments / fuel retail | 5 | 423k |
| california_schools | Education | 3 | 30k |
| thrombosis_prediction | Healthcare (clinical lab) | 3 | 15k |
| toxicology | Chemistry / pharma | 4 | 37k |
| formula_1 | Motorsport | 13 | 493k |
| european_football_2 | Sports stats | 7 | 223k |
| card_games | Gaming / collectibles | 6 | 803k |
| codebase_community | Online Q&A community | 8 | 741k |
| student_club | Club finance / events | 8 | 43k |
| superhero | Entertainment | 10 | 11k |

## What is tested

1. **Structure** - Discover vs the database: tables, columns, row counts, declared links, composite keys.
2. **Business objects** - the code-only proposal (no AI), added to a fresh workspace and published.
3. **Requests** - about 6 per object type, generated from real values: find with `=`, `>`, `contains`, `is_null`;
   sort + limit; get by key; count per value; follow a link. Each answer is compared with the same question asked of
   the database directly (SQLAlchemy, on SQLite and on PostgreSQL).

## Results

### Structure - no problems on either database

| | SQLite | PostgreSQL |
|---|---|---|
| Tables, columns, row counts | all match | all match |
| Declared links found | 107 / 107 | 87 / 87 (+7 found by matching names) |
| Combined keys found (fix 4) | 8 | 6 |
| Tables with no key at all | 1 (`Examination`) | 5 - the PostgreSQL dump lost some primary keys (`frpm`, `schools`, `laboratory`, `yearmonth`, `examination`) |

No rule was added to guess keys from column names (e.g. "*code"): that would fit this data, not databases in general.

### Business objects

| | Before | SQLite now | PostgreSQL now |
|---|---|---|---|
| Object types published | 63 (9 removed by hand) | **74** | **70** |
| `loan`, `order`, `Patient` | skipped | linked to the standard concepts | linked |
| Skipped with a reason | - | 1 table | 5 tables |
| Links not proposed (fix 6) | - | 32 | 28 |
| Publish errors | "needs a key property" | none | none |

The links not proposed are real problems, e.g. 25 football links `match.home_player_1 -> player` go through
`player_api_id` while the player key is `id`: following them looked up the wrong player. See "Open item" below.

### Requests

Final runs, each in a fresh workspace with all fixes:

| Request | SQLite | PostgreSQL |
|---|---|---|
| find (filters, sort, limit) | 296 / 296 | 274 / 274 |
| get (by key) | 63 / 63 | 58 / 58 |
| count (per value) | 42 / 42 | 45 / 45 |
| related (follow a link) | 30 / 30 | 24 / 24 |
| **Total** | **431 / 431** | **401 / 401** |

## Findings in detail

### 1. A cut-off search said "that's all" - fixed
The query stopped at exactly the limit, so the "one more row?" check in `data_sources.py` could never see one. A
search matching 3,946 accounts returned 200 with `truncated: false`; an agent would believe it had them all.
**Fix:** `LIMIT wanted + 1`, as `count` already did. **Tests:** `test_find_says_truncated_when_more_records_exist`.

### 2. Column names with spaces - fixed
`Academic Year` was treated as a formula and sent as `(Academic Year)`. **Fix:** a mapped value that is a real column
of that table (from the stored schema) is quoted as a name, with escaping; everything else stays a formula.
**Tests:** `test_column_names_with_spaces_are_quoted_not_run_as_expressions`.

### 3. Name clashes with standard concepts - fixed
Every workspace starts with empty standard concepts (Loans, Orders, Patients). **Fix:** an empty concept gets the
table linked to it (its labels and masks kept); a type that already holds data is never replaced - the table is
proposed under its own name (`<database>_<table>`). **Tests:** `test_a_table_fills_an_empty_standard_concept...`,
`test_a_type_that_already_holds_data_is_never_replaced...`.

### 4. Tables identified by several columns - fixed
**Fix:** Discover reports `key_columns` from a composite primary key, or - with no primary key - the table's link
columns if they are unique together in a sample. The proposal makes a combined `row_key` property (a formula built only
from real, quoted columns; anything else is rejected as invented). A table with no key at all is skipped with the
reason instead of being proposed and refused at publish. **Tests:** `test_a_table_identified_by_columns_together...`,
`test_a_table_with_no_key_at_all_is_skipped...`, `test_an_altered_combined_key_is_rejected_as_invented`.

### 5. Empty values first in "largest first" on PostgreSQL - fixed
PostgreSQL sorts NULLs first in descending order, SQLite and MySQL last - the same request gave different answers.
**Fix:** empty values last on every database. **Tests:** `test_sorting_puts_empty_values_last_on_every_database`;
PostgreSQL find requests went from 8 failures to 274 / 274.

### 6. Links to a column other than the key - fixed (by not proposing them)
Links assume they reach the target's key. `rulings.uuid -> cards.uuid` (key `cards.id`) failed on PostgreSQL and
**silently found nothing** on SQLite; links between two number columns silently found **the wrong record**. **Fix:** the
proposal only creates links that point at the target's key; others are listed with the reason. **Tests:**
`test_a_link_that_does_not_point_at_the_target_key_is_skipped_with_the_reason`.

## Paging (added)

A search returns up to the database's row limit (200 here; up to 1,000 per database, `DATA_SOURCE_MAX_ROWS`). When more
match, the answer has `truncated: true` and a `next_page` marker; asking again with `page` returns the next records.
In key order (the default) each page continues after the last key - nothing skipped or repeated. With a custom sort,
pages continue by position (key as tie-breaker). Markers are encrypted (a masked key never leaks) and only work for
the same type and sort. Available in the API, AI agents' Business objects tool and the Claude MCP tool. Count is
exact over all rows and needs no paging. **Tests:** three `test_paging_*` / `test_page_markers_*` tests.

## Open item

Links that point at a second unique column (e.g. `player_api_id`) are now safely left out. Supporting them properly
(a link that names the target column) would bring those 28-32 useful links back; it touches the five places links
are followed (object look-ups, graph search copy, app pages, connections), so it is left as a later improvement.

## How to reproduce

Scripts in `Hephaestus/tests/bird/`; run with the API's Python (`apps/api/.venv`), the local API on `:8000`,
`DATA_SOURCES_ALLOW_SQLITE=true` in `.env`, and the BIRD mini-dev files. For PostgreSQL, load BIRD's dump into a
separate database first (see the PostgreSQL section of the dump folder).

```bash
python tests/bird/project_test.py setup     --target sqlite|postgres   # a fresh workspace + the databases
python tests/bird/project_test.py structure --target ...
python tests/bird/project_test.py ontology  --target ...
python tests/bird/project_test.py requests  --target ...               # ~20 min each (API rate limit)
```

Results: `C:\Users\princ\bird-data\project_results_<target>.jsonl`; earlier runs in `old_runs\`.

## Appendix: why "AI never writes SQL" is the right rule

A separate test, outside Hephaestus, asked Groq's `openai/gpt-oss-120b` (the model Hephaestus uses) to write SQL for
55 BIRD questions: **14 / 55 right (25%)** with table and column names only, **31 / 55 (56%)** with BIRD's official
hints. None of the wrong queries crashed - all returned believable, wrong answers. Hephaestus's rule
(`apps/core/agentforge_core/agent_rules.py`) - agents ask through Business objects and code builds the query - avoids
that whole class of error. Script: `tests/bird/sql_test.py`.
