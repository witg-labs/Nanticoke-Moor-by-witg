#!/usr/bin/env python3
"""Read-only audit for the bulk accuracy Phase 2 packages.

Dumps, for each of the 22 ruled profiles: the person row, every fact
with its citations, every relationship in both directions, and the
person_photos rows. Also searches for John A. Jackson (the combined
1939 ruling's target) and lists every Marriage fact whose value text
contains 'died on' (the ruled uniform-remedy bulk subset).

Run from the repo root:
  .venv/bin/python fixes/bulk-phase2/audit_bulk.py > bulk-audit.txt
Changes nothing.
"""
import sqlite3
from pathlib import Path

DB = Path("preservation_output/genealogy_preservation.db")
TARGETS = [135, 2470, 416, 4906, 7356, 119, 14, 193, 2266, 31, 337,
           409, 410, 6307, 75, 286, 503, 5971, 5091, 510, 6787, 7]


def main():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    print("=== COUNTS ===")
    for t in ("persons", "facts", "citations", "relationships",
              "sources", "person_photos"):
        print(t, cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])
    print("max person_id",
          cur.execute("SELECT MAX(person_id) FROM persons").fetchone()[0])
    print("max source_id",
          cur.execute("SELECT MAX(source_id) FROM sources").fetchone()[0])

    print("\n=== SCHEMA (persons/relationships/facts NOT NULL) ===")
    for t in ("persons", "relationships", "facts", "person_photos"):
        for r in cur.execute(f"PRAGMA table_info({t})"):
            if r[3] or r[4] is not None:
                print(t, dict(r))

    print("\n=== NAME SEARCH: John A. Jackson ===")
    for r in cur.execute(
            "SELECT person_id, name, birth_info, death_info FROM persons"
            " WHERE name LIKE '%John%Jackson%' ORDER BY person_id"):
        print(dict(r))

    print("\n=== MARRIAGE FACTS WITH 'died on' IN VALUE ===")
    for r in cur.execute(
            "SELECT fact_id, person_id, date_string, value_string FROM"
            " facts WHERE fact_type='Marriage' AND value_string LIKE"
            " '%died on%' ORDER BY person_id"):
        print(dict(r))

    for pid in TARGETS:
        prow = cur.execute("SELECT * FROM persons WHERE person_id=?",
                           (pid,)).fetchone()
        print(f"\n=== PERSON {pid} ===")
        print(dict(prow) if prow else "MISSING")
        facts = cur.execute("SELECT * FROM facts WHERE person_id=?"
                            " ORDER BY fact_id", (pid,)).fetchall()
        for f in facts:
            print(dict(f))
            for c in cur.execute(
                    "SELECT * FROM citations WHERE fact_id=?"
                    " ORDER BY citation_id", (f["fact_id"],)):
                print("   cit", dict(c))
        print("-- relationships (both directions) --")
        for r in cur.execute(
                "SELECT * FROM relationships WHERE person_a_id=? OR"
                " person_b_id=? ORDER BY id", (pid, pid)):
            print(dict(r))
        print("-- person_photos --")
        for r in cur.execute(
                "SELECT * FROM person_photos WHERE person_id=?",
                (pid,)):
            print(dict(r))
    con.close()


if __name__ == "__main__":
    main()
