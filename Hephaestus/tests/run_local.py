"""Run a workflow on the LOCAL Branc-1 API and print the outcome: python tests/run_local.py <graph id> [question]."""
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = "http://127.0.0.1:8001"
account = (ROOT / "test-accounts.local.md").read_text(encoding="utf-8").split("## Branc-1 local test account")[-1]
EMAIL, PASSWORD = re.search(r"email: (\S+)", account).group(1), re.search(r"password: (\S+)", account).group(1)


def call(method, path, body=None, token=None):
    req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {path} -> {e.code}: {e.read()[:400]!r}")


graph_id = int(sys.argv[1])
run_input = {"question": sys.argv[2]} if len(sys.argv) > 2 else {}
token = call("POST", "/auth/login", {"email": EMAIL, "password": PASSWORD})["token"]
run = call("POST", f"/graphs/{graph_id}/runs", {"input": run_input}, token)
started = time.time()
while True:
    d = call("GET", f"/graphs/{graph_id}/runs/{run['id']}/details", token=token)
    if d["run"]["status"] not in ("queued", "running") or time.time() - started > 300:
        break
    time.sleep(2)
print(f"run {run['id']}: {d['run']['status']} in {time.time() - started:.0f}s | tokens in/out: "
      f"{d['cost']['input_tokens']}/{d['cost']['output_tokens']} | AI calls: {d['cost']['llm_calls']}")
if d["run"]["error"]:
    print("ERROR:", d["run"]["error"][:600])
for n in d["nodes"]:
    if n["error"]:
        print(f"  step {n['node_id']}: {n['error'][:400]}")
out = d["run"]["output"]
main = out.get("main", out) if isinstance(out, dict) else out
text = main.get("text") or main.get("answer") or main.get("content") if isinstance(main, dict) else main
print("--- output ---")
print(text if isinstance(text, str) else json.dumps(main, default=str)[:2500])
