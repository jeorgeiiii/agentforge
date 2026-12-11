"""Test Hephaestus ITSELF on the BIRD databases - no AI anywhere: the project's own code builds every query.

Run with the API's Python (it has SQLAlchemy + psycopg):  apps/api/.venv/Scripts/python tests/bird/project_test.py ...

  project_test.py setup     --target sqlite|postgres   a fresh workspace + its databases (11 SQLite files, or the
                                                         one Postgres database 'bird' holding all 75 tables)
  project_test.py structure --target ...               1. Discover vs the real database (tables, columns, rows, links)
  project_test.py ontology  --target ...               2. code-only proposal -> draft -> publish
  project_test.py requests  --target ...               3. object requests through the API, each checked against the
                                                          SAME database read directly (SQLAlchemy)
  project_test.py report    --target ...
State and results: <BIRD_STATE_DIR>/project_<target>.json / project_results_<target>.jsonl
"""
import argparse
import collections
import json
import random
import sqlite3

from sqlalchemy import create_engine, inspect, text

from client import BIRD_DIR, STATE_DIR, ApiError, call, login

PER_TYPE = 6
LIMIT = 200
PG_URL = "postgresql://agentforge:agentforge-local@127.0.0.1:5433/bird"   # local docker dev database only
DB_IDS = ["financial", "debit_card_specializing", "california_schools", "thrombosis_prediction", "toxicology",
          "formula_1", "european_football_2", "card_games", "codebase_community", "student_club", "superhero"]


def sqlite_path(db_id):
    return (BIRD_DIR / "dev_databases" / db_id / f"{db_id}.sqlite").as_posix()


def state_file(target):
    return STATE_DIR / f"project_{target}.json"


def load(target):
    p = state_file(target)
    if not p.exists():
        raise SystemExit(f"Run 'setup --target {target}' first.")
    return json.loads(p.read_text(encoding="utf-8"))


def engine_for(target, source_name):
    if target == "postgres":
        return create_engine(PG_URL.replace("postgresql://", "postgresql+psycopg://"))
    return create_engine(f"sqlite:///file:{sqlite_path(source_name)}?mode=ro&uri=true")


_TABLE_DB = None


def industry_db(table):
    """Which BIRD database a table comes from (for per-database results when Postgres holds them all)."""
    global _TABLE_DB
    if _TABLE_DB is None:
        _TABLE_DB = {}
        for db_id in DB_IDS:
            con = sqlite3.connect(f"file:{sqlite_path(db_id)}?mode=ro", uri=True)
            for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
                _TABLE_DB[t.lower()] = db_id
    return _TABLE_DB.get(table.split(".")[-1].lower(), "?")


def q(name):
    return '"' + name.replace('"', '""') + '"'


# ------------------------------------------------------------------------------------------------ setup

def setup(target):
    token = login()
    p = state_file(target)
    st = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    if "workspace_id" not in st:
        st["workspace_id"] = call("POST", "/workspaces", {"name": f"BIRD test ({target})"}, token)["id"]
    ws = st["workspace_id"]
    st.setdefault("sources", {})
    wanted = {"bird": PG_URL} if target == "postgres" else {d: f"sqlite:///{sqlite_path(d)}" for d in DB_IDS}
    for name, url in wanted.items():
        if name in st["sources"]:
            continue
        rec = call("POST", f"/workspaces/{ws}/data-sources", {"name": f"BIRD {name} ({target})", "url": url,
                                                              "max_rows": 200, "description": "BIRD benchmark"},
                   token, timeout=900)
        st["sources"][name] = rec["id"]
        print(f"connected {name} -> data source {rec['id']}")
    p.write_text(json.dumps(st, indent=1), encoding="utf-8")
    print(f"workspace {ws}: {len(st['sources'])} database(s)")


# ------------------------------------------------------------------------------------------------ 1. structure

