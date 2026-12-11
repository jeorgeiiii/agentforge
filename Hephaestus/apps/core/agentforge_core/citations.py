"""Verified citations for AI agent answers (medical pilot item 4; works for any business).

With "cite_sources" on, the agent must cite each fact as [type:key] - e.g. [lab_result:9061] - for the record it
comes from. After the answer, CODE checks every citation against the records the agent actually read in this run
(Business objects results): a citation of a record it never read is "invented". The answer is kept as written; the
check is attached so people (and the run page) see what is backed by data.
"""

from __future__ import annotations

import re
from typing import Any

CITATION = re.compile(r"\[([a-z][a-z0-9_]{0,62}):([^\[\]\s,;]{1,120})\]")
INSTRUCTION = ("CITE YOUR SOURCES: after every fact taken from company records, cite the record it comes from as "
               "[type:key] using the object type and its key exactly as the tool returned them - e.g. "
               "[lab_result:9061] or [patient:1004]. Cite only records you actually read in this conversation. "
               "Facts without a record (general knowledge, your reasoning) get no citation.")


def records_read(tool_output: Any) -> set[str]:
    """[type:key] ids from one Business objects result ({type, rows, key_property})."""
    if not isinstance(tool_output, dict):
        return set()
    type_name, key = tool_output.get("type"), tool_output.get("key_property")
    if not type_name or not key:
        return set()
    return {f"{type_name}:{row[key]}".lower() for row in tool_output.get("rows") or []
            if isinstance(row, dict) and row.get(key) not in (None, "")}


def check(answer: str, read: set[str]) -> dict[str, Any]:
    cited = [f"{t}:{k}".lower() for t, k in CITATION.findall(str(answer or ""))]
    unique = list(dict.fromkeys(cited))
    verified = [c for c in unique if c in read]
    invented = [c for c in unique if c not in read]
    status = ("no_records_read" if not read and not unique else
              "uncited" if read and not unique else
              "invented" if invented else "verified")
    return {"status": status, "verified": verified, "invented": invented, "records_read": len(read),
            "message": {"verified": f"All {len(verified)} citation(s) point to records the agent read.",
                        "invented": f"{len(invented)} citation(s) point to records the agent never read: "
                                    + ", ".join(invented[:10]) + ". Check those statements.",
                        "uncited": f"The agent read {len(read)} record(s) but cited none - its facts are not linked to sources.",
                        "no_records_read": "No company records were read and none were cited."}[status]}
