#!/usr/bin/env python3
"""Read-only audit for the Bulk Phase 2 Batch 2 split package.

Dumps counts and max ids, the schema (with nullability and
defaults) for every table the package touches, the full state
(person row, every fact with citations, every relationship in
both directions, person_photos rows) for the five split
profiles, the person row and relationships for the profiles
touching them, name searches for the five new profile names,
both catalog rows (unified_photo_catalog and photo_catalog)
for the nine photos the package gates on, and a compact
ARMED IDS section listing the stored relationship rows and
person_photos rows for the five targets with their DB ids —
the apply arms those rows by endpoints/photo, and this dump
is the confirmation pass before the apply is sent.

Run from the repo root:
  .venv/bin/python fixes/bulk-batch2/audit_bulk2.py > bulk2-audit.txt
Changes nothing.
"""
import sqlite3
from pathlib import Path

DB = Path("preservation_output/genealogy_preservation.db")
TARGETS = [337, 409, 6307, 75, 5091]
TOUCHING = [183, 186, 7978, 8791, 76, 11873]
PHOTOS = [3248, 1434, 3275, 3276, 3277, 376, 3051, 82, 907]
SEARCHES = ["%Hannah Durham%", "%Robert B. Jackson%",
            "%Patience Wright%", "%Sarah Carter%",
            "%Ridgeway%", "%Robert John%"]
SCHEMA_TABLES = ("persons", "facts", "citations", "relationships",
                 "sources", "person_photos",
                 "unified_photo_catalog", "photo_catalog")


def dump_person(cur, cur2, pid, full=True):
    prow = cur.execute("SELECT * FROM persons WHERE "
                       "person_id=?", (pid,)).fetchone()
    print(f"\n=== PERSON {pid} ===")
    print(dict(prow) if prow else "MISSING")
    if not prow:
        return
    if full:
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
        dump_person(cur, cur2, pid, full=True)
    for pid in TOUCHING:
        dump_person(cur, cur2, pid, full=False)

    print("\n=== PHOTO CATALOG ROWS ===")
    for ph in PHOTOS:
        print(f"-- photo {ph}")
        for tbl in ("unified_photo_catalog", "photo_catalog"):
            r = cur.execute(f"SELECT * FROM {tbl} WHERE "
                            "photo_id=?", (ph,)).fetchone()
            print(f"   {tbl}:", dict(r) if r else "MISSING")

    print("\n=== ARMED IDS (stored rows for the five targets) ===")
    for pid in TARGETS:
        print(f"-- person {pid} relationships")
        for r in cur.execute(
                "SELECT id, person_a_id, person_b_id, "
                "relationship_type, certainty FROM "
                "relationships WHERE person_a_id=? OR "
                "person_b_id=? ORDER BY id", (pid, pid)):
            print("  ", dict(r))
        print(f"-- person {pid} person_photos")
        for r in cur.execute(
                "SELECT id, person_id, photo_id, is_primary "
                "FROM person_photos WHERE person_id=? "
                "ORDER BY id", (pid,)):
            print("  ", dict(r))
    con.close()


if __name__ == "__main__":
    main()
