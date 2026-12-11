"""Step 4: connect the 11 BIRD SQLite databases to the local Hephaestus as company databases (read-only).

python tests/bird/connect.py        - skips databases that are already connected
Needs DATA_SOURCES_ALLOW_SQLITE=true in .env (local only).
"""
from client import BIRD_DIR, ApiError, call, load_state, login, save_state, workspace_id

INDUSTRY = {
    "financial": "Banking", "debit_card_specializing": "Payments / fuel retail",
    "california_schools": "Education", "thrombosis_prediction": "Healthcare (clinical lab)",
    "toxicology": "Chemistry / pharma", "formula_1": "Motorsport", "european_football_2": "Sports stats",
    "card_games": "Gaming / collectibles", "codebase_community": "Online Q&A community",
    "student_club": "Club finance / events", "superhero": "Entertainment",
}


def main():
    token = login()
    ws = workspace_id(token)
    sources = load_state("sources.json", {})
    existing = {s["name"]: s["id"] for s in call("GET", f"/workspaces/{ws}/data-sources", token=token)}
    for db_id, industry in INDUSTRY.items():
        name = f"BIRD {db_id}"
        if name in existing:
            sources[db_id] = existing[name]
            print(f"already connected  {db_id:26} id={existing[name]}")
            continue
        path = (BIRD_DIR / "dev_databases" / db_id / f"{db_id}.sqlite").as_posix()
        try:
            rec = call("POST", f"/workspaces/{ws}/data-sources", {
                "name": name, "url": f"sqlite:///{path}", "max_rows": 200,
                "description": f"BIRD benchmark database ({industry})."}, token, timeout=600)
        except ApiError as e:
            print(f"FAILED             {db_id:26} {e}")
            continue
        sources[db_id] = rec["id"]
        tables = (call("GET", f"/data-sources/{rec['id']}/schema", token=token) or {}).get("tables") or []
        print(f"connected          {db_id:26} id={rec['id']} tables={len(tables)}")
    save_state("sources.json", sources)
    print(f"\nworkspace {ws}; {len(sources)}/{len(INDUSTRY)} connected; saved to sources.json")


if __name__ == "__main__":
    main()
