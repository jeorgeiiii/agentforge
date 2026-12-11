"""FHIR R4 (the healthcare data standard) - read-only. Pure helpers; the worker does the HTTP (worker/fhir_client.py).

Works with any FHIR R4 server - Epic, Oracle Health (Cerner), eClinicalWorks, athenahealth, Meditech, HAPI ... -
because only the standard is used: GET [base]/[Type]/[id], GET [base]/[Type]?params with Bundle paging,
GET [base]/metadata. Server address and sign-in live in a saved key (type "custom"):

    {"base_url": "https://fhir.example-ehr.com/r4",
     "auth": "smart_backend" | "bearer" | "basic" | "none",
     smart_backend: "client_id", "token_url", "private_key" (PEM), "key_id", "alg" (RS384 default | ES384), "scope"
     bearer: "token"      basic: "username", "password"
     optional "masking": {"name": "initials", "date_of_birth": "age", "phone": "last4"}  (see masking.py)}

Results come back as FHIR resources AND as flat rows with plain column names (name, date_of_birth, test_name,
value, unit, flag ...), so the usual blocks (Check rules, Create task, Draft messages) work on them directly.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlsplit

from .masking import validate_masking

AUTH_MODES = ("smart_backend", "bearer", "basic", "none")
SMART_ALGS = ("RS384", "ES384")  # the algorithms SMART Backend Services requires servers to support
MAX_RESULTS = 1000
DEFAULT_RESULTS = 100
_TYPE = re.compile(r"^[A-Z][A-Za-z]{1,63}$")
_ID = re.compile(r"^[A-Za-z0-9\-.]{1,64}$")
_PARAM = re.compile(r"^[_A-Za-z][\w\-:.]{0,63}$")


DEV_ENVIRONMENTS = ("development", "test")


def dev_host_allowed(url: str, extra_hosts: str = "") -> bool:
    """Local-demo FHIR servers only: localhost, a loopback IP literal, or a host the operator listed in
    FHIR_DEV_HOSTS (comma-separated). Used when FHIR_ALLOW_PRIVATE_HOSTS is on, in development or test only."""
    import ipaddress

    host = (urlsplit(url).hostname or "").lower().strip("[]")
    if not host:
        return False
    if host == "localhost" or host in {h.strip().lower() for h in (extra_hosts or "").split(",") if h.strip()}:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def check_server_settings(data: dict[str, Any], allow_http: bool = False) -> list[str]:
    """Problems with a saved FHIR server key (empty list = fine). allow_http: local demo servers only."""
    problems = []
    base = str(data.get("base_url") or "")
    schemes = {"https", "http"} if allow_http else {"https"}
    if urlsplit(base).scheme not in schemes or not urlsplit(base).hostname:
        problems.append("base_url must be the server's https:// FHIR address, e.g. https://fhir.example.com/r4.")
    auth = data.get("auth") or "smart_backend"
    if auth not in AUTH_MODES:
        problems.append(f"auth must be one of {', '.join(AUTH_MODES)}.")
    if auth == "smart_backend":
        for name in ("client_id", "token_url", "private_key"):
            if not data.get(name):
                problems.append(f"SMART backend sign-in needs {name}.")
        if data.get("token_url") and urlsplit(str(data["token_url"])).scheme != "https":
            problems.append("token_url must be https://.")
        if (data.get("alg") or "RS384") not in SMART_ALGS:
            problems.append(f"alg must be {' or '.join(SMART_ALGS)}.")
    if auth == "bearer" and not data.get("token"):
        problems.append("Bearer sign-in needs token.")
    if auth == "basic" and not (data.get("username") and data.get("password")):
        problems.append("Basic sign-in needs username and password.")
    try:
        validate_masking(data.get("masking"))
    except ValueError as error:
        problems.append(str(error))
    return problems


def check_resource_type(value: Any) -> str:
    text = str(value or "").strip()
    if not _TYPE.match(text):
        raise ValueError(f"'{text}' is not a FHIR resource type - e.g. Patient, Observation, Condition, Encounter.")
    return text


def check_id(value: Any) -> str:
    text = str(value or "").strip()
    if not _ID.match(text):
        raise ValueError(f"'{text}' is not a FHIR id (letters, digits, '-' and '.', up to 64).")
    return text


def check_params(params: Any) -> list[tuple[str, str]]:
    """{"patient": "123", "code": ["2823-3", "2951-2"], "date": "ge2026-11-01"} -> query pairs (lists repeat)."""
    if params in (None, "", {}):
        return []
    if not isinstance(params, dict):
        raise ValueError('Search filters must be an object, e.g. {"patient": "123", "category": "laboratory"}.')
    pairs = []
    for key, value in params.items():
        if not _PARAM.match(str(key)):
            raise ValueError(f"'{key}' is not a FHIR search parameter name.")
        for item in value if isinstance(value, list) else [value]:
            text = str(item)
            if any(c in text for c in "\r\n") or len(text) > 500:
                raise ValueError(f"The value for '{key}' is not allowed.")
            pairs.append((str(key), text))
    return pairs


# ----------------------------------------------------------------------------- flattening

def _ref(value: Any) -> str | None:
    """{"reference": "Patient/123"} -> "123"."""
    reference = (value or {}).get("reference") if isinstance(value, dict) else None
    return reference.rsplit("/", 1)[-1] if isinstance(reference, str) and reference else None


def _concept(value: Any) -> tuple[str | None, str | None]:
    """CodeableConcept -> (readable text, first code)."""
    if not isinstance(value, dict):
        return None, None
    codings = value.get("coding") or []
    first = codings[0] if codings and isinstance(codings[0], dict) else {}
    return value.get("text") or first.get("display") or first.get("code"), first.get("code")


def _first(items: Any) -> dict[str, Any]:
    return items[0] if isinstance(items, list) and items and isinstance(items[0], dict) else {}


def _name(names: Any) -> str | None:
    best = next((n for n in names or [] if isinstance(n, dict) and n.get("use") == "official"), None) or _first(names)
    if not best:
        return None
    if best.get("text"):
        return best["text"]
    return " ".join([*best.get("given", []), best.get("family", "")]).strip() or None


def _telecom(items: Any, system: str) -> str | None:
    return next((t.get("value") for t in items or [] if isinstance(t, dict) and t.get("system") == system), None)


def _quantity(resource: dict[str, Any]) -> tuple[Any, str | None]:
    if "valueQuantity" in resource:
        q = resource["valueQuantity"] or {}
        return q.get("value"), q.get("unit") or q.get("code")
    if "valueCodeableConcept" in resource:
        return _concept(resource["valueCodeableConcept"])[0], None
    for key in ("valueString", "valueBoolean", "valueInteger", "valueDateTime"):
        if key in resource:
            return resource[key], None
    return None, None


def _range(resource: dict[str, Any]) -> str | None:
    item = _first(resource.get("referenceRange"))
    if not item:
        return None
    if item.get("text"):
        return item["text"]
    low, high = (item.get("low") or {}).get("value"), (item.get("high") or {}).get("value")
    unit = (item.get("high") or item.get("low") or {}).get("unit") or ""
    return f"{'' if low is None else low}-{'' if high is None else high} {unit}".strip()


def _actor(participants: Any, kind: str) -> str | None:
    for p in participants or []:
        reference = ((p or {}).get("actor") or (p or {}).get("individual") or {}).get("reference", "")
        if isinstance(reference, str) and reference.startswith(f"{kind}/"):
            return reference.split("/", 1)[1]
    return None


def _patient(r):
    identifiers = r.get("identifier") or []
    mrn = next((i.get("value") for i in identifiers if any(c.get("code") == "MR" for c in
                                                            ((i.get("type") or {}).get("coding") or []))), None)
    address = _first(r.get("address"))
    return {"mrn": mrn or _first(identifiers).get("value"), "name": _name(r.get("name")),
            "date_of_birth": r.get("birthDate"), "sex": r.get("gender"), "phone": _telecom(r.get("telecom"), "phone"),
            "email": _telecom(r.get("telecom"), "email"),
            "address": ", ".join([*address.get("line", []), address.get("city", ""), address.get("state", ""),
                                  address.get("postalCode", "")]).strip(", ") or None,
            "deceased": r.get("deceasedBoolean", bool(r.get("deceasedDateTime")) or None)}


def _range_check(value: Any, resource: dict[str, Any]) -> str | None:
    """'high' / 'low' / 'normal' from the numeric reference range - exact maths, not a clinical judgement.
    None when there is no number or no numeric range (the lab's own flag stays in 'flag')."""
    item = _first(resource.get("referenceRange"))
    low, high = (item.get("low") or {}).get("value"), (item.get("high") or {}).get("value")
    if not isinstance(value, (int, float)) or isinstance(value, bool) or (low is None and high is None):
        return None
    if high is not None and value > high:
        return "high"
    if low is not None and value < low:
        return "low"
    return "normal"


def _observation(r):
    name, code = _concept(r.get("code"))
    value, unit = _quantity(r)
    flag = _concept(_first(r.get("interpretation")))[1]
    return {"patient": _ref(r.get("subject")), "test_name": name, "test_code": code, "value": value, "unit": unit,
            "reference_range": _range(r), "flag": flag, "range_check": _range_check(value, r), "status": r.get("status"),
            "category": _concept(_first(r.get("category")))[1],
            "resulted_at": r.get("issued") or r.get("effectiveDateTime"), "order": _ref(_first(r.get("basedOn")))}


def _condition(r):
    name, code = _concept(r.get("code"))
    return {"patient": _ref(r.get("subject")), "description": name, "code": code,
            "status": _concept(r.get("clinicalStatus"))[1], "noted_on": r.get("onsetDateTime") or r.get("recordedDate")}


def _medication(r):
    name = _concept(r.get("medicationCodeableConcept"))[0] or (r.get("medicationReference") or {}).get("display")
    return {"patient": _ref(r.get("subject")), "name": name, "dose": _first(r.get("dosageInstruction")).get("text"),
            "status": r.get("status"), "start": r.get("authoredOn")}


def _allergy(r):
    return {"patient": _ref(r.get("patient")), "substance": _concept(r.get("code"))[0],
            "criticality": r.get("criticality"), "status": _concept(r.get("clinicalStatus"))[1]}


def _encounter(r):
    period = r.get("period") or {}
    return {"patient": _ref(r.get("subject")), "clinician": _actor(r.get("participant"), "Practitioner"),
            "date": period.get("start"), "end": period.get("end"), "reason": _concept(_first(r.get("reasonCode")))[0],
            "type": _concept(_first(r.get("type")))[0], "status": r.get("status"), "class": (r.get("class") or {}).get("code")}


def _appointment(r):
    return {"patient": _actor(r.get("participant"), "Patient"), "clinician": _actor(r.get("participant"), "Practitioner"),
            "start": r.get("start"), "end": r.get("end"),
            "type": _concept(r.get("appointmentType"))[0] or _concept(_first(r.get("serviceType")))[0],
            "status": r.get("status")}


def _service_request(r):
    name, code = _concept(r.get("code"))
    return {"patient": _ref(r.get("subject")), "ordered_by": _ref(r.get("requester")), "test_name": name,
            "test_code": code, "ordered_at": r.get("authoredOn"), "priority": r.get("priority"), "status": r.get("status")}


def _report(r):
    name, code = _concept(r.get("code"))
    return {"patient": _ref(r.get("subject")), "name": name, "code": code, "status": r.get("status"),
            "resulted_at": r.get("issued") or r.get("effectiveDateTime"), "conclusion": r.get("conclusion"),
            "result_count": len(r.get("result") or [])}


def _practitioner(r):
    return {"name": _name(r.get("name")), "phone": _telecom(r.get("telecom"), "phone"),
            "email": _telecom(r.get("telecom"), "email")}


FLATTENERS = {"Patient": _patient, "Observation": _observation, "Condition": _condition,
              "MedicationRequest": _medication, "AllergyIntolerance": _allergy, "Encounter": _encounter,
              "Appointment": _appointment, "ServiceRequest": _service_request, "DiagnosticReport": _report,
              "Practitioner": _practitioner}


def _generic(r):
    """Any other resource: its simple top-level values + the usual patient / date links."""
    row = {k: v for k, v in r.items() if isinstance(v, (str, int, float, bool)) and k not in ("resourceType", "id")}
    row.setdefault("patient", _ref(r.get("subject")) or _ref(r.get("patient")))
    return row


def flatten(resource: dict[str, Any]) -> dict[str, Any]:
    kind = resource.get("resourceType", "")
    return {"resource_type": kind, "id": resource.get("id"), **FLATTENERS.get(kind, _generic)(resource)}


def bundle_resources(bundle: dict[str, Any]) -> list[dict[str, Any]]:
    """Resources of a search Bundle (OperationOutcome 'warnings' entries are left out)."""
    return [e["resource"] for e in bundle.get("entry") or []
            if isinstance(e, dict) and isinstance(e.get("resource"), dict)
            and (e.get("search") or {}).get("mode") != "outcome"]


def next_link(bundle: dict[str, Any]) -> str | None:
    return next((link.get("url") for link in bundle.get("link") or []
                 if isinstance(link, dict) and link.get("relation") == "next"), None)


def outcome_message(body: Any) -> str | None:
    """A FHIR server's OperationOutcome error -> readable text."""
    if not isinstance(body, dict) or body.get("resourceType") != "OperationOutcome":
        return None
    issues = [i.get("diagnostics") or (i.get("details") or {}).get("text") or i.get("code")
              for i in body.get("issue") or [] if isinstance(i, dict)]
    return "; ".join(str(i) for i in issues if i) or None
