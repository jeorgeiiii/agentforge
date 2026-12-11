"""Option A: how often does the model write correct SQL? Runs OUTSIDE Hephaestus (no agent, no API, no rule change).

python tests/bird/sql_test.py               run the sample (5 questions per database), resumes where it stopped
python tests/bird/sql_test.py --report      print the plain-English summary of what has run so far
Options: --per-db N (default 5)  --model M (default openai/gpt-oss-120b)  --hints (give BIRD's hint; default off)

For each question: send the table/column list + question to Groq, take the one SQL query it writes, run it READ-ONLY
on the BIRD file (and on the shuffled copy, when there is one), and compare with BIRD's correct answer as a set of
rows (BIRD's official way). Free-tier safe: paces under the tokens-per-minute limit, waits on "429 slow down", and
stops cleanly at the daily limit - run it again tomorrow to continue. The Groq key is read from .env, never printed.
"""
import argparse
import collections
import json
import random
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.request

from client import BIRD_DIR, ROOT, STATE_DIR

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
RESULTS = STATE_DIR / "results_A.jsonl"            # no hints (default)
RESULTS_HINTS = STATE_DIR / "results_A_hints.jsonl"  # --hints: BIRD's official setting
INDUSTRY = {
    "financial": "Banking", "debit_card_specializing": "Payments / fuel retail",
    "california_schools": "Education", "thrombosis_prediction": "Healthcare (clinical lab)",
    "toxicology": "Chemistry / pharma", "formula_1": "Motorsport", "european_football_2": "Sports stats",
    "card_games": "Gaming / collectibles", "codebase_community": "Online Q&A community",
    "student_club": "Club finance / events", "superhero": "Entertainment",
}
TPM_LIMIT = 7000          # stay under Groq free tier's 8,000 tokens per minute
QUERY_SECONDS = 60        # a query running longer than this counts as failed
SLOW_GOLD = {518, 701}    # BIRD's own correct SQL takes over 60 s here (few indexes): left out of the sample
SYSTEM = ("You are an expert data analyst. Write exactly ONE SQLite SELECT query that answers the question, using only "
          "the tables and columns listed. Return only the SQL inside a ```sql code block, no explanation.")


class DailyLimit(Exception):
    pass


# ------------------------------------------------------------------------------------------------ setup

def groq_key():
    m = re.search(r'^GROQ_API_KEY=(.+)$', (ROOT / ".env").read_text(encoding="utf-8"), re.M)
    if not m or not m.group(1).strip().strip('"'):
        raise SystemExit("GROQ_API_KEY is not set in .env")
    return m.group(1).strip().strip('"')


def db_path(db_id, shuffled=False):
    p = STATE_DIR / "shuffled" / f"{db_id}.sqlite" if shuffled else BIRD_DIR / "dev_databases" / db_id / f"{db_id}.sqlite"
    return p if p.exists() else None


def schema_text(db_id):
    """Compact schema: CREATE TABLE lines exactly as stored in the database (columns, types, keys)."""
    con = sqlite3.connect(f"file:{db_path(db_id).as_posix()}?mode=ro", uri=True)
    rows = con.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND sql IS NOT NULL")
    text = "\n\n".join(re.sub(r"[ \t]+", " ", r[0]).strip() + ";" for r in rows)
    con.close()
    return text


def sample(questions, per_db, seed=42):
    by_db = collections.defaultdict(list)
    for q in questions:
        if q["question_id"] not in SLOW_GOLD:
            by_db[q["db_id"]].append(q)
    rng = random.Random(seed)
    picked = []
    for db in sorted(by_db):
        picked += sorted(rng.sample(by_db[db], min(per_db, len(by_db[db]))), key=lambda q: q["question_id"])
    return picked


# ------------------------------------------------------------------------------------------------ running SQL

