#!/usr/bin/env python3
"""Read-only audit for the Episode 9 Samuel Thompson Jr facts package.
Run from the repo root on the PC:
  .venv/bin/python fixes/ep9-samuel-facts/audit_ep9.py
Prints everything needed to arm the package spec. Changes nothing.
"""
import json
import sqlite3
import sys

DB = "preservation_output/genealogy_preservation.db"
PID = 8169


def main():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    print("=== COUNTS ===")
    for t in ("persons", "facts", "citations", "relationships", "sources"):
        print(t, cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])
    print("max source_id", cur.execute(
        "SELECT MAX(source_id) FROM sources").fetchone()[0])

    print("\n=== SCHEMA (NOT NULL / defaults) ===")
    for t in ("persons", "facts", "citations", "sources"):
        cols = [(r["name"], r["type"], r["notnull"], r["dflt_value"])
                for r in cur.execute(f"PRAGMA table_info({t})")]
        print(t, json.dumps(cols))

    print(f"\n=== PERSON {PID} ===")
    row = cur.execute("SELECT * FROM persons WHERE person_id=?",
                      (PID,)).fetchone()
    print(dict(row) if row else "NOT FOUND")
    print("-- facts + citations --")
    facts = cur.execute(
        "SELECT * FROM facts WHERE person_id=? ORDER BY fact_id",
        (PID,)).fetchall()
    cur2 = con.cursor()
    for f in facts:
        print(dict(f))
        for c in cur2.execute(
                "SELECT * FROM citations WHERE fact_id=? ORDER BY citation_id",
                (f["fact_id"],)):
            print("   cit", dict(c))
    print("-- relationships (both directions) --")
    for r in cur.execute(
            "SELECT * FROM relationships WHERE person_a_id=? "
            "OR person_b_id=? ORDER BY id", (PID, PID)):
        print(dict(r))

    print("\n=== CANDIDATE SOURCES ===")
    for pat in ("%1940%", "%Census%", "%Delaware State News%",
                "%GenealogyBank%", "%Newspaper%"):
        rows = cur.execute(
            "SELECT source_id, title, url, dataset FROM sources "
            "WHERE title LIKE ? ORDER BY source_id", (pat,)).fetchall()
        print(pat, [dict(r) for r in rows][:12])

    con.close()


if __name__ == "__main__":
    sys.exit(main())
