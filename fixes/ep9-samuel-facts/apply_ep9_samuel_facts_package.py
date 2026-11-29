#!/usr/bin/env python3
"""Apply the Episode 9 Samuel Thompson Jr facts package to the live
preservation DB.

Adds three cited facts the Episode 9 research (2026-11-28) proved
but profile 8169 does not yet carry: his 1940 census enumeration
(ED 3-29, sheet 2B, household 45, FamilySearch ark VRZ2-26G), his
occupation (truck driver, Delaware State News obituary, 15 Apr
2006, GenealogyBank ark QKTW-P2FX), and his burial at Millsboro
(town only; no cemetery is named in any record found, and the fact
says so). Two new sources carry the citations. A notes append
records the open birth-date conflict (funeral program 27 Sep 1930
Lewes vs NUMIDENT 7 Sep 1929 Millsboro vs the superseded vital
return's 22 Sep 1929 Newark) with the Delaware Public Archives
search named as the pending decider. Nothing else changes: no
birth date change, no marriage change, no Martha maiden-name
change, nothing detached.

Safety: schema-discovering, backup first, single transaction, hard
pre-state gates (global counts, 8169's exact person row, its exact
six-fact id set, and the absence of any 1940 Census, Occupation,
or Burial fact on 8169), idempotent on its marker in 8169's notes,
stop on any surprise. Every armed id is read from the package
JSON; the script hard-codes none of them.
Run from the repo root:  .venv/bin/python fixes/ep9-samuel-facts/apply_ep9_samuel_facts_package.py
Then run the pipeline export and commit the package files plus the
regenerated frontend/public/api/** exports.
"""
import glob
import json
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC = json.loads((HERE / "ep9_samuel_facts_package.json").read_text())
MARKER = SPEC["marker"]
DB = Path("preservation_output/genealogy_preservation.db")
COUNT_TABLES = ("persons", "facts", "citations", "relationships",
                "sources")


def fail(msg):
    print("ABORT:", msg)
    sys.exit(1)


def dataset_from_source(cur, sid):
    row = cur.execute("SELECT dataset FROM sources WHERE source_id=?",
                      (sid,)).fetchone()
    if row is None:
        fail(f"dataset_from_source: source {sid} not found")
    return row[0]


def resolve_sources(cur, spec):
    """Idempotent: reuse a source row with the same title if present."""
    out = {}
    for s in spec["new_sources"]:
        row = cur.execute("SELECT source_id FROM sources WHERE title=?",
                          (s["title"],)).fetchone()
        if row:
            out[s["key"]] = row[0]
            continue
        ds = s.get("dataset_literal") or dataset_from_source(
            cur, s["dataset_from_source"])
        cur.execute("INSERT INTO sources (title, url, dataset) "
                    "VALUES (?,?,?)", (s["title"], s["url"], ds))
        out[s["key"]] = cur.lastrowid
    return out


