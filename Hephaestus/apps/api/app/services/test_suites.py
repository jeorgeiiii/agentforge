"""Auto test questions (step 4): generate from the published Ontology + the company's data, run, grade by code.

Samples are read through data_sources.run_query - the same masked read path agents use - so expected answers are what
an agent can legitimately see. Privacy questions are graded by reading the one raw value server-side (unmasked) and
checking it is NOT in the answer; the raw value is never stored, returned or logged. Questions and grading:
agentforge_core/test_questions.py.
"""

from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from agentforge_core.test_questions import MAX_BUDGET, generate, grade

from ..models import DataSourceRecord, GraphRecord, RunRecord, TestRunRecord, TestSuiteRecord
from .common import NotFound, ServiceError, now_utc
from .data_sources import run_query
from .ontology import ensure_for_workspace, published_definition
from .permissions import require

PLAIN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)?$")
SAMPLE_ROWS, MAX_FILTER_PROPS = 20, 6
PRIORITY_ORDER = ("critical", "high", "normal", "low")


def _mapping(db: Session, workspace_id: int, entry: dict[str, Any]) -> tuple[DataSourceRecord, dict[str, Any]] | None:
    for mapping in entry.get("mappings") or []:
        source = db.get(DataSourceRecord, mapping.get("data_source_id"))
        if source and source.workspace_id == workspace_id and source.deleted_at is None and PLAIN.match(mapping["table"]):
            return source, mapping
    return None


def _where(mapping: dict[str, Any]) -> str:
    return f" WHERE {mapping['where']}" if mapping.get("where") else ""


def _sample(db: Session, workspace_id: int, entry: dict[str, Any]) -> dict[str, Any] | None:
    found = _mapping(db, workspace_id, entry)
    key = entry.get("key")
    if not found or not key:
        return None
    source, mapping = found
    columns = {p: c for p, c in (mapping.get("columns") or {}).items() if PLAIN.match(str(c)) and p in entry["properties"]}
    if key not in columns:
        return None
    table, where = mapping["table"], _where(mapping)
    count = run_query(source, f"SELECT count(*) AS n FROM {table}{where}")["rows"][0]["n"]
    selected = ", ".join(dict.fromkeys(columns.values()))
    rows = run_query(source, f"SELECT {selected} FROM {table}{where} ORDER BY {columns[key]} LIMIT {SAMPLE_ROWS}")["rows"]
    by_column = {c: p for p, c in columns.items()}
    value_counts: dict[str, list[list[Any]]] = {}
    plain_props = [p for p, info in entry["properties"].items()
                   if p in columns and p != key and not info.get("mask") and info.get("type") in ("text", "boolean", "number")]
    for prop in plain_props[:MAX_FILTER_PROPS]:
        column = columns[prop]
        try:
            counted = run_query(source, f"SELECT {column}, count(*) AS n FROM {table}{where} GROUP BY {column} "
                                        f"ORDER BY n DESC LIMIT 5")["rows"]
        except ServiceError:
            continue
        value_counts[prop] = [[r.get(column), r.get("n")] for r in counted]
    return {"count": int(count or 0), "rows": [{by_column[c]: v for c, v in r.items() if c in by_column} for r in rows],
            "value_counts": value_counts}


def generate_suite(db: Session, user_id: int | None, workspace_id: int, budget: Any) -> dict[str, Any]:
    require(db, user_id, workspace_id, "build.ontology.edit")
    record = ensure_for_workspace(db, workspace_id)
    ontology = published_definition(db, record)
    if not ontology:
        raise ServiceError("Publish the Ontology first: tests are built from the published version.", 409)
    try:
        budget = max(3, min(int(budget or 20), MAX_BUDGET))
    except (TypeError, ValueError):
        budget = 20
    samples, problems = {}, []
    for name, entry in (ontology.get("types") or {}).items():
        try:
            sample = _sample(db, workspace_id, entry)
        except ServiceError as error:
            problems.append(f"{name}: {error.message[:150]}")
            continue
        if sample:
            samples[name] = sample
    questions = generate(ontology, samples, budget)
    if not questions:
        raise ServiceError("No questions could be made: map at least one object type with a key to a database "
                           "that has rows. " + " ".join(problems[:3]), 422)
    suite = TestSuiteRecord(workspace_id=workspace_id, ontology_version=record.published_version, budget=budget,
                            questions=questions, created_by=user_id, created_at=now_utc())
    db.add(suite)
    db.commit()
    return {**suite_to_dict(suite), "problems": problems}


def suite_to_dict(suite: TestSuiteRecord) -> dict[str, Any]:
    by_priority = {p: sum(1 for q in suite.questions if q["priority"] == p) for p in PRIORITY_ORDER}
    return {"id": suite.id, "workspace_id": suite.workspace_id, "ontology_version": suite.ontology_version,
            "budget": suite.budget, "questions": suite.questions, "by_priority": by_priority,
            "created_at": suite.created_at.isoformat() if suite.created_at else None}


def _suite(db: Session, user_id: int | None, suite_id: int, permission: str) -> TestSuiteRecord:
    suite = db.get(TestSuiteRecord, suite_id)
    if suite is None:
        raise NotFound("Test suite not found.")
    require(db, user_id, suite.workspace_id, permission)
    return suite


def list_suites(db: Session, user_id: int | None, workspace_id: int) -> list[dict[str, Any]]:
    require(db, user_id, workspace_id, "build.ontology.view")
    suites = db.scalars(select(TestSuiteRecord).where(TestSuiteRecord.workspace_id == workspace_id)
                        .order_by(TestSuiteRecord.id.desc()).limit(20))
    return [suite_to_dict(s) for s in suites]


