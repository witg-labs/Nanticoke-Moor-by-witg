#!/usr/bin/env python3
"""Read-only audit for the Carney/Miller family package.
Run from the repo root on the PC:
  .venv/bin/python fixes/carney-miller-family/audit_carney.py
Prints everything needed to arm the package spec. Changes nothing.
"""
import json
import sqlite3
import sys

DB = "preservation_output/genealogy_preservation.db"

TARGETS = [1693, 2208, 6459, 2204, 2205, 2207, 2210, 2211, 2212, 2270,
           175, 174]


def main():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    print("=== COUNTS ===")
    for t in ("persons", "facts", "citations", "relationships", "sources",
              "person_photos"):
        print(t, cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])
    print("max person_id", cur.execute(
        "SELECT MAX(person_id) FROM persons").fetchone()[0])
    print("max source_id", cur.execute(
        "SELECT MAX(source_id) FROM sources").fetchone()[0])

    print("\n=== SCHEMA (NOT NULL / defaults) ===")
    for t in ("persons", "facts", "citations", "relationships", "sources",
              "person_photos"):
        cols = [(r["name"], r["type"], r["notnull"], r["dflt_value"])
                for r in cur.execute(f"PRAGMA table_info({t})")]
        print(t, json.dumps(cols))

    print("\n=== NAME SEARCHES (collision + cluster check) ===")
    for pat in ("%Carney%", "%Debrix%", "%Enoch%", "%Phebe%", "%Phoebe%",
                "%Delorix%", "%Spruance%", "Thomas Miller",
                "Ella%Miller", "Sarah Concilor", "Sarah Miller"):
        rows = cur.execute(
            "SELECT person_id, name, birth_info, death_info, source_page "
            "FROM persons WHERE name LIKE ? ORDER BY person_id",
            (pat,)).fetchall()
        print(pat, [dict(r) for r in rows])

    for pid in TARGETS:
        print(f"\n=== PERSON {pid} ===")
        row = cur.execute("SELECT * FROM persons WHERE person_id=?",
                          (pid,)).fetchone()
        print(dict(row) if row else "NOT FOUND")
        print("-- facts + citations --")
        facts = cur.execute(
            "SELECT * FROM facts WHERE person_id=? ORDER BY fact_id",
            (pid,)).fetchall()
        for f in facts:
            print(dict(f))
            for c in cur.execute(
                    "SELECT * FROM citations WHERE fact_id=? "
                    "ORDER BY citation_id", (f["fact_id"],)).fetchall():
                print("   cit", dict(c))
        print("-- relationships (both directions) --")
        for r in cur.execute(
                "SELECT * FROM relationships WHERE person_a_id=? "
                "OR person_b_id=? ORDER BY id", (pid, pid)):
            print(dict(r))
        print("-- person_photos --")
        for r in cur.execute(
                "SELECT * FROM person_photos WHERE person_id=? "
                "ORDER BY id", (pid,)):
            print(dict(r))

    print("\n=== PHOTO 1527 ===")
    for t in ("unified_photo_catalog", "photo_catalog"):
        try:
            row = cur.execute(f"SELECT * FROM {t} WHERE photo_id=1527").fetchone()
            print(t, dict(row) if row else "no row")
        except sqlite3.Error as e:
            print(t, "ERROR", e)
    print("person_photos rows for photo 1527:",
          [dict(r) for r in cur.execute(
              "SELECT * FROM person_photos WHERE photo_id=1527 ORDER BY id")])

    print("\n=== SOURCES the package may reuse ===")
    for sid in (29, 445, 658, 853, 856):
        row = cur.execute("SELECT * FROM sources WHERE source_id=?",
                          (sid,)).fetchone()
        print(sid, dict(row) if row else "NOT FOUND")

    con.close()


if __name__ == "__main__":
    sys.exit(main())