def main():
    if not DB.exists():
        fail(f"DB not found at {DB}")
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = DB.with_suffix(f".db.backup-{ts}")
    shutil.copy2(DB, backup)
    print("backup:", backup)

    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    ec = SPEC["expected_counts"]
    g = SPEC["gates"]["person_8169"]
    pid = g["person_id"]

    # Idempotency: if 8169's notes already carry the package
    # marker, the package has run.
    row = cur.execute("SELECT notes FROM persons WHERE person_id=?",
                      (pid,)).fetchone()
    if row is None:
        fail(f"person {pid} not found")
    if MARKER in (row[0] or ""):
        print("ALREADY APPLIED (marker present); nothing to do.")
        return

    # ---------- PRE-STATE GATES ----------
    counts = {t: cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in COUNT_TABLES}
    for t in counts:
        if counts[t] != ec[f"{t}_before"]:
            fail(f"pre-state {t}={counts[t]} != expected {ec[f'{t}_before']}")
    photos_before = cur.execute(
        "SELECT COUNT(*) FROM person_photos").fetchone()[0]
    print("pre-state counts OK:", counts)

    # 8169: exact person row fields.
    prow = cur.execute(
        "SELECT name, source_page, birth_info, death_info, notes,"
        " dataset_source, evidence_level FROM persons WHERE "
        "person_id=?", (pid,)).fetchone()
    armed_row = (g["name"], g["source_page"], g["birth_info"],
                 g["death_info"], g["notes"], g["dataset_source"],
                 g["evidence_level"])
    if not prow or tuple(prow) != armed_row:
        fail(f"8169 person gate failed: {tuple(prow) if prow else prow}"
             f" != {armed_row}")

    # 8169: exact fact id set.
    f8169 = sorted(r[0] for r in cur.execute(
        "SELECT fact_id FROM facts WHERE person_id=?", (pid,)))
    if f8169 != sorted(g["fact_ids"]):
        fail(f"8169 fact set gate failed: {f8169} != {g['fact_ids']}")
    if len(f8169) != ec["facts_8169_before"]:
        fail(f"8169 fact count gate: {len(f8169)}")

    # 8169: the facts this package adds must not already exist.
    for a in g["absent_facts"]:
        if "date_string" in a:
            n = cur.execute(
                "SELECT COUNT(*) FROM facts WHERE person_id=? AND "
                "fact_type=? AND date_string=?",
                (pid, a["fact_type"], a["date_string"])).fetchone()[0]
        else:
            n = cur.execute(
                "SELECT COUNT(*) FROM facts WHERE person_id=? AND "
                "fact_type=?", (pid, a["fact_type"])).fetchone()[0]
        if n:
            fail(f"8169 absence gate failed: {n} {a['fact_type']} "
                 f"fact(s) already present")
    print("armed row gates OK")

    # ---------- APPLY ----------
    srcmap = resolve_sources(cur, SPEC)
    print("sources:", srcmap)

    new_fact_ids = []
    for a in SPEC["add_facts_existing"]:
        cur.execute(
            "INSERT INTO facts (person_id, fact_type, date_string,"
            " place_string, value_string) VALUES (?,?,?,?,?)",
            (a["person_id"], a["fact_type"], a["date_string"],
             a["place_string"], a["value_string"]))
        fid = cur.lastrowid
        new_fact_ids.append(fid)
        for c in a["citations"]:
            sid = c["source_id"] if "source_id" in c else srcmap[c["source"]]
            cur.execute(
                "INSERT INTO citations (fact_id, source_id, evidence_text)"
                " VALUES (?,?,?)", (fid, sid, c["evidence_text"]))
    print("new facts:", new_fact_ids)

    for n in SPEC["notes_appends"]:
        row = cur.execute("SELECT notes FROM persons WHERE person_id=?",
                          (n["person_id"],)).fetchone()
        if row is None:
            fail(f"notes append target {n['person_id']} not found")
        notes = row[0] or ""
        if MARKER not in notes:
            notes = (notes + f"\n{MARKER} " + n["text"]).strip()
            cur.execute("UPDATE persons SET notes=? WHERE person_id=?",
                        (notes, n["person_id"]))

    # ---------- POST-STATE GATES ----------
    after = {t: cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
             for t in COUNT_TABLES}
    for t in after:
        if after[t] != ec[f"{t}_after"]:
            con.rollback()
            fail(f"post-state {t}={after[t]} != expected "
                 f"{ec[f'{t}_after']}; rolled back")
    photos_after = cur.execute(
        "SELECT COUNT(*) FROM person_photos").fetchone()[0]
    if photos_after != photos_before:
        con.rollback()
        fail(f"person_photos changed: {photos_before} -> "
             f"{photos_after}; rolled back")
    f8169 = cur.execute("SELECT COUNT(*) FROM facts WHERE person_id=?",
                        (pid,)).fetchone()[0]
    if f8169 != ec["facts_8169_after"]:
        con.rollback()
        fail(f"post fact count on 8169: {f8169}; rolled back")
    # Read back each new fact with its citation and source.
    for a, fid in zip(SPEC["add_facts_existing"], new_fact_ids):
        frow = cur.execute(
            "SELECT fact_type, date_string, place_string, value_string"
            " FROM facts WHERE fact_id=?", (fid,)).fetchone()
        if not frow or tuple(frow) != (a["fact_type"], a["date_string"],
                                       a["place_string"],
                                       a["value_string"]):
            con.rollback()
            fail(f"post read-back of new fact {fid} failed: {frow}; "
                 "rolled back")
        for c in a["citations"]:
            want_sid = (c["source_id"] if "source_id" in c
                        else srcmap[c["source"]])
            crow = cur.execute(
                "SELECT source_id, evidence_text FROM citations WHERE"
                " fact_id=?", (fid,)).fetchall()
            if (want_sid, c["evidence_text"]) not in [tuple(r)
                                                      for r in crow]:
                con.rollback()
                fail(f"post read-back of citation on fact {fid} "
                     f"failed: {crow}; rolled back")
    notes = cur.execute("SELECT notes FROM persons WHERE person_id=?",
                        (pid,)).fetchone()[0] or ""
    if notes.count(MARKER) != 1:
        con.rollback()
        fail(f"post read-back of notes marker failed: "
             f"{notes.count(MARKER)} occurrence(s); rolled back")
    print("post-state counts OK:", after)

    con.commit()
    con.close()
    print("COMMITTED. New fact ids:", new_fact_ids)

    # ---------- EXPORT ----------
    candidates = [p for pat in ("export_static_build_for_vercel.py",
                                "pipeline/export/export_static_build_for_vercel.py",
                                "export_data.py", "pipeline/export*.py",
                                "scripts/export*.py", "*/export_data.py")
                  for p in glob.glob(pat)]
    if candidates:
        print("running export:", candidates[0])
        subprocess.run([sys.executable, candidates[0]], check=True)
    else:
        print("WARNING: no export script found; run the pipeline export "
              "before committing.")


if __name__ == "__main__":
    main()
