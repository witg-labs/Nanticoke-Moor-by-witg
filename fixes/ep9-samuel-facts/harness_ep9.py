#!/usr/bin/env python3
"""Standalone harness for the Episode 9 Samuel facts package.

Builds a mock DB at the live pre-state counts with profile 8169
seeded at its live person id and its six facts seeded with
auto-assigned mock ids. The armed fact ids in the shipped package
JSON are the LIVE ids, so the harness RE-ARMS a copy of the spec
from the mock it built (the gated fact id set is read back from
the mock, never inherited from the shipped JSON and never
hard-coded), runs the apply script against the re-armed copy, and
asserts the end state. The shipped JSON on disk is never modified.
NOT a pytest file.
Run: .venv/bin/python fixes/ep9-samuel-facts/harness_ep9.py
"""
import copy
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHIPPED = json.loads((HERE / "ep9_samuel_facts_package.json").read_text())
CHECKS = [0, 0]
ARMED = {}
PHOTOS_SEEDED = 10


def check(cond, label):
    CHECKS[0] += 1
    if cond:
        CHECKS[1] += 1
        print("  ok:", label)
    else:
        print("  FAIL:", label)


def build_mock(db):
    con = sqlite3.connect(db)
    cur = con.cursor()
    cur.executescript("""
    CREATE TABLE persons (person_id INTEGER PRIMARY KEY, name TEXT NOT NULL,
      source_page TEXT, birth_info TEXT, death_info TEXT, notes TEXT,
      dataset_source TEXT DEFAULT 'lynncjackson', first_name TEXT,
      middle_name TEXT, maiden_name TEXT, married_last_name TEXT,
      evidence_level INTEGER DEFAULT 1, suffix TEXT);
    CREATE TABLE facts (fact_id INTEGER PRIMARY KEY, person_id INTEGER,
      fact_type TEXT NOT NULL, date_string TEXT, place_string TEXT,
      value_string TEXT, place_id INTEGER);
    CREATE TABLE citations (citation_id INTEGER PRIMARY KEY,
      fact_id INTEGER, source_id INTEGER, evidence_text TEXT);
    CREATE TABLE relationships (id INTEGER PRIMARY KEY, person_a_id INTEGER,
      person_b_id INTEGER, relationship_type TEXT, evidence_text TEXT,
      certainty TEXT DEFAULT 'confirmed');
    CREATE TABLE sources (source_id INTEGER PRIMARY KEY, title TEXT,
      url TEXT, dataset TEXT);
    CREATE TABLE person_photos (id INTEGER PRIMARY KEY, person_id INTEGER,
      photo_id INTEGER, confidence_score REAL DEFAULT 1.0,
      is_primary INTEGER NOT NULL DEFAULT 0);
    """)
    # 8169 at its live id, with the exact audited person row.
    g = SHIPPED["gates"]["person_8169"]
    cur.execute(
        "INSERT INTO persons (person_id, name, source_page, birth_info,"
        " death_info, notes, dataset_source, first_name, middle_name,"
        " maiden_name, married_last_name, evidence_level, suffix)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (8169, g["name"], g["source_page"], g["birth_info"],
         g["death_info"], g["notes"], g["dataset_source"], "Samuel", "",
         "", "Thompson", g["evidence_level"], None))
    fillers = []
    fid = 1
    while 1 + len(fillers) < 3819:
        if fid != 8169:
            fillers.append((fid, f"Filler Person {fid}"))
        fid += 1
    cur.executemany("INSERT INTO persons (person_id, name) VALUES (?,?)",
                    fillers)
    # Sources: fillers to 2710.
    cur.executemany("INSERT INTO sources (source_id, title, dataset)"
                    " VALUES (?,?,?)",
                    [(i, f"Filler source {i}", "filler")
                     for i in range(1, 2711)])
    # Armed facts on 8169: auto-assigned mock ids, captured in the
    # shipped order (Name, Birth, Death, Census 1950, Marriage,
    # Nickname).
    def add_fact(ftype, dstr, pstr, vstr):
        cur.execute("INSERT INTO facts (person_id, fact_type, date_string,"
                    " place_string, value_string) VALUES (?,?,?,?,?)",
                    (8169, ftype, dstr, pstr, vstr))
        return cur.lastrowid

    f8169 = [
        add_fact("Name", None, None, "Samuel Thompson"),
        add_fact("Birth", "27 Sep 1930 Lewes Del", None, None),
        add_fact("Death", "11 Apr 2006 Lewes", None, None),
        add_fact("Census", "1950", "Sussex County, Delaware",
                 "1950 US Federal Census: enumerated as Samuel Thompson"
                 " Jr, son, age 18, in the household of his father Samuel"
                 " Thompson (Head, age 54) and mother Martha Thompson"
                 " (Wife, age 50), Sussex County, Delaware."),
        add_fact("Marriage", "1959", "Delaware",
                 "Marriage of Samuel Thompson Jr. and Annabelle Joynes,"
                 " 1959 (funeral program: in 1959 Samuel met Annabelle"
                 " Joynes and the two were united in marriage)."),
        add_fact("Nickname", None, None, "Bull"),
    ]
    ARMED["facts_8169"] = f8169
    armed_cits = [
        (f8169[0], 622, None),
        (f8169[1], 622, None),
        (f8169[1], 1270, "SUPERSEDED 2026-11-27 under Jequan's obituary-"
         "override rule; retained as the superseded claim: born 22 Sep"
         " 1929 Newark Del."),
        (f8169[2], 2695, "Funeral program cover: \"Sunrise September 27,"
         " 1930 - Sunset April 11, 2006\""),
        (f8169[5], 2697, "Nickname 'Bull' per Jequan Davis's statement of"
         " 2026-11-27 (family usage)."),
    ]
    cur.executemany("INSERT INTO citations (fact_id, source_id,"
                    " evidence_text) VALUES (?,?,?)", armed_cits)
    # Filler facts to 25969 total, then filler citations (hung on a
    # filler fact) to 35584 total.
    used = set(f8169)
    filler = []
    fid = 1
    while 6 + len(filler) < 25969:
        if fid not in used:
            filler.append((fid, 1, "Name", None))
        fid += 1
    cur.executemany("INSERT INTO facts (fact_id, person_id, fact_type,"
                    " date_string) VALUES (?,?,?,?)", filler)
    filler_fact = filler[0][0]
    cur.executemany("INSERT INTO citations (fact_id, source_id,"
                    " evidence_text) VALUES (?,?,?)",
                    [(filler_fact, 1, "filler")] * (
                        35584 - len(armed_cits)))
    # Relationships: fillers to 3943.
    cur.executemany("INSERT INTO relationships (id, person_a_id,"
                    " person_b_id, relationship_type) VALUES (?,?,?,?)",
                    [(i, 1, 2, "spouse") for i in range(1, 3944)])
    # person_photos: a handful of rows; the package must not move it.
    cur.executemany("INSERT INTO person_photos (id, person_id, photo_id)"
                    " VALUES (?,?,?)",
                    [(i, 1, 1) for i in range(1, PHOTOS_SEEDED + 1)])
    con.commit()
    con.close()