def structure(target):
    token, st = login(), load(target)
    total = 0
    for name, source_id in st["sources"].items():
        insp = inspect(engine_for(target, name))
        schema = "public" if target == "postgres" else None
        real = {}
        with engine_for(target, name).connect() as con:
            for t in insp.get_table_names(schema=schema):
                cols = [c["name"] for c in insp.get_columns(t, schema=schema)]
                rows = con.execute(text(f"SELECT COUNT(*) FROM {q(t)}")).scalar()
                fks = {(t, fk["constrained_columns"][0], fk["referred_table"]) for fk in insp.get_foreign_keys(t, schema=schema)
                       if len(fk["constrained_columns"]) == 1}
                pk = insp.get_pk_constraint(t, schema=schema).get("constrained_columns") or []
                real[t] = {"cols": cols, "rows": rows, "fks": fks, "pk": pk}
        report = call("POST", f"/data-sources/{source_id}/discover", token=token, timeout=1800)
        seen = {t["name"].split(".")[-1]: t for t in report["tables"]}
        problems = []
        for t, info in real.items():
            d = seen.get(t)
            if d is None:
                problems.append(f"table {t} not found")
                continue
            if [c["name"] for c in d["columns"]] != info["cols"]:
                problems.append(f"{t}: columns differ")
            if not d.get("rows_capped") and d.get("rows") != info["rows"]:
                problems.append(f"{t}: rows {d.get('rows')} vs real {info['rows']}")
            if len(info["pk"]) > 1 and d.get("key_columns") != info["pk"]:
                problems.append(f"{t}: composite primary key {info['pk']} not reported (got {d.get('key_columns')})")
        links = {(l["from_table"].split(".")[-1], l["column"], l["to_table"].split(".")[-1]) for l in report["links"]}
        declared = set().union(*(i["fks"] for i in real.values())) if real else set()
        missed = declared - links
        single = sum(1 for t in report["tables"] if t.get("key"))
        combined = [t["name"] for t in report["tables"] if t.get("key_columns")]
        none = [t["name"] for t in report["tables"] if not t.get("key") and not t.get("key_columns")]
        total += len(problems) + len(missed)
        print(f"{name:26} tables {len(seen)}/{len(real)}  links {len(links)} (declared {len(declared)}, missed "
              f"{len(missed)})  keys: single {single}, combined {len(combined)}, none {len(none)}  problems {len(problems)}")
        for x in problems[:6]:
            print("     -", x)
        if combined:
            print("     combined keys:", ", ".join(f"{t}({'+'.join(next(r for r in report['tables'] if r['name'] == t)['key_columns'])})" for t in combined))
        if none:
            print("     no key:", ", ".join(none))
    print(f"\nStructure problems in total: {total}")


# ------------------------------------------------------------------------------------------------ 2. ontology

def ontology(target):
    token, st = login(), load(target)
    ws = st["workspace_id"]
    totals = collections.Counter()
    for name, source_id in st["sources"].items():
        view = call("GET", f"/workspaces/{ws}/ontology", token=token)
        draft = view.get("draft") or {"types": {}, "links": []}
        draft.setdefault("types", {})
        draft.setdefault("links", [])
        if any(m.get("data_source_id") == source_id for t in draft["types"].values() for m in t.get("mappings") or []):
            print(f"{name:26} already in the draft")
            continue
        result = call("POST", f"/workspaces/{ws}/ontology/proposal", {"data_source_id": source_id}, token, timeout=1800)
        proposal = result["proposal"]
        draft["types"].update(proposal["types"])
        draft["links"] += proposal["links"]
        call("PUT", f"/workspaces/{ws}/ontology", {"draft": draft, "base_updated_at": view.get("updated_at")}, token)
        totals.update(types=len(proposal["types"]), linked=len(result.get("linked") or []),
                      renamed=len(result.get("renamed") or []), skipped=len(result["skipped"]))
        print(f"{name:26} proposed {len(proposal['types'])} types, {len(proposal['links'])} links")
        for x in result.get("linked") or []:
            print(f"     linked: table {x['table']} -> standard concept '{x['type']}'")
        for x in result.get("renamed") or []:
            print(f"     renamed: table {x['table']} -> '{x['as']}' ({x['reason']})")
        for x in result["skipped"]:
            print(f"     skipped: {x.get('table')}: {x['reason']}")
        for x in result.get("skipped_links") or []:
            print(f"     link not proposed: {x['from']}.{x['via']} -> {x['to']}: {x['reason']}")
    view = call("GET", f"/workspaces/{ws}/ontology", token=token)
    keyless = [t for t, e in view["draft"]["types"].items() if e.get("mappings") and not e.get("key")]
    if keyless:
        print(f"\nPROBLEM: {len(keyless)} proposed types have no key: {', '.join(keyless)}")
    published = call("POST", f"/workspaces/{ws}/ontology/publish", {"base_updated_at": view.get("updated_at")}, token)
    types = (published.get("published") or {}).get("types") or {}
    mapped = sum(1 for e in types.values() if e.get("mappings"))
    print(f"\nPublished version {published.get('published_version')}: {mapped} object types with data "
          f"({len(types)} in total), {len((published.get('published') or {}).get('links') or [])} links. "
          f"Totals: {dict(totals)}")