def run_sql(path, sql):
    """Rows as a set, or raises. Read-only file + SELECT/WITH only + time limit."""
    if not re.match(r"^\s*(select|with)\b", sql, re.I):
        raise ValueError("not a SELECT query")
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    started = time.time()
    con.set_progress_handler(lambda: 1 if time.time() - started > QUERY_SECONDS else 0, 10000)
    try:
        return set(con.execute(sql).fetchall())
    finally:
        con.close()


def extract_sql(text):
    m = re.search(r"```(?:sql)?\s*(.*?)```", text or "", re.S | re.I)
    sql = (m.group(1) if m else text or "").strip().rstrip(";").strip()
    return sql or None


# ------------------------------------------------------------------------------------------------ Groq

class Pacer:
    """Keeps the last minute's tokens under the free tier's per-minute limit."""
    def __init__(self):
        self.window = collections.deque()

    def wait(self, upcoming):
        while True:
            now = time.time()
            while self.window and now - self.window[0][0] > 60:
                self.window.popleft()
            used = sum(t for _, t in self.window)
            if used + upcoming <= TPM_LIMIT or not self.window:
                return
            time.sleep(max(1.0, 60 - (now - self.window[0][0])))

    def add(self, tokens):
        self.window.append((time.time(), tokens))


def ask_groq(key, model, messages, pacer, estimate):
    body = json.dumps({"model": model, "messages": messages, "temperature": 0, "max_tokens": 2000}).encode()
    for attempt in range(6):
        pacer.wait(estimate)
        req = urllib.request.Request(GROQ_URL, data=body, method="POST", headers={
            "Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "bird-sql-test/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.loads(r.read())
            usage = data.get("usage") or {}
            pacer.add(usage.get("total_tokens") or estimate)
            return data["choices"][0]["message"].get("content") or "", usage
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:500]
            if e.code == 429:
                wait = float(e.headers.get("retry-after") or 20)
                if "per day" in detail.lower() or "tpd" in detail.lower() or "rpd" in detail.lower() or wait > 300:
                    raise DailyLimit(detail) from None
                time.sleep(wait + 1)
                continue
            if e.code >= 500:
                time.sleep(10 * (attempt + 1))
                continue
            raise SystemExit(f"Groq refused the request ({e.code}): {detail}")
        except (urllib.error.URLError, TimeoutError):
            time.sleep(10 * (attempt + 1))
    raise SystemExit("Groq kept failing; try again later.")


# ------------------------------------------------------------------------------------------------ main

def score(q, sql):
    """correct / lucky (right on the original only) / wrong_result / sql_error / no_sql."""
    if not sql:
        return "no_sql", None
    out = {}
    for label, shuffled in (("original", False), ("shuffled", True)):
        path = db_path(q["db_id"], shuffled)
        if path is None:
            continue
        gold = run_sql(path, q["SQL"])
        try:
            pred = run_sql(path, sql)
        except Exception as error:   # noqa: BLE001 - any failure of the model's SQL is a wrong answer
            return "sql_error", str(error)[:200]
        out[label] = pred == gold
    if not out["original"]:
        return "wrong_result", None
    if out.get("shuffled") is False:
        return "lucky", "right on the original, wrong on the shuffled copy"
    return "correct", None


def run(args):
    questions = json.loads((BIRD_DIR / "mini_dev_sqlite.json").read_text(encoding="utf-8"))
    todo = sample(questions, args.per_db)
    done = {json.loads(l)["question_id"] for l in RESULTS.read_text(encoding="utf-8").splitlines() if l.strip()} \
        if RESULTS.exists() else set()
    todo = [q for q in todo if q["question_id"] not in done]
    if args.limit:
        todo = todo[:args.limit]
    print(f"{len(done)} already done, {len(todo)} to go (model {args.model}, hints {'on' if args.hints else 'off'})")
    key, pacer, schemas = groq_key(), Pacer(), {}
    for n, q in enumerate(todo, 1):
        schema = schemas.setdefault(q["db_id"], schema_text(q["db_id"]))
        user = f"Database schema:\n{schema}\n\nQuestion: {q['question']}"
        if args.hints and q.get("evidence"):
            user += f"\nHint: {q['evidence']}"
        messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]
        estimate = (len(SYSTEM) + len(user)) // 3 + 1500
        started = time.time()
        try:
            text, usage = ask_groq(key, args.model, messages, pacer, estimate)
        except DailyLimit as limit:
            print(f"\nStopped: Groq's daily limit is reached ({limit}).\nRun the same command again tomorrow - "
                  f"it continues from question {n} of {len(todo)}.")
            return
        sql = extract_sql(text)
        verdict, note = score(q, sql)
        row = {"question_id": q["question_id"], "db_id": q["db_id"], "difficulty": q["difficulty"],
               "question": q["question"], "verdict": verdict, "note": note, "sql": sql, "gold_sql": q["SQL"],
               "input_tokens": usage.get("prompt_tokens"), "output_tokens": usage.get("completion_tokens"),
               "seconds": round(time.time() - started, 1), "model": args.model, "hints": args.hints}
        with RESULTS.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
        print(f"[{n}/{len(todo)}] {q['db_id']:24} {q['difficulty']:11} {verdict:12} "
              f"tokens {row['input_tokens']}+{row['output_tokens']}", flush=True)
    print("\nAll sample questions done. See the summary: python tests/bird/sql_test.py --report")