def rearm():
    """Copy the shipped spec and rewrite every gated id from ARMED."""
    spec = copy.deepcopy(SHIPPED)
    spec["gates"]["person_8169"]["fact_ids"] = ARMED["facts_8169"]
    return spec


def main():
    tmp = Path(tempfile.mkdtemp(prefix="ep9-harness-"))
    pkg = tmp / "fixes" / "ep9-samuel-facts"
    pkg.mkdir(parents=True)
    for f in HERE.iterdir():
        if f.is_file() and f.name != Path(__file__).name:
            shutil.copy2(f, pkg / f.name)
    (tmp / "preservation_output").mkdir()
    db = tmp / "preservation_output" / "genealogy_preservation.db"
    build_mock(db)
    (pkg / "ep9_samuel_facts_package.json").write_text(
        json.dumps(rearm(), indent=1))

    def run():
        return subprocess.run(
            [sys.executable,
             str(pkg / "apply_ep9_samuel_facts_package.py")],
            cwd=tmp, capture_output=True, text=True)

    r = run()
    print(r.stdout[-2500:])
    if r.stderr:
        print("STDERR:", r.stderr[-500:])
    check(r.returncode == 0, "apply exits 0")
    check("COMMITTED" in r.stdout, "apply commits")

    con = sqlite3.connect(db)
    cur = con.cursor()
    q = lambda s, a=(): cur.execute(s, a).fetchone()[0]
    check(q("SELECT COUNT(*) FROM persons") == 3819, "persons 3819")
    check(q("SELECT COUNT(*) FROM sources") == 2712, "sources 2712")
    check(q("SELECT COUNT(*) FROM facts") == 25972, "facts 25972")
    check(q("SELECT COUNT(*) FROM citations") == 35587,
          "citations 35587")
    check(q("SELECT COUNT(*) FROM relationships") == 3943,
          "relationships 3943")
    check(q("SELECT COUNT(*) FROM person_photos") == PHOTOS_SEEDED,
          "person_photos unchanged")
    check(q("SELECT COUNT(*) FROM facts WHERE person_id=8169") == 9,
          "8169 has exactly 9 facts")
    kept = [r_[0] for r_ in cur.execute(
        "SELECT fact_id FROM facts WHERE person_id=8169")]
    check(all(f in kept for f in ARMED["facts_8169"]),
          "8169 keeps its six armed facts")

    src_ids = {}
    for s in SHIPPED["new_sources"]:
        hit = cur.execute("SELECT source_id, dataset FROM sources"
                          " WHERE title=?", (s["title"],)).fetchone()
        check(bool(hit) and hit[1] == s["dataset_literal"],
              f"new source {s['key']!r} with dataset "
              f"{s['dataset_literal']!r}")
        if hit:
            src_ids[s["key"]] = hit[0]

    for a in SHIPPED["add_facts_existing"]:
        if a["date_string"]:
            row = cur.execute(
                "SELECT fact_id, place_string, value_string FROM facts"
                " WHERE person_id=8169 AND fact_type=? AND date_string=?",
                (a["fact_type"], a["date_string"])).fetchone()
        else:
            row = cur.execute(
                "SELECT fact_id, place_string, value_string FROM facts"
                " WHERE person_id=8169 AND fact_type=?",
                (a["fact_type"],)).fetchone()
        check(bool(row) and row[1] == a["place_string"]
              and row[2] == a["value_string"],
              f"{a['fact_type']} fact present with exact place/value")
        if row:
            for c in a["citations"]:
                n = q("SELECT COUNT(*) FROM citations WHERE fact_id=?"
                      " AND source_id=? AND evidence_text=?",
                      (row[0], src_ids[c["source"]], c["evidence_text"]))
                check(n == 1,
                      f"{a['fact_type']} citation points at source "
                      f"{c['source']!r} with exact evidence text")

    notes = q("SELECT notes FROM persons WHERE person_id=8169")
    check(notes.count(SHIPPED["marker"]) == 1,
          "notes contain the marker exactly once")
    check("Birth date conflict, open" in notes
          and "Funeral program (2006): 25 grandchildren" in notes,
          "notes carry the conflict append and the original text")
    con.close()

    r2 = run()
    check("ALREADY APPLIED" in r2.stdout, "second run is a no-op")
    con = sqlite3.connect(db)
    cur = con.cursor()
    q = lambda s, a=(): cur.execute(s, a).fetchone()[0]
    check(q("SELECT COUNT(*) FROM facts") == 25972
          and q("SELECT COUNT(*) FROM facts WHERE person_id=8169") == 9
          and q("SELECT COUNT(*) FROM citations") == 35587,
          "second run adds no duplicate facts or citations")
    check(q("SELECT notes FROM persons WHERE person_id=8169").count(
        SHIPPED["marker"]) == 1, "marker not duplicated on re-run")
    con.close()
    print(f"\n{CHECKS[1]}/{CHECKS[0]} checks passed")
    return 0 if CHECKS[0] == CHECKS[1] else 1


if __name__ == "__main__":
    sys.exit(main())
