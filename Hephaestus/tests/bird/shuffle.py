"""Step 5: shuffled copies of small BIRD databases, to catch answers that are right only by luck.

python tests/bird/shuffle.py [db_id ...]     (default: the 4 smallest)

Each non-key column's values are shuffled across the rows of its table (same values, different rows). Key columns
(primary keys, declared foreign keys, and columns named id / *_id / *Id) are left alone so joins still connect.
A correct query gives the gold result on both the original and the copy; a lucky one usually does not.
Copies go to <BIRD_STATE_DIR>/shuffled/<db_id>.sqlite; the originals are never touched.
"""
import random
import re
import shutil
import sqlite3
import sys

from client import BIRD_DIR, STATE_DIR

DEFAULT = ["superhero", "toxicology", "student_club", "thrombosis_prediction"]
KEY_NAME = re.compile(r"(^id$|_id$|[a-z]Id$|ID$)")


def key_columns(con, table):
    info = con.execute(f'PRAGMA table_info("{table}")').fetchall()
    keys = {c[1] for c in info if c[5]}                                    # primary key
    keys |= {fk[3] for fk in con.execute(f'PRAGMA foreign_key_list("{table}")')}   # this table's foreign keys
    keys |= {c[1] for c in info if KEY_NAME.search(c[1])}
    return [c[1] for c in info], keys


def referenced_columns(con, tables):
    """Columns that another table's foreign key points at - also kept."""
    out = set()
    for t in tables:
        for fk in con.execute(f'PRAGMA foreign_key_list("{t}")'):
            out.add((fk[2], fk[4]))
    return out


def shuffle_db(db_id, seed=7):
    src = BIRD_DIR / "dev_databases" / db_id / f"{db_id}.sqlite"
    dst = STATE_DIR / "shuffled" / f"{db_id}.sqlite"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    rng = random.Random(seed)
    con = sqlite3.connect(dst)
    tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
    referenced = referenced_columns(con, tables)
    report = []
    for t in tables:
        cols, keys = key_columns(con, t)
        keys |= {c for (rt, c) in referenced if rt == t and c}
        movable = [c for c in cols if c not in keys]
        rows = con.execute(f'SELECT {", ".join(f"{chr(34)}{c}{chr(34)}" for c in cols)} FROM "{t}"').fetchall()
        if not movable or len(rows) < 2:
            report.append((t, len(rows), 0))
            continue
        columns = {c: [r[i] for r in rows] for i, c in enumerate(cols)}
        for c in movable:
            rng.shuffle(columns[c])
        new_rows = list(zip(*(columns[c] for c in cols)))
        con.execute(f'DELETE FROM "{t}"')
        con.executemany(f'INSERT INTO "{t}" VALUES ({", ".join("?" * len(cols))})', new_rows)
        report.append((t, len(rows), len(movable)))
    con.commit()
    con.execute("VACUUM")
    con.close()
    return dst, report


if __name__ == "__main__":
    for db in sys.argv[1:] or DEFAULT:
        path, report = shuffle_db(db)
        moved = ", ".join(f"{t}({n} rows, {m} cols)" for t, n, m in report)
        print(f"{db}: {path}\n   shuffled: {moved}")
