"""Synthetic EHR: a small read-only FHIR R4 server over the demo bundle (synthetic data only).

Enough of FHIR for Hephaestus's Health records block: CapabilityStatement, read, search (patient/subject, code,
date with ge/gt/le/lt/eq, status, category, name, birthdate, _sort=date|-date, _count with next links) and
Patient/$everything. Two demo-only doors need the admin token: POST /_demo/deliver (a new lab result arrives)
and POST /_demo/reset (back to the generated bundle).

Run:  python -m demo.fhir_sim.app --bundle out/fhir_bundle.json --port 8090
"""

from __future__ import annotations

import json
import os
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from demo.medical_office.data import LABS, _observation

FHIR_JSON = "application/fhir+json"
DATE_FIELDS = ("effectiveDateTime", "authoredOn", "onsetDateTime", "issued", "recordedDate")


def _outcome(status: int, text: str) -> JSONResponse:
    return JSONResponse({"resourceType": "OperationOutcome",
                         "issue": [{"severity": "error", "code": "processing", "diagnostics": text}]},
                        status_code=status, media_type=FHIR_JSON)


def _subject(resource: dict[str, Any]) -> str:
    return ((resource.get("subject") or resource.get("patient") or {}).get("reference")) or ""


def _date(resource: dict[str, Any]) -> str:
    return next((str(resource[f]) for f in DATE_FIELDS if resource.get(f)), "")


def _tokens(concept: dict[str, Any] | None) -> set[str]:
    out = set()
    for coding in (concept or {}).get("coding") or []:
        out |= {str(coding.get("code")), f"{coding.get('system')}|{coding.get('code')}"}
    return out


def _date_ok(value: str, test: str) -> bool:
    prefix, wanted = (test[:2], test[2:]) if test[:2] in {"ge", "gt", "le", "lt", "eq"} else ("eq", test)
    have = value[:len(wanted)]
    if not have:
        return False
    return {"ge": have >= wanted, "gt": have > wanted, "le": have <= wanted, "lt": have < wanted,
            "eq": have == wanted}[prefix]


def _matches(resource: dict[str, Any], params: list[tuple[str, str]]) -> bool:
    for name, value in params:
        if name in ("patient", "subject"):
            ref = value if "/" in value else f"Patient/{value}"
            if _subject(resource) != ref:
                return False
        elif name == "code":
            if not _tokens(resource.get("code")) & set(value.split(",")):
                return False
        elif name == "category":
            cats = set().union(*[_tokens(c) for c in resource.get("category") or []] or [set()])
            if not cats & set(value.split(",")):
                return False
        elif name == "status":
            status = resource.get("status") or ((resource.get("clinicalStatus") or {}).get("coding") or [{}])[0].get("code")
            if status not in value.split(","):
                return False
        elif name == "date":
            if not _date_ok(_date(resource), value):
                return False
        elif name == "name":
            names = " ".join(" ".join(n.get("given") or []) + " " + (n.get("family") or "")
                             for n in resource.get("name") or [])
            if value.lower() not in names.lower():
                return False
        elif name == "birthdate":
            if resource.get("birthDate") != value:
                return False
        elif name == "_id":
            if resource.get("id") not in value.split(","):
                return False
    return True