def report():
    if not RESULTS.exists():
        raise SystemExit("Nothing has run yet.")
    rows = [json.loads(l) for l in RESULTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    by_db = collections.defaultdict(list)
    for r in rows:
        by_db[r["db_id"]].append(r)
    print(f"{'Industry':28}{'Database':26}{'Right':>7}{'Wrong':>7}{'Error':>7}{'Lucky':>7}")
    for db in sorted(by_db, key=lambda d: INDUSTRY.get(d, d)):
        c = collections.Counter(r["verdict"] for r in by_db[db])
        print(f"{INDUSTRY.get(db, '?'):28}{db:26}{c['correct']:>4}/{len(by_db[db]):<2}{c['wrong_result']:>7}"
              f"{c['sql_error'] + c['no_sql']:>7}{c['lucky']:>7}")
    c = collections.Counter(r["verdict"] for r in rows)
    d = collections.defaultdict(collections.Counter)
    for r in rows:
        d[r["difficulty"]][r["verdict"] == "correct"] += 1
    tin = sum(r["input_tokens"] or 0 for r in rows)
    tout = sum(r["output_tokens"] or 0 for r in rows)
    print(f"\nOverall: {c['correct']}/{len(rows)} right ({100 * c['correct'] / len(rows):.0f}%) - wrong answer "
          f"{c['wrong_result']}, SQL that failed {c['sql_error'] + c['no_sql']}, lucky (caught by shuffled copy) {c['lucky']}")
    official = c["correct"] + c["lucky"]   # BIRD's own scoring checks the original database only
    print(f"Official BIRD-style score (original database only): {official}/{len(rows)} "
          f"({100 * official / len(rows):.0f}%)")
    print("By difficulty: " + ", ".join(f"{k} {v[True]}/{v[True] + v[False]}" for k, v in sorted(d.items())))
    print(f"Groq tokens used: {tin:,} in + {tout:,} out = {tin + tout:,} (about {(tin + tout) // max(1, len(rows)):,} "
          "per question)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--per-db", type=int, default=5)
    parser.add_argument("--model", default="openai/gpt-oss-120b")
    parser.add_argument("--hints", action="store_true")
    parser.add_argument("--limit", type=int, default=0, help="run at most N questions this time")
    a = parser.parse_args()
    if a.hints:
        RESULTS = RESULTS_HINTS
    print(f"results file: {RESULTS}")
    sys.exit(report() if a.report else run(a))
