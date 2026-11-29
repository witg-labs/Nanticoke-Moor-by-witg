#!/usr/bin/env python3
"""Read-only audit for the Wright line package (Jequan <-> Clinton,
second line through Elizabeth Patience (Wright) Harmon 12036).
Run from the repo root on the PC:
  .venv/bin/python fixes/wright-line/audit_wright.py
Prints everything needed to arm the package spec. Changes nothing.
Updated 2026-11-29: also dumps 8712 and 8911 in full, the two
profiles the Horace follow-up package turns on.
"""
import json
import sqlite3
import sys

DB = "preservation_output/genealogy_preservation.db"

# Profiles the package plan touches directly (see SPEC.md).
PERSON_IDS = [12036, 9964, 9963, 10725, 12019, 9936, 766, 790]

# Further candidates named in the research report
# (wright-line-check-2026-11-28.md), dumped in full so the package
# can be armed in one pass:
#   10538 "Agnes V Wright"        - plausible Agnes V. Wright
#   7989  "Talbert Wright"        - plausible Warren Talbert Wright
#   7941  "Emily C. Johnson Wright" - plausible Emily C. Johnson
#   493   "David Wright Emily Johnson" - garbled merge, NOT David W.
#   774   "Elizabeth Patience Wright" (b. 1850) - the elder namesake
EXTRA_PERSON_IDS = [10538, 7989, 7941, 493, 774]

# The Horace follow-up package turns on two profiles the first
# audit pass did not dump in full:
#   8712 "George Harvey Morris" - 10538's stored spouse (row 1182),
#        identified in the compilation as Horace's father Harvey
#   8911 - already linked as 10538's child (child_of row 1184,
#        parent_of row 31256); may be Horace E. Wright, but his
#        person row was never read, so the Wright line package
#        created no Horace profile and made no link to 9964.
# Dumping both in full lets the next run settle 8911's identity.
FOLLOWUP_PERSON_IDS = [8712, 8911]

NAME_PATTERNS = ("%David%Wright%", "%Warren%Wright%", "%Talbert%",
                 "%Horace%Wright%", "%Agnes%Wright%", "%Emily%Johnson%",
                 "%Emily%Wright%", "%Nicholas%Wright%", "%Maria%Sockum%",
                 "%Harvey%Morris%", "%Arabella%", "%John Wingate Morris%")

SOURCE_PATTERNS = ("%wright%", "%Wright%", "%paf%", "%PAF%",
                   "%Nicholas%", "%Whittington%", "%Handsor%")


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

    for pid in PERSON_IDS + EXTRA_PERSON_IDS + FOLLOWUP_PERSON_IDS:
        print(f"\n=== PERSON {pid} ===")
        dump_person(cur, cur2, pid)

    print("\n=== NAME SEARCHES ===")
    found_ids = set()
    for pat in NAME_PATTERNS:
        rows = cur.execute(
            "SELECT person_id, name, birth_info, death_info "
            "FROM persons WHERE name LIKE ? ORDER BY person_id",
            (pat,)).fetchall()
        print(pat, [dict(r) for r in rows])
        for r in rows:
            found_ids.add(r["person_id"])

    print("\n=== RELATIONSHIPS FOR NAME-SEARCH HITS ===")
    already = set(PERSON_IDS) | set(EXTRA_PERSON_IDS)
    for pid in sorted(found_ids - already):
        print(f"-- relationships for {pid} --")
        for r in cur.execute(
                "SELECT * FROM relationships WHERE person_a_id=? "
                "OR person_b_id=? ORDER BY id", (pid, pid)):
            print(dict(r))

    print("\n=== CANDIDATE SOURCES ===")
    for pat in SOURCE_PATTERNS:
        rows = cur.execute(
            "SELECT source_id, title, url, dataset FROM sources "
            "WHERE title LIKE ? ORDER BY source_id", (pat,)).fetchall()
        print(pat, "count", len(rows))
        for r in rows[:40]:
            print("   ", dict(r))

    con.close()


if __name__ == "__main__":
    sys.exit(main())
