#!/usr/bin/env python3
"""Read-only audit for the Harmon lineage package.

Dumps the person row, every fact with citations, every relationship
in both directions, and person_photos rows for the lineage targets,
plus reusable sources and name searches for the wives to be created.

Run from the repo root:
  .venv/bin/python fixes/harmon-lineage/audit_harmon.py > harmon-audit.txt
Changes nothing.
"""
import sqlite3
from pathlib import Path

DB = Path("preservation_output/genealogy_preservation.db")
TARGETS = [8862, 2098, 10554, 10540, 10546, 11663, 9982, 9983, 2070,
           5808, 5921, 10214, 5839, 790, 766, 767]
SEARCHES = ["%Comfort%", "%Eunice%Carmean%", "%Lavina%", "%Vina%",
            "%Elizabeth%Wright%", "%Jane Harmon%", "%Patience%"]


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

    print("\n=== REUSABLE SOURCES (79, 115, 667) ===")
    for sid in (79, 115, 667):
        r = cur.execute("SELECT * FROM sources WHERE source_id=?",
                        (sid,)).fetchone()
        print(dict(r) if r else f"source {sid} MISSING")

    print("\n=== NAME SEARCHES ===")
    for pat in SEARCHES:
        print(f"-- {pat}")
        for r in cur.execute(
                "SELECT person_id, name, birth_info, death_info FROM"
                " persons WHERE name LIKE ? ORDER BY person_id", (pat,)):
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