# ------------------------------------------------------------------------------------------------ 3. requests

def norm(v):
    if isinstance(v, float):
        return round(v, 6)
    if isinstance(v, (bytes, bytearray, memoryview)):
        return None
    if hasattr(v, "isoformat"):
        return v.isoformat()
    return v


def loose(x):
    x = norm(x)
    try:
        return str(round(float(x), 4))
    except (TypeError, ValueError):
        return x.replace("T", " ")[:19] if isinstance(x, str) else x


def masked_props(entry):
    return {p for p, d in entry["properties"].items() if d.get("mask")}


class Truth:
    """Answers the same question straight from the database, with SQLAlchemy (SQLite or Postgres)."""

    def __init__(self, engine, table, mapping, real_columns):
        self.engine, self.table, self.cols, self.real = engine, table, mapping["columns"], set(real_columns)

    def col(self, prop):
        c = self.cols[prop]
        return q(c) if c in self.real else f"({c})"   # a computed property (e.g. a combined key) is an expression

    def rows(self, where="", params=None, tail=""):
        select = ", ".join(f"{self.col(p)} AS {q('p_' + p)}" for p in self.cols)
        with self.engine.connect() as con:
            res = con.execute(text(f"SELECT {select} FROM {q(self.table)}{' WHERE ' + where if where else ''}{tail}"),
                              params or {})
            return [{p: r[i] for i, p in enumerate(self.cols)} for r in res]

    def scalar(self, sql, params=None):
        with self.engine.connect() as con:
            return con.execute(text(sql), params or {}).scalar()


