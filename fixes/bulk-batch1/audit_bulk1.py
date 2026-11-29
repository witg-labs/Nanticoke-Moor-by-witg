#!/usr/bin/env python3
"""Read-only audit for the Bulk Phase 2 Batch 1 split package.

Dumps counts and max ids, the schema (with nullability and
defaults) for every table the package touches, the full state
(person row, every fact with citations, every relationship in
both directions, person_photos rows) for the five split profiles
and the spouses/parents touching them, name searches for the
five new profile names, and both catalog rows
(unified_photo_catalog and photo_catalog) for the seven photos
the package gates on.

Run from the repo root:
  .venv/bin/python fixes/bulk-batch1/audit_bulk1.py > bulk1-audit.txt
Changes nothing.
"""
import sqlite3
from pathlib import Path

DB = Path("preservation_output/genealogy_preservation.db")
TARGETS = [135, 2470, 4906, 7356, 14,
           11873, 136, 2372, 12, 183, 186]
PHOTOS = [480, 482, 2651, 2652, 3171, 790, 2260]
SEARCHES = ["%Donald Coker%", "%Mary Wright%",
            "%Donald Marvin Durham%", "%Frederick Seeney%",
            "%Obediah Cott%"]
SCHEMA_TABLES = ("persons", "facts", "citations", "relationships",
                 "sources", "person_photos",
                 "unified_photo_catalog", "photo_catalog")


def main():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    # Second cursor for inner citation loops: never share one
    # cursor between an outer facts loop and an inner loop.
    cur2 = con.cursor()

    print("=== COUNTS ===")
    for t in ("persons", "facts", "citations", "relationships",
              "sources", "person_photos"):
        print(t, cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])
    print("max person_id",
          cur.execute("SELECT MAX(person_id) FROM persons").fetchone()[0])
    print("max fact_id",
          cur.execute("SELECT MAX(fact_id) FROM facts").fetchone()[0])
    print("max citation_id",
          cur.execute("SELECT MAX(citation_id) FROM citations").fetchone()[0])
    print("max relationship_id",
          cur.execute("SELECT MAX(id) FROM relationships").fetchone()[0])
    print("max source_id",
          cur.execute("SELECT MAX(source_id) FROM sources").fetchone()[0])

    print("\n=== SCHEMA ===")
    for t in SCHEMA_TABLES:
        print(f"-- {t}")
        for r in cur.execute(f"PRAGMA table_info({t})"):
            print("  ", dict(r))
        for r in cur.execute(
                "SELECT type, name, sql FROM sqlite_master WHERE "
                "tbl_name=? AND type='index'", (t,)):
            print("   index", dict(r))

    print("\n=== NAME SEARCHES ===")
    for pat in SEARCHES:
        print(f"-- {pat}")
        for r in cur.execute(
                "SELECT person_id, name, birth_info, death_info "
                "FROM persons WHERE name LIKE ? ORDER BY "
                "person_id", (pat,)):
            print(dict(r))

    for pid in TARGETS:
        prow = cur.execute("SELECT * FROM persons WHERE "
                           "person_id=?", (pid,)).fetchone()
        print(f"\n=== PERSON {pid} ===")
        print(dict(prow) if prow else "MISSING")
        facts = cur.execute("SELECT * FROM facts WHERE "
                            "person_id=? ORDER BY fact_id",
                            (pid,)).fetchall()
        for f in facts:
            print(dict(f))
            for c in cur2.execute(
                    "SELECT * FROM citations WHERE fact_id=? "
                    "ORDER BY citation_id", (f["fact_id"],)):
                print("   cit", dict(c))
        print("-- relationships (both directions) --")
        for r in cur.execute(
                "SELECT * FROM relationships WHERE "
                "person_a_id=? OR person_b_id=? ORDER BY id",
                (pid, pid)):
            print(dict(r))
        print("-- person_photos --")
        for r in cur.execute(
                "SELECT * FROM person_photos WHERE person_id=?",
                (pid,)):
            print(dict(r))

    print("\n=== PHOTO CATALOG ROWS ===")
    for ph in PHOTOS:
        print(f"-- photo {ph}")
        for tbl in ("unified_photo_catalog", "photo_catalog"):
            r = cur.execute(f"SELECT * FROM {tbl} WHERE "
                            "photo_id=?", (ph,)).fetchone()
            print(f"   {tbl}:", dict(r) if r else "MISSING")
    con.close()


if __name__ == "__main__":
    main()