def create_app(bundle_path: Path, admin_token: str, read_token: str | None = None) -> FastAPI:
    app = FastAPI(title="Synthetic EHR (FHIR R4) - demo data only")
    state: dict[str, Any] = {}

    def load() -> None:
        bundle = json.loads(Path(bundle_path).read_text(encoding="utf-8"))
        state["resources"] = [e["resource"] for e in bundle.get("entry") or []]
        state["delivered"] = 0

    load()

    def allowed(request: Request, token: str | None) -> bool:
        if token is None:
            return True
        given = request.headers.get("authorization", "")
        return secrets.compare_digest(given.encode(), f"Bearer {token}".encode())

    def bundle(request: Request, resources: list[dict[str, Any]], params: list[tuple[str, str]],
               count: int, offset: int) -> JSONResponse:
        page = resources[offset:offset + count]
        base = str(request.base_url).rstrip("/") + request.url.path
        links = [{"relation": "self", "url": str(request.url)}]
        if offset + count < len(resources):
            links.append({"relation": "next",
                          "url": f"{base}?{urlencode(params + [('_count', count), ('_offset', offset + count)])}"})
        return JSONResponse({"resourceType": "Bundle", "type": "searchset", "total": len(resources), "link": links,
                             "entry": [{"fullUrl": f"{str(request.base_url).rstrip('/')}/fhir/{r['resourceType']}/{r['id']}",
                                        "resource": r, "search": {"mode": "match"}} for r in page]},
                            media_type=FHIR_JSON)

    @app.middleware("http")
    async def read_only(request: Request, call_next):
        if request.url.path.startswith("/fhir"):
            if request.method != "GET":
                return _outcome(405, "This synthetic EHR is read-only.")
            if not allowed(request, read_token):
                return _outcome(401, "Sign-in required (Bearer token).")
        return await call_next(request)

    @app.get("/fhir/metadata")
    def metadata():
        kinds = sorted({r["resourceType"] for r in state["resources"]})
        return JSONResponse({"resourceType": "CapabilityStatement", "status": "active", "kind": "instance",
                             "fhirVersion": "4.0.1", "format": ["json"],
                             "software": {"name": "Hephaestus synthetic EHR (demo data only)"},
                             "rest": [{"mode": "server", "resource": [
                                 {"type": k, "interaction": [{"code": "read"}, {"code": "search-type"}]}
                                 for k in kinds]}]}, media_type=FHIR_JSON)

    @app.get("/fhir/Patient/{pid}/$everything")
    def everything(pid: str, request: Request):
        resources = [r for r in state["resources"]
                     if (r["resourceType"] == "Patient" and r["id"] == pid) or _subject(r) == f"Patient/{pid}"]
        if not any(r["resourceType"] == "Patient" for r in resources):
            return _outcome(404, f"Patient/{pid} not found.")
        count = int(request.query_params.get("_count") or 100)
        offset = int(request.query_params.get("_offset") or 0)
        return bundle(request, resources, [], count, offset)

    @app.get("/fhir/{kind}/{rid}")
    def read(kind: str, rid: str):
        for r in state["resources"]:
            if r["resourceType"] == kind and r["id"] == rid:
                return JSONResponse(r, media_type=FHIR_JSON)
        return _outcome(404, f"{kind}/{rid} not found.")

    @app.get("/fhir/{kind}")
    def search(kind: str, request: Request):
        params = [(k, v) for k, v in request.query_params.multi_items() if k not in ("_count", "_offset", "_sort")]
        count = max(1, min(int(request.query_params.get("_count") or 50), 100))
        offset = max(0, int(request.query_params.get("_offset") or 0))
        found = [r for r in state["resources"] if r["resourceType"] == kind and _matches(r, params)]
        sort = request.query_params.get("_sort")
        if sort in ("date", "-date"):
            found.sort(key=_date, reverse=sort.startswith("-"))
            params.append(("_sort", sort))
        return bundle(request, found, params, count, offset)

    @app.post("/_demo/deliver", status_code=201)
    async def deliver(request: Request):
        if not allowed(request, admin_token):
            return _outcome(401, "Admin token required.")
        body = await request.json()
        lab = next((name for name, spec in LABS.items() if spec[0] == body.get("loinc")), None)
        if not lab or not any(r["resourceType"] == "Patient" and r["id"] == body.get("patient")
                              for r in state["resources"]):
            return _outcome(400, "Need an existing patient and a known LOINC code.")
        state["delivered"] += 1
        when = body.get("when") or datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        resource = _observation(f"obs-new-{state['delivered']:03d}", body["patient"], lab, body["value"], when)
        state["resources"].append(resource)
        return JSONResponse({"id": resource["id"]}, status_code=201)

    @app.post("/_demo/reset")
    def reset(request: Request):
        if not allowed(request, admin_token):
            return _outcome(401, "Admin token required.")
        load()
        return {"reset": True, "resources": len(state["resources"])}

    return app


if __name__ == "__main__":
    import argparse

    import uvicorn

    parser = argparse.ArgumentParser(description="Synthetic EHR (FHIR R4) for the medical office demo.")
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8090)
    args = parser.parse_args()
    uvicorn.run(create_app(args.bundle, admin_token=os.environ["FHIR_SIM_ADMIN_TOKEN"],
                           read_token=os.environ.get("FHIR_SIM_READ_TOKEN")), host=args.host, port=args.port)