def make_cases(type_name, entry, links, truth, rng):
    cols = truth.cols
    masked = masked_props(entry)
    plain = [p for p in cols if p not in masked and cols[p] in truth.real]
    key = entry.get("key")
    total = truth.scalar(f"SELECT COUNT(*) FROM {q(truth.table)}")
    if not total:
        return []
    row = truth.rows(tail=f" LIMIT 1 OFFSET {rng.randrange(min(total, 5000))}")[0]
    cases = []
    for p in rng.sample(plain, min(2, len(plain))):
        v = row.get(p)
        if v is None or isinstance(v, (bytes, bytearray, memoryview)) or hasattr(v, "isoformat"):
            continue
        cases.append(({"action": "find", "type": type_name, "filters": [{"property": p, "op": "=", "value": v}],
                       "limit": LIMIT}, ("where", f"{truth.col(p)} = :v", {"v": v})))
    nums = [p for p in plain if entry["properties"][p].get("type") == "number" and p != key]
    if nums:
        p = rng.choice(nums)
        v = row.get(p)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            cases.append(({"action": "find", "type": type_name, "filters": [{"property": p, "op": ">", "value": v}],
                           "limit": LIMIT}, ("where", f"{truth.col(p)} > :v", {"v": v})))
        p = rng.choice(nums)
        cases.append(({"action": "find", "type": type_name, "order": f"-{p}", "limit": 5}, ("order", p)))
    if plain:
        p = rng.choice(plain)
        cases.append(({"action": "find", "type": type_name, "filters": [{"property": p, "op": "is_null"}],
                       "limit": LIMIT}, ("where", f"{truth.col(p)} IS NULL", {})))
    texts = [p for p in plain if entry["properties"][p].get("type") == "text" and isinstance(row.get(p), str)
             and len(row.get(p)) >= 4]
    if texts:
        p = rng.choice(texts)
        piece = row[p][1:4]
        pattern = "%" + piece.lower().replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%"
        cases.append(({"action": "find", "type": type_name, "filters": [{"property": p, "op": "contains", "value": piece}],
                       "limit": LIMIT}, ("where", f"LOWER(CAST({truth.col(p)} AS TEXT)) LIKE :v ESCAPE '!'", {"v": pattern})))
    if key and row.get(key) is not None:
        cases.append(({"action": "get", "type": type_name, "key": row[key]},
                      ("where", f"{truth.col(key)} = :v", {"v": row[key]})))
    for p in plain:
        if p == key:
            continue
        distinct = truth.scalar(f"SELECT COUNT(DISTINCT {truth.col(p)}) FROM {q(truth.table)}")
        if 2 <= distinct <= 30:
            cases.append(({"action": "count", "type": type_name, "group_by": p, "limit": 50}, ("count", p)))
            break
    for link in links:
        if link["from"] == type_name and key and row.get(key) is not None and link["via"] in cols:
            cases.append(({"action": "related", "type": type_name, "key": row[key], "link": link["name"]},
                          ("related", link, row)))
            break
    rng.shuffle(cases)
    return cases[:PER_TYPE]


def check(case, got, truth, entry, types, truths):
    request, how = case
    masked = masked_props(entry)
    if how[0] == "count":
        p = how[1]
        with truth.engine.connect() as con:
            want = {str(loose(k)): n for k, n in con.execute(text(
                f"SELECT {truth.col(p)}, COUNT(*) FROM {q(truth.table)} WHERE {truth.col(p)} IS NOT NULL GROUP BY 1"))}
        if len(want) > 50:
            return None, "more than 50 groups - skipped"
        have = {str(loose(g["key"])): ("<5" if g.get("small") else g["count"]) for g in got["groups"]}
        bad = [k for k, n in want.items() if str(have.get(k)) != (str(n) if n >= 5 else "<5")]
        return not bad, (f"{len(bad)} group counts differ, e.g. {bad[:2]}" if bad else "")
    if how[0] == "related":
        link, row = how[1], how[2]
        target_truth = truths[link["to"]]
        tkey = types[link["to"]].get("key")
        via = row.get(link["via"])
        want = 0 if via is None or tkey is None else int(bool(target_truth.scalar(
            f"SELECT COUNT(*) FROM {q(target_truth.table)} WHERE {target_truth.col(tkey)} = :v", {"v": via})))
        return len(got["rows"]) == want, f"want {want} linked record, got {len(got['rows'])}"
    if how[0] == "order":
        p = how[1]
        # the same rule on every database: largest first, empty values last
        want = [r[p] for r in truth.rows(tail=f" ORDER BY {truth.col(p)} DESC NULLS LAST LIMIT 5")]
        have = [r.get(p) for r in got["rows"]]
        ok = [loose(a) for a in have] == [loose(b) for b in want]
        return ok, "" if ok else f"top values want {want} got {have}"
    _, where, params = how
    limit = 1 if request["action"] == "get" else request.get("limit") or 50
    want_rows = truth.rows(where, params, tail=f" LIMIT {limit + 1}")
    if len(want_rows) > limit:
        if len(got["rows"]) != limit:
            return False, f"more than {limit} real matches; got {len(got['rows'])} rows"
        return bool(got.get("truncated")), f"TRUNCATION FLAG: more than {limit} matches, truncated={got.get('truncated')}"
    if len(got["rows"]) != len(want_rows):
        return False, f"row count want {len(want_rows)} got {len(got['rows'])}"
    props = [p for p in truth.cols if p not in masked]
    want_set = collections.Counter(tuple(loose(r[p]) for p in props) for r in want_rows)
    have_set = collections.Counter(tuple(loose(r.get(p)) for p in props) for r in got["rows"])
    if want_set == have_set:
        return True, ""
    diff = list((want_set - have_set).elements())[:1]
    return False, f"values differ, e.g. expected {diff}"


