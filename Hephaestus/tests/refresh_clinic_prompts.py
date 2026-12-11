"""Refresh the clinic demo agents' instructions from the current role templates, and add a small-model copy of
'Ask the clinic' (separate Groq daily limit). Local Branc-1 API only."""
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "core"))
from agentforge_core.role_templates import CLINICAL_SAFETY, COMMON_METHOD, DAILY_BRIEFING, LAB_TRACKING  # noqa: E402

API = "http://127.0.0.1:8001"
acc = (ROOT / "test-accounts.local.md").read_text(encoding="utf-8").split("## Branc-1 local test account")[-1]
email, pw = re.search(r"email: (\S+)", acc).group(1), re.search(r"password: (\S+)", acc).group(1)


def call(method, path, body=None, token=None):
    req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})})
    return json.loads(urllib.request.urlopen(req, timeout=60).read() or b"null")


token = call("POST", "/auth/login", {"email": email, "password": pw})["token"]
ASK = ("You answer questions from clinic staff about the practice's records.\n\n" + COMMON_METHOD + "\n\n" + CLINICAL_SAFETY
       + "\n\nAnswer in plain English for non-technical staff: a one-line answer first, then the details as a short list "
       "or table, then what you checked. Cite record ids.")
systems = {2: ASK, 4: DAILY_BRIEFING["instructions"], 5: LAB_TRACKING["instructions"]}
for graph_id, system in systems.items():
    graph = call("GET", f"/graphs/{graph_id}", token=token)
    for node in graph["definition"]["nodes"]:
        if node["type"] == "agent":
            node["config"]["system"] = system
    call("PUT", f"/graphs/{graph_id}", {"name": graph["name"], "description": graph.get("description", ""),
                                        "definition": graph["definition"]}, token)
    print("refreshed", graph_id, graph["name"])

graph = call("GET", "/graphs/2", token=token)
for node in graph["definition"]["nodes"]:
    if node["type"] == "agent":
        node["config"]["model"] = "openai/gpt-oss-20b"
copy = call("POST", "/graphs", {"name": "Ask the clinic (AI, small model)", "workspace_id": graph.get("workspace_id"),
                                "description": "Same as 'Ask the clinic' on a smaller model with its own daily limit - "
                                               "use it when the big model's limit is used up.",
                                "definition": graph["definition"]}, token)
print("created", copy["id"], copy["name"])
