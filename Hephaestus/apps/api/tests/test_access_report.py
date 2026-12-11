"""HIPAA access report: who read which records, through which agent and AI model - ids only, never values."""
import csv
import io

from app.db import SessionLocal
from app.models import GraphRecord, RunEventRecord, RunRecord

from .test_api import _headers, _signup
from .test_masking_audit import INTERNAL, _clinic, clinic_db  # noqa: F401  (fixture)


def test_the_report_names_agent_model_and_patients_but_never_values(client, clinic_db):
    owner, ws, source = _clinic(client, "hipaa@report.test", clinic_db)
    sql = "SELECT * FROM patients ORDER BY mrn"
    with SessionLocal() as db:
        graph = GraphRecord(name="Records analyst", workspace_id=ws, definition={"nodes": [
            {"id": "q", "type": "database", "config": {"sql": sql}}], "edges": []})
        db.add(graph)
        db.flush()
        run = RunRecord(graph_id=graph.id, workflow_id="wf-hipaa", status="running", input={}, started_by=None,
                        trigger_kind="schedule")
        db.add(run)
        db.flush()
        db.add(RunEventRecord(run_id=run.id, seq=1, type="llm.call", data={"model": "azure/gpt-4o-baa", "input_tokens": 5}))
        db.commit()
    agent_read = client.post(f"/internal/data-sources/{source}/run?workflow_id=wf-hipaa", headers=INTERNAL, json={"sql": sql})
    assert agent_read.status_code == 200, agent_read.text
    person_read = client.post(f"/data-sources/{source}/query", headers=_headers(owner), json={"sql": "SELECT mrn, name FROM patients"})
    assert person_read.status_code == 200, person_read.text

    r = client.get(f"/workspaces/{ws}/audit/access-report.csv", headers=_headers(owner))
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    report = list(csv.DictReader(io.StringIO(r.text)))
    agent = next(x for x in report if x["accessed_by"] == "AI agent / workflow")
    assert agent["agent_or_workflow"] == "Records analyst" and agent["ai_models"] == "azure/gpt-4o-baa"
    assert agent["how_started"] == "schedule" and "P-1" in agent["record_ids"].split()
    assert agent["masked_columns"] and agent["unmasked_values"] == "no"
    assert any(x["accessed_by"] == "person" and x["actor"] == "hipaa@report.test" for x in report)
    assert "Jane" not in r.text and "3125550199" not in r.text                      # ids only, never values

    one = list(csv.DictReader(io.StringIO(client.get(f"/workspaces/{ws}/audit/access-report.csv?record_id=P-2",
                                                     headers=_headers(owner)).text)))
    assert one and all("P-2" in x["record_ids"].split() for x in one)                # every access to ONE patient
    rival = _signup(client, "hipaa-rival@report.test")
    assert client.get(f"/workspaces/{ws}/audit/access-report.csv", headers=_headers(rival)).status_code in (403, 404)


def test_csv_cells_are_formula_safe_and_empty_cells_stay_empty():
    import csv
    import io

    from app.services.access_report import COLUMNS, to_csv

    row = {c: "" for c in COLUMNS}
    row.update({"actor": "=HYPERLINK(\"x\")", "database": "@SUM(1)", "record_ids": "1004", "outcome": "\tcmd"})
    parsed = next(csv.DictReader(io.StringIO(to_csv([row]))))
    assert parsed["actor"].startswith("'=") and parsed["database"].startswith("'@") and parsed["outcome"].startswith("'\t")
    assert parsed["record_ids"] == "1004" and parsed["masked_columns"] == "" and parsed["run_id"] == ""
