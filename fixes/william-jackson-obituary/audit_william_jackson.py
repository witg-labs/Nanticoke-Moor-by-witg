#!/usr/bin/env python3
"""William E. Jackson obituary package audit (READ-ONLY).

Dumps profile 12019 (William Edward Jackson Sr) in full: person row,
every fact with citations, every stored relationship row (both
directions), and photo rows. Context: his parents (Samuel Benton
Jackson Sr; Agnes Beatrice Wright 9964), his wife Allece Dorene Clark
Jackson if linked, and every sibling currently linked to either
parent, so the package can place brother Bruce L. Jackson (d. 12 Jun
1999, per his own obituary in the Mitsawokett obituary collection)
correctly. Also a name search for any existing Bruce Jackson profile,
and the six gated counts.

Basis: the 2026-11-30 research filing (his own obituary, Watson
Funeral Home, published 16 Jul 2003; his mother Agnes G. Jackson's
obituary naming him a surviving son; Bruce's obituary). Conflicts are
carried as flags, not fixes: birth day 7 Oct (SSDI) vs 9 Oct 1930
(family pages); burial 19 Jul 2003 (family pages) vs the obituary's
Friday 18 Jul 2003 service. Nothing in this audit changes the DB.

Two-cursor pattern throughout.

Usage:
    python3 audit_william_jackson.py [path-to-db] > william-jackson-audit.txt
"""

import json
import sqlite3
import sys

DEFAULT_DB = (
    "/home/jequan/Desktop/Antigravity Projects/"
    "tidewater-archiver/preservation_output/"
    "genealogy_preservation.db"
)

TARGET = 12019
NAME_PATTERNS = ["%Bruce%Jackson%", "%Samuel%Jackson%", "%Agnes%Wright%",
                 "%Allece%", "%Dorene%"]


def dump_person(cur, cur2, person_id, full=True):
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
    if not full:
        return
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
    dump_person(cur, cur2, TARGET)
    # Family context: everyone linked to 12019, dumped in full for
    # parents/spouse and as one-liners for siblings.
    cur.execute("SELECT person_a_id, person_b_id, relationship_type "
                "FROM relationships WHERE person_a_id = ? OR "
                "person_b_id = ?", (TARGET, TARGET))
    linked = set()
    for a, b, _t in cur.fetchall():
        linked.add(a)
        linked.add(b)
    linked.discard(TARGET)
    print("#" * 70)
    print("LINKED PROFILES: %s" % sorted(linked))
    for pid in sorted(linked):
        dump_person(cur, cur2, pid)
    # Children of the parents (sibling set), one line each.
    parent_ids = [p for p in sorted(linked)]
    for pid in parent_ids:
        cur.execute("SELECT person_a_id FROM relationships WHERE "
                    "person_b_id = ? AND relationship_type = 'child_of' "
                    "ORDER BY person_a_id", (pid,))
        kids = [r[0] for r in cur.fetchall()]
        if kids:
            print("-" * 70)
            print("CHILDREN OF %s: %s" % (pid, kids))
            for kid in kids:
                cur.execute("SELECT person_id, name, birth_info, "
                            "death_info FROM persons WHERE person_id = ?",
                            (kid,))
                print("  %s" % json.dumps(cur.fetchone(),
                                          ensure_ascii=False))
    con.close()


if __name__ == "__main__":
    main()
