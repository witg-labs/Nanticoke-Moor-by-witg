#!/usr/bin/env python3
"""Read-only audit for the Hersel Davis infant-pair package.

Dumps profiles 8158 (Hersel R. Davis), 2646 (Hershel Davis) and 12006
(Morris Davis) in full: person rows, facts with citations, quality
flags, relationships in both directions, photos and obituaries, plus
name searches and the full child set of 12006. Builds nothing; the
correction package is written against this output.
"""
import json
import os
import sqlite3
import sys

CANDIDATES = [
    os.path.join(os.getcwd(), "preservation_output", "genealogy_preservation.db"),
    "/home/jequan/Desktop/Antigravity Projects/tidewater-archiver/preservation_output/genealogy_preservation.db",
]


def find_db():
    for p in CANDIDATES:
        if os.path.exists(p):
            return p
    sys.exit("database not found in any known location")


def dump_person(cur, cur2, pid):
    row = cur.execute("SELECT * FROM persons WHERE person_id = ?", (pid,)).fetchone()
    if row is None:
        print(f"PERSON {pid}: NOT FOUND")
        return
    cols = [d[0] for d in cur.description]
    print("=" * 70)
    print("PERSON " + json.dumps(dict(zip(cols, row)), default=str))
    facts = cur.execute(
        "SELECT * FROM facts WHERE person_id = ? ORDER BY fact_id", (pid,)
    ).fetchall()
    fcols = [d[0] for d in cur.description]
    for f in facts:
        fd = dict(zip(fcols, f))
        print("  FACT " + json.dumps(fd, default=str))
        cits = cur2.execute(
            "SELECT * FROM citations WHERE fact_id = ? ORDER BY citation_id",
            (fd["fact_id"],),
        ).fetchall()
        ccols = [d[0] for d in cur2.description]
        for c in cits:
            print("    CITATION " + json.dumps(dict(zip(ccols, c)), default=str))
        flags = cur2.execute(
            "SELECT * FROM fact_quality_flags WHERE fact_id = ?", (fd["fact_id"],)
        ).fetchall()
        flcols = [d[0] for d in cur2.description]
        for fl in flags:
            print("    FLAG " + json.dumps(dict(zip(flcols, fl)), default=str))
    rels = cur.execute(
        "SELECT * FROM relationships WHERE person_a_id = ? OR person_b_id = ? ORDER BY id",
        (pid, pid),
    ).fetchall()
    rcols = [d[0] for d in cur.description]
    for r in rels:
        print("  RELATIONSHIP " + json.dumps(dict(zip(rcols, r)), default=str))
    photos = cur.execute(
        "SELECT * FROM person_photos WHERE person_id = ?", (pid,)
    ).fetchall()
    pcols = [d[0] for d in cur.description]
    for ph in photos:
        print("  PERSON_PHOTO " + json.dumps(dict(zip(pcols, ph)), default=str))
    obs = cur.execute(
        "SELECT * FROM person_obituaries WHERE person_id = ?", (pid,)
    ).fetchall()
    ocols = [d[0] for d in cur.description]
    for ob in obs:
        print("  PERSON_OBITUARY " + json.dumps(dict(zip(ocols, ob)), default=str))


def main():
    db = find_db()
    print("DB:", db)
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    cur = con.cursor()
    cur2 = con.cursor()
    for table, key in [
        ("persons", "person_id"),
        ("facts", "fact_id"),
        ("citations", "citation_id"),
        ("relationships", "id"),
        ("sources", "source_id"),
    ]:
        n, m = cur.execute(f"SELECT COUNT(*), MAX({key}) FROM {table}").fetchone()
        print(f"COUNT {table} = {n} (max {key} = {m})")
    n = cur.execute("SELECT COUNT(*) FROM person_photos").fetchone()[0]
    print(f"COUNT person_photos = {n}")
    for pat in ("%Hersel%", "%Hershel%"):
        print("-" * 70)
        print("NAME SEARCH", pat)
        for r in cur.execute(
            "SELECT person_id, name, birth_info, death_info FROM persons WHERE name LIKE ?",
            (pat,),
        ).fetchall():
            print(" ", r)
    for pid in (8158, 2646, 12006):
        dump_person(cur, cur2, pid)
    print("=" * 70)
    print("CHILDREN OF 12006 (child_of rows):")
    for (cid,) in cur.execute(
        "SELECT person_a_id FROM relationships WHERE person_b_id = 12006 "
        "AND relationship_type = 'child_of' ORDER BY person_a_id"
    ).fetchall():
        prow = cur.execute(
            "SELECT person_id, name, birth_info, death_info FROM persons WHERE person_id = ?",
            (cid,),
        ).fetchone()
        print(" ", prow)
    con.close()


if __name__ == "__main__":
    main()