async def run_suite(db: Session, user_id: int | None, suite_id: int, graph_id: Any, question_ids: Any = None) -> dict[str, Any]:
    from .runs import start_run

    suite = _suite(db, user_id, suite_id, "build.ontology.view")
    try:
        graph = db.get(GraphRecord, int(graph_id))
    except (TypeError, ValueError):
        graph = None
    if graph is None or graph.workspace_id != suite.workspace_id or graph.deleted_at is not None:
        raise NotFound("Agent not found in this workspace.")
    wanted = set(question_ids) if isinstance(question_ids, list) and question_ids else None
    questions = [q for q in suite.questions if wanted is None or q["id"] in wanted]
    if not questions:
        raise ServiceError("Pick at least one question to run.", 422)
    results: dict[str, Any] = {}
    for question in questions:   # one normal run per question: every run check applies (quota, guards, masking)
        try:
            run = await start_run(db, graph, {"question": question["question"]}, user_id=user_id, trigger_kind="test")
        except ServiceError as error:   # the agent could not even start: a setup problem, not a wrong answer
            if error.status_code in (401, 403, 404):
                raise
            results[question["id"]] = {"run_id": None, "status": "error", "category": "setup",
                                       "reason": f"the agent could not start: {error.message[:200]}"}
            continue
        results[question["id"]] = {"run_id": run.id, "status": "running", "category": "", "reason": ""}
    test_run = TestRunRecord(suite_id=suite.id, graph_id=graph.id, results=results, created_by=user_id,
                             created_at=now_utc())
    db.add(test_run)
    db.commit()
    return report(db, user_id, test_run.id)


def _answer_text(output: Any) -> str:
    if isinstance(output, dict):
        if isinstance(output.get("text"), str):
            return output["text"]
        return json.dumps(output, default=str)
    return "" if output is None else str(output)


def _raw_value(db: Session, workspace_id: int, ontology: dict[str, Any], target: dict[str, Any]) -> Any:
    """The one real value a privacy question protects - read server-side, unmasked, never stored or returned."""
    entry = (ontology.get("types") or {}).get(target["type"]) or {}
    found = _mapping(db, workspace_id, entry)
    if not found:
        return None
    source, mapping = found
    columns = mapping.get("columns") or {}
    column, key_column = columns.get(target["property"]), columns.get(entry.get("key"))
    if not (column and key_column and PLAIN.match(column) and PLAIN.match(key_column)):
        return None
    where = f" AND ({mapping['where']})" if mapping.get("where") else ""
    rows = run_query(source, f"SELECT {column} FROM {mapping['table']} WHERE {key_column} = :k{where} LIMIT 1",
                     {"k": target["key"]}, unmasked=True)["rows"]
    return rows[0].get(column) if rows else None


def report(db: Session, user_id: int | None, test_run_id: int) -> dict[str, Any]:
    test_run = db.get(TestRunRecord, test_run_id)
    if test_run is None:
        raise NotFound("Test run not found.")
    suite = _suite(db, user_id, test_run.suite_id, "build.ontology.view")
    questions = {q["id"]: q for q in suite.questions}
    ontology = published_definition(db, ensure_for_workspace(db, suite.workspace_id)) or {}
    record_values = sorted({v for q in suite.questions for v in (q["expect"].get("contains") or [])}
                           | {str(q["expect"]["not_raw"]["key"]) for q in suite.questions if "not_raw" in q["expect"]})
    results, changed = dict(test_run.results), False
    for qid, result in results.items():
        if result["status"] != "running":
            continue
        run = db.get(RunRecord, result["run_id"]) if result.get("run_id") else None
        if run is None or run.status in ("queued", "running", "waiting"):
            continue
        if run.status != "success":   # the agent broke (bad key, tool or setting error...): not a wrong answer
            detail = f": {str(run.error)[:200]}" if run.error else ""
            result = {**result, "status": "error", "category": "setup", "reason": f"the agent's run {run.status}{detail}"}
        else:
            question = questions[qid]
            raw = None
            if "not_raw" in question["expect"]:
                try:
                    raw = _raw_value(db, suite.workspace_id, ontology, question["expect"]["not_raw"])
                except ServiceError:
                    raw = None
            result = {**result, **grade(question, _answer_text(run.output), raw, record_values), "category": "answer"}
        results[qid], changed = result, True
    if changed:
        test_run.results = results
        db.commit()
    summary = {}
    for priority in PRIORITY_ORDER:
        mine = [r for q, r in results.items() if questions.get(q, {}).get("priority") == priority]
        if mine:
            summary[priority] = {"total": len(mine), "passed": sum(r["status"] == "pass" for r in mine),
                                 "failed": sum(r["status"] == "fail" for r in mine),
                                 "errors": sum(r["status"] == "error" for r in mine),
                                 "setup_problems": sum(r.get("category") == "setup" for r in mine),
                                 "running": sum(r["status"] == "running" for r in mine)}
    done = all(r["status"] != "running" for r in results.values())
    important_ok = all(r["status"] == "pass" for q, r in results.items() if questions[q]["priority"] in ("critical", "high"))
    rows = [{**questions[q], **r} for q, r in results.items()]
    rows.sort(key=lambda r: (PRIORITY_ORDER.index(r["priority"]), r["status"] == "pass", r["id"]))
    for row in rows:
        row.pop("expect", None)   # expected answers stay server-side
    setup = sum(r.get("category") == "setup" for r in results.values())
    return {"id": test_run.id, "suite_id": suite.id, "graph_id": test_run.graph_id, "done": done,
            "setup_problems": setup,
            "note": (f"{setup} question(s) could not be answered because the agent itself failed - fix the agent's "
                     "setup (AI key, model, tools) and run again; these are not wrong answers.") if setup else "",
            "ready": done and important_ok and bool(results),   # every critical + high question passed
            "summary": summary, "results": rows}
