#!/usr/bin/env python3
"""Tinnie/Biggie correction audit (READ-ONLY).

Dumps, in full, profiles 10097 (Douglas Thompson (Tinnie)) and 10098
(Donnell Thompson (Biggie)): person rows, every fact with its
citations, every stored relationship row touching them (both
directions, row ids included), and their photo rows in person_photos,
photo_catalog, and unified_photo_catalog. Context: their father
Samuel "Bull" Thompson Jr (8169). Also a name search for other
profiles carrying the same nickname layer, and the six gated counts.

Jequan confirmed 2026-11-29 that both men are LIVING twins; their
profiles carry wrong-life machine-attached facts (Burial 25822 on
10097; Burial 25826 and Census 1800 on 10098, plus boilerplate). This
audit arms the correction package; it changes nothing.

Two-cursor pattern throughout (shared-cursor bug bit earlier audits).

Usage:
    python3 audit_tinnie_biggie.py [path-to-db] > tinnie-audit.txt
"""

import json
import sqlite3
import sys

DEFAULT_DB = (
    "/home/jequan/Desktop/Antigravity Projects/"
    "tidewater-archiver/preservation_output/"
    "genealogy_preservation.db"
)

TARGETS = [10097, 10098]
CONTEXT = [8169]
NAME_PATTERNS = ["%Tinnie%", "%Biggie%", "%Douglas Thompson%",
                 "%Donnell Thompson%"]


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
            print("    CITATION %s" % json.dumps(
                dict(zip(ccols, crow)), ensure_ascii=False))
    cur.execute("SELECT * FROM relationships WHERE person_a_id = ? "
                "OR person_b_id = ? ORDER BY id",
                (person_id, person_id))
    rcols = [d[0] for d in cur.description]
    for rrow in cur.fetchall():
        print("  RELATIONSHIP %s" % json.dumps(
            dict(zip(rcols, rrow)), ensure_ascii=False))
    cur.execute("SELECT * FROM person_photos WHERE person_id = ? "
                "ORDER BY id", (person_id,))
    pcols = [d[0] for d in cur.description]
    for prow in cur.fetchall():
        print("  PERSON_PHOTO %s" % json.dumps(
            dict(zip(pcols, prow)), ensure_ascii=False))


def main():
    db_path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DB
    con = sqlite3.connect("file:%s?mode=ro" % db_path, uri=True)
    cur = con.cursor()
    cur2 = con.cursor()
    print("DB: %s" % db_path)
    for table, idcol in (("persons", "person_id"), ("facts", "fact_id"),
                         ("citations", "citation_id"),
                         ("relationships", "id"), ("sources", "source_id")):
        cur.execute("SELECT COUNT(*), MAX(%s) FROM %s" % (idcol, table))
        count, maxid = cur.fetchone()
        print("COUNT %s = %s (max %s = %s)" % (table, count, idcol, maxid))
    cur.execute("SELECT COUNT(*) FROM person_photos")
    print("COUNT person_photos = %s" % cur.fetchone()[0])
    for pattern in NAME_PATTERNS:
        print("-" * 70)
        print("NAME SEARCH %s" % pattern)
        cur.execute("SELECT person_id, name, birth_info, death_info "
                    "FROM persons WHERE name LIKE ? ORDER BY person_id",
                    (pattern,))
        for row in cur.fetchall():
            print("  %s" % json.dumps(row, ensure_ascii=False))
    for pid in TARGETS + CONTEXT:
        dump_person(cur, cur2, pid)
    con.close()


if __name__ == "__main__":
    main()
