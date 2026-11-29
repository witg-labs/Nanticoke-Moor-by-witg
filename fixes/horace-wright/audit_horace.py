#!/usr/bin/env python3
"""Read-only audit for the Horace Wright package (follow-up to
the Wright line package: Horace E. Wright, son of Agnes V.
Wright 10538, father of Agnes Beatrice Wright 9964).
Run from the repo root on the PC:
  .venv/bin/python fixes/horace-wright/audit_horace.py
Prints everything needed to confirm the armed package gates
against the live DB before the apply runs. Changes nothing.
"""
import json
import sqlite3
import sys

DB = "preservation_output/genealogy_preservation.db"

# Profiles the package touches or fences, dumped in full:
#   10538 "Agnes V Wright"        - Horace's mother
#   8712  "George Harvey Morris"  - her spouse, the compilation's
#                                   Harvey Morris, Horace's father
#   9963  "Arabella B. Wright"    - Horace's wife (stored under
#                                   her married name; fenced for
#                                   the name ruling)
#   9964  "Agnes Beatrice Wright" - Horace's daughter
#   8911  "David Wesley Morris"   - 10538's other son; settled
#                                   NOT Horace; fenced out
PERSON_IDS = [9963, 9964, 10538, 8712, 8911]

NAME_PATTERNS = ("%Horace%",)

SOURCE_IDS = (611, 615, 146)


def dump_person(cur, cur2, pid):
    row = cur.execute("SELECT * FROM persons WHERE person_id=?",
                      (pid,)).fetchone()
    print(dict(row) if row else "NOT FOUND")
    print("-- facts + citations --")
    facts = cur.execute(
        "SELECT * FROM facts WHERE person_id=? ORDER BY fact_id",
        (pid,)).fetchall()
    for f in facts:
        print(dict(f))
        for c in cur2.execute(
                "SELECT * FROM citations WHERE fact_id=? "
                "ORDER BY citation_id", (f["fact_id"],)):
            print("   cit", dict(c))
    print("-- relationships (both directions) --")
    for r in cur.execute(
            "SELECT * FROM relationships WHERE person_a_id=? "
            "OR person_b_id=? ORDER BY id", (pid, pid)):
        print(dict(r))


def main():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    cur2 = con.cursor()

    print("=== COUNTS ===")
    for t in ("persons", "facts", "citations", "relationships",
              "sources", "person_photos"):
        print(t, cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])
    print("max person_id", cur.execute(
        "SELECT MAX(person_id) FROM persons").fetchone()[0])
    print("max source_id", cur.execute(
        "SELECT MAX(source_id) FROM sources").fetchone()[0])

    print("\n=== SCHEMA (NOT NULL / defaults) ===")
    for t in ("persons", "facts", "citations", "sources",
              "relationships"):
        cols = [(r["name"], r["type"], r["notnull"], r["dflt_value"])
                for r in cur.execute(f"PRAGMA table_info({t})")]
        print(t, json.dumps(cols))

    for pid in PERSON_IDS:
        print(f"\n=== PERSON {pid} ===")
        dump_person(cur, cur2, pid)

    print("\n=== NAME SEARCHES ===")
    for pat in NAME_PATTERNS:
        rows = cur.execute(
            "SELECT person_id, name, birth_info, death_info "
            "FROM persons WHERE name LIKE ? ORDER BY person_id",
            (pat,)).fetchall()
        print(pat, [dict(r) for r in rows])

    print("\n=== WRIGHT SOURCES ===")
    for sid in SOURCE_IDS:
        row = cur.execute(
            "SELECT source_id, title, url, dataset FROM sources "
            "WHERE source_id=?", (sid,)).fetchone()
        print(dict(row) if row else f"{sid} NOT FOUND")

    con.close()


if __name__ == "__main__":
    sys.exit(main())
