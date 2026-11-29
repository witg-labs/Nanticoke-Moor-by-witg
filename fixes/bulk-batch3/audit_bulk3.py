#!/usr/bin/env python3
"""Bulk Batch 3 audit (READ-ONLY).

Dumps, in full, every profile the bulk-batch3 package touches, plus:
  - every stored relationship row for the two endpoint-armed pairs
    (510<->752 and 75<->11873, all types, both directions, row ids
    included) so the shipped spec's gates can be re-armed from live
    state before the apply is sent (Batch 3 runs after Batch 2, and
    profile 75's pre-state will differ from the combined audit);
  - the fact_quality_flags rows (if any) for the seven flag targets;
  - context profiles 315 (Edward Morgan conflation behind the 11770
    register decision) and 409 (fenced John A. Jackson facts);
  - the six gated table counts.

Uses the two-cursor pattern throughout: facts are fetchall'd on one
cursor while citations are read on a second cursor (a shared cursor
corrupts the outer loop; that bug bit the Carney and Ep9 audits).

Usage:
    python3 audit_bulk3.py [path-to-db] > bulk3-audit.txt
"""

import json
import os
import sqlite3
import sys

DEFAULT_DB = (
    "/home/jequan/Desktop/Antigravity Projects/"
    "lynncjackson-genealogy-scraper/preservation_output/"
    "genealogy_preservation.db"
)

TOUCHED = [416, 119, 193, 286, 576, 410, 510, 752, 5971, 6787, 7, 31,
           2266, 503, 75, 11873]
CONTEXT = [315, 409]
PAIRS = [(510, 752), (75, 11873)]
FLAG_FACTS = [11695, 11762, 1119, 1699, 1700, 6098, 15813]


def dump_person(cur, cur2, person_id):
    cur.execute("SELECT * FROM persons WHERE person_id = ?",
                (person_id,))
    row = cur.fetchone()
    print("=" * 70)
    if row is None:
        print("PERSON %s: NOT FOUND" % person_id)
        return
    cols = [d[0] for d in cur.description]
    print("PERSON %s" % json.dumps(dict(zip(cols, row)),
                                   ensure_ascii=False))
    cur.execute("SELECT * FROM facts WHERE person_id = ? "
                "ORDER BY fact_id", (person_id,))
    facts = cur.fetchall()
    fcols = [d[0] for d in cur.description]
    for frow in facts:
        fact = dict(zip(fcols, frow))
        print("  FACT %s" % json.dumps(fact, ensure_ascii=False))
        cur2.execute("SELECT * FROM citations WHERE fact_id = ? "
                     "ORDER BY citation_id", (fact["fact_id"],))
        ccols = [d[0] for d in cur2.description]
        for crow in cur2.fetchall():
            print("    CIT %s" % json.dumps(dict(zip(ccols, crow)),
                                            ensure_ascii=False))
    cur.execute("SELECT * FROM relationships WHERE person_a_id = ? "
                "OR person_b_id = ? ORDER BY id",
                (person_id, person_id))
    rcols = [d[0] for d in cur.description]
    for rrow in cur.fetchall():
        print("  REL %s" % json.dumps(dict(zip(rcols, rrow)),
                                      ensure_ascii=False))
    cur.execute("SELECT * FROM person_photos WHERE person_id = ? "
                "ORDER BY id", (person_id,))
    pcols = [d[0] for d in cur.description]
    for prow in cur.fetchall():
        print("  PHOTO %s" % json.dumps(dict(zip(pcols, prow)),
                                        ensure_ascii=False))


def main():
    db_path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DB
    if not os.path.exists(db_path):
        print("DB not found: %s" % db_path)
        return 1
    conn = sqlite3.connect("file:%s?mode=ro" % db_path, uri=True)
    try:
        cur = conn.cursor()
        cur2 = conn.cursor()
        print("BULK BATCH 3 AUDIT (read-only)")
        print("DB: %s" % db_path)
        for table in ("persons", "facts", "citations", "relationships",
                      "sources", "person_photos"):
            cur.execute("SELECT COUNT(*) FROM %s" % table)
            print("COUNT %s = %d" % (table, cur.fetchone()[0]))
        cur.execute("SELECT MAX(person_id) FROM persons")
        print("MAX person_id = %s" % cur.fetchone()[0])
        for pid in TOUCHED + CONTEXT:
            dump_person(cur, cur2, pid)
        print("=" * 70)
        print("ENDPOINT PAIRS (all stored rows, both directions):")
        for a_id, b_id in PAIRS:
            cur.execute(
                "SELECT * FROM relationships WHERE "
                "((person_a_id = ? AND person_b_id = ?) OR "
                "(person_a_id = ? AND person_b_id = ?)) ORDER BY id",
                (a_id, b_id, b_id, a_id))
            rcols = [d[0] for d in cur.description]
            rows = cur.fetchall()
            print("PAIR %s <-> %s: %d row(s)" % (a_id, b_id, len(rows)))
            for rrow in rows:
                print("  REL %s" % json.dumps(dict(zip(rcols, rrow)),
                                              ensure_ascii=False))
        print("=" * 70)
        print("FACT_QUALITY_FLAGS for flag targets:")
        for fact_id in FLAG_FACTS:
            cur.execute("SELECT * FROM fact_quality_flags "
                        "WHERE fact_id = ?", (fact_id,))
            qcols = [d[0] for d in cur.description]
            rows = cur.fetchall()
            print("FACT %s: %d flag row(s)" % (fact_id, len(rows)))
            for qrow in rows:
                print("  FLAG %s" % json.dumps(dict(zip(qcols, qrow)),
                                               ensure_ascii=False))
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