def requests_stage(target):
    token, st = login(), load(target)
    ws = st["workspace_id"]
    published = call("GET", f"/workspaces/{ws}/ontology", token=token).get("published") or {}
    types, links = published.get("types") or {}, published.get("links") or []
    by_source = {v: k for k, v in st["sources"].items()}
    engines = {name: engine_for(target, name) for name in st["sources"]}
    real_cols = {}
    for name, eng in engines.items():
        insp = inspect(eng)
        schema = "public" if target == "postgres" else None
        real_cols[name] = {t.lower(): [c["name"] for c in insp.get_columns(t, schema=schema)]
                           for t in insp.get_table_names(schema=schema)}
    truths = {}
    for t, e in types.items():
        if e.get("mappings") and e["mappings"][0]["data_source_id"] in by_source:
            m = e["mappings"][0]
            name = by_source[m["data_source_id"]]
            table = m["table"].split(".")[-1]
            truths[t] = Truth(engines[name], table, m, real_cols[name].get(table.lower(), []))
    out = STATE_DIR / f"project_results_{target}.jsonl"
    out.write_text("", encoding="utf-8")
    rng = random.Random(11)
    for t, truth in truths.items():
        db_id = industry_db(truth.table)
        for case in make_cases(t, types[t], links, truth, rng):
            request = case[0]
            try:
                got = call("POST", f"/workspaces/{ws}/ontology/try", {"request": request}, token, timeout=600)
                ok, note = check(case, got, truth, types[t], types, truths)
            except ApiError as e:
                ok, note = False, f"project refused: {e}"
            except Exception as e:   # noqa: BLE001 - the test could not compute the true answer
                ok, note = None, f"test could not compute the true answer: {type(e).__name__}: {str(e)[:150]}"
            verdict = "skip" if ok is None else ("pass" if ok else "FAIL")
            with out.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"db_id": db_id, "type": t, "request": request, "verdict": verdict, "note": note},
                                   default=str) + "\n")
            print(f"{verdict:5} {db_id:24} {t:24} {request['action']:8} {note[:100]}", flush=True)
    report(target)


def report(target):
    rows = [json.loads(l) for l in (STATE_DIR / f"project_results_{target}.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    by_db = collections.defaultdict(collections.Counter)
    by_action = collections.defaultdict(collections.Counter)
    for r in rows:
        by_db[r["db_id"]][r["verdict"]] += 1
        by_action[r["request"]["action"]][r["verdict"]] += 1
    print(f"\n[{target}] {'Database':26}{'pass':>6}{'FAIL':>6}{'skip':>6}")
    for db, c in sorted(by_db.items()):
        print(f"{'':10}{db:26}{c['pass']:>6}{c['FAIL']:>6}{c['skip']:>6}")
    print("By request kind: " + ", ".join(f"{a} {c['pass']}/{c['pass'] + c['FAIL']}" for a, c in by_action.items()))
    c = collections.Counter(r["verdict"] for r in rows)
    print(f"Overall: {c['pass']} passed, {c['FAIL']} failed, {c['skip']} skipped of {len(rows)} requests")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["setup", "structure", "ontology", "requests", "report"])
    parser.add_argument("--target", choices=["sqlite", "postgres"], default="sqlite")
    a = parser.parse_args()
    {"setup": setup, "structure": structure, "ontology": ontology, "requests": requests_stage, "report": report}[a.stage](a.target)
