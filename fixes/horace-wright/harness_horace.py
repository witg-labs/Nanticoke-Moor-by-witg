#!/usr/bin/env python3
"""Standalone harness for the Horace Wright package.

Builds a mock DB at the live pre-state counts (the post-Bulk-
Batch-2 state) with the touched and fenced profiles seeded at
their live person ids. The armed fact ids and relationship row ids in the
shipped package JSON are the LIVE ids, so the harness RE-ARMS a
copy of the spec from the mock it built (every gated fact id and
required relationship row id is read back from the mock, never
inherited from the shipped JSON and never hard-coded), runs the
apply script against the re-armed copy, and asserts the end
state. The shipped JSON on disk is never modified. NOT a pytest
file.
Run: .venv/bin/python fixes/horace-wright/harness_horace.py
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
SHIPPED = json.loads((HERE / "horace_wright_package.json").read_text())
CHECKS = [0, 0]
ARMED = {"fact_ids": {}, "rel_by_triple": {}}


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
    # Touched and fenced profiles at their live person ids and
    # their live stored names (8911 seeded under his settled
    # identity, David Wesley Morris).
    targets = {7941: "Emily C. Johnson Wright",
               8712: "George Harvey Morris",
               8911: "David Wesley Morris",
               9936: "Sarah Adeline Hanzer",
               9963: "Arabella B. Wright",
               9964: "Agnes Beatrice Wright",
               10538: "Agnes V Wright",
               10725: "Samuel Jackson",
               12019: "William Edward Jackson Sr",
               12042: "David W. Wright (1846-1913)"}
    cur.executemany("INSERT INTO persons (person_id, name) VALUES (?,?)",
                    [(pid, name) for pid, name in targets.items()])
    fillers = []
    fid = 1
    while len(fillers) < 3830 - len(targets):
        if fid not in targets:
            fillers.append((fid, f"Filler Person {fid}"))
        fid += 1
    cur.executemany("INSERT INTO persons (person_id, name) VALUES (?,?)",
                    fillers)
    # Sources: fillers to 2712, with the cited source armed at
    # its live id, title, url, and dataset.
    armed_sources = {s["source_id"]: s for s in SHIPPED["gates"]["sources"]}
    src_rows = [(i, f"Filler source {i}", None, "filler")
                for i in range(1, 2713) if i not in armed_sources]
    src_rows += [(s["source_id"], s["title"], s["url"], s["dataset"])
                 for s in armed_sources.values()]
    cur.executemany("INSERT INTO sources (source_id, title, url, dataset)"
                    " VALUES (?,?,?,?)", src_rows)
    # Armed facts: 10538's five, auto-assigned mock ids captured
    # in insert order; types are stand-ins, only the set gates.
    def add_fact(pid, ftype):
        cur.execute("INSERT INTO facts (person_id, fact_type)"
                    " VALUES (?,?)", (pid, ftype))
        fid_ = cur.lastrowid
        cur.execute("INSERT INTO citations (fact_id, source_id,"
                    " evidence_text) VALUES (?,?,?)",
                    (fid_, 611, "seed citation"))
        return fid_

    ARMED["fact_ids"][10538] = [add_fact(10538, t) for t in
                                ("Name", "Birth", "Death", "Census",
                                 "Marriage")]
    used = set(ARMED["fact_ids"][10538])
    filler = []
    fid = 1
    while len(used) + len(filler) < 25964:
        if fid not in used:
            filler.append((fid, 1, "Name"))
        fid += 1
    cur.executemany("INSERT INTO facts (fact_id, person_id, fact_type)"
                    " VALUES (?,?,?)", filler)
    # Citations: 5 seeded above; fillers bring the total to 35575.
    n_cit = cur.execute("SELECT COUNT(*) FROM citations").fetchone()[0]
    cur.executemany("INSERT INTO citations (fact_id, source_id,"
                    " evidence_text) VALUES (?,?,?)",
                    [(filler[0][0], 1270, "filler citation")]
                    * (35575 - n_cit))
    # Relationships: every row the shipped gates require, seeded
    # with auto-assigned mock ids captured by (a, b, type).
    def add_rel(a, b, rtype):
        cur.execute("INSERT INTO relationships (person_a_id, person_b_id,"
                    " relationship_type, evidence_text) VALUES (?,?,?,?)",
                    (a, b, rtype, "seed row"))
        ARMED["rel_by_triple"][(a, b, rtype)] = cur.lastrowid
        return cur.lastrowid

    add_rel(8712, 10538, "spouse")        # live 1182
    add_rel(8911, 10538, "child_of")      # live 1184
    add_rel(10538, 8911, "parent_of")     # live 31256
    add_rel(10538, 12042, "child_of")     # Wright run row
    add_rel(10538, 7941, "child_of")      # Wright run row
    add_rel(8911, 8712, "child_of")       # live 1183
    add_rel(9963, 9936, "child_of")       # live 1295
    add_rel(9936, 9963, "parent_of")      # live 31273
    add_rel(9964, 9963, "child_of")       # live 4418
    add_rel(9963, 9964, "parent_of")      # live 31938
    add_rel(9964, 10725, "spouse")        # 9964 context row
    add_rel(10725, 9964, "spouse")        # 9964 context row
    add_rel(12019, 9964, "child_of")      # 9964 context row
    used = {r[0] for r in cur.execute("SELECT id FROM relationships")}
    filler = []
    rid = 1
    while len(used) + len(filler) < 3944:
        if rid not in used:
            filler.append((rid, 1, 2, "spouse"))
        rid += 1
    cur.executemany("INSERT INTO relationships (id, person_a_id,"
                    " person_b_id, relationship_type) VALUES (?,?,?,?)",
                    filler)
    # person_photos: fillers to 3215, is_primary left at its default.
    cur.executemany("INSERT INTO person_photos (id, person_id, photo_id)"
                    " VALUES (?,?,?)",
                    [(i, 1, 1) for i in range(1, 3216)])
    con.commit()
    con.close()


def rearm():
    """Copy the shipped spec and rewrite every gated id from ARMED."""
    spec = copy.deepcopy(SHIPPED)
    for g in spec["gates"]["persons"]:
        pid_ = g["person_id"]
        if g["fact_ids"] is not None:
            g["fact_ids"] = ARMED["fact_ids"][pid_]
        for r in g["required_relationship_rows"]:
            r["id"] = ARMED["rel_by_triple"][(r["a"], r["b"], r["type"])]
    return spec


def main():
    tmp = Path(tempfile.mkdtemp(prefix="horace-harness-"))
    pkg = tmp / "fixes" / "horace-wright"
    pkg.mkdir(parents=True)
    for f in HERE.iterdir():
        if f.is_file() and f.name != Path(__file__).name:
            shutil.copy2(f, pkg / f.name)
    (tmp / "preservation_output").mkdir()
    db = tmp / "preservation_output" / "genealogy_preservation.db"
    build_mock(db)
    (pkg / "horace_wright_package.json").write_text(
        json.dumps(rearm(), indent=1))

    def run():
        return subprocess.run(
            [sys.executable, str(pkg / "apply_horace_wright_package.py")],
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
    check(q("SELECT COUNT(*) FROM persons") == 3831, "persons 3831")
    check(q("SELECT COUNT(*) FROM facts") == 25967, "facts 25967")
    check(q("SELECT COUNT(*) FROM citations") == 35578,
          "citations 35578")
    check(q("SELECT COUNT(*) FROM relationships") == 3948,
          "relationships 3948 (+4)")
    check(q("SELECT COUNT(*) FROM sources") == 2712, "sources 2712")
    check(q("SELECT COUNT(*) FROM person_photos") == 3215,
          "person_photos 3215")

    hit = cur.execute("SELECT person_id, birth_info, death_info,"
                      " dataset_source, evidence_level, notes FROM"
                      " persons WHERE name='Horace E. Wright'").fetchone()
    check(bool(hit), "Horace E. Wright created")
    horace = hit[0] if hit else -1
    check(hit and hit[1] == "17 Nov 1892" and hit[2] == "1994",
          "Horace carries the compilation dates")
    check(hit and hit[3] == "mitsawokett_compilation"
          and hit[4] == 1, "Horace dataset_source and evidence_level")
    check(hit and "Horace Wright package" in (hit[5] or "")
          and "1994 Delaware death certificate" in (hit[5] or ""),
          "Horace notes carry the marker and the settling record")
    check(q("SELECT COUNT(*) FROM facts WHERE person_id=?",
            (horace,)) == 3, "Horace has exactly 3 facts")
    check(q("SELECT COUNT(*) FROM citations ci JOIN facts fa"
            " ON ci.fact_id=fa.fact_id WHERE fa.person_id=?"
            " AND ci.source_id=611", (horace,)) == 3,
          "all 3 of Horace's facts cite source 611")

    def rel(a, b, t):
        return q("SELECT COUNT(*) FROM relationships WHERE"
                 " person_a_id=? AND person_b_id=?"
                 " AND relationship_type=?", (a, b, t))

    def touching(pid_):
        return q("SELECT COUNT(*) FROM relationships WHERE"
                 " person_a_id=? OR person_b_id=?", (pid_, pid_))

    check(rel(horace, 10538, "child_of") == 1, "Horace child_of 10538")
    check(rel(horace, 8712, "child_of") == 1, "Horace child_of 8712")
    check(rel(horace, 9963, "spouse") == 1, "Horace spouse 9963")
    check(rel(9964, horace, "child_of") == 1, "9964 child_of Horace")
    check(touching(horace) == 4, "exactly 4 rows touch Horace")

    kept = [r_[0] for r_ in cur.execute(
        "SELECT fact_id FROM facts WHERE person_id=10538")]
    check(sorted(kept) == sorted(ARMED["fact_ids"][10538]),
          "10538 keeps exactly its armed facts")
    check(touching(10538) == 6, "10538 gained exactly 1 row (5 -> 6)")
    check(touching(8712) == 3, "8712 gained exactly 1 row (2 -> 3)")
    check(rel(9964, 9963, "child_of") == 1
          and rel(9963, 9964, "parent_of") == 1,
          "9964's maternal rows 4418/31938 kept")
    check(touching(9964) == 6, "9964 gained exactly 1 row (5 -> 6)")
    check(touching(9963) == 5, "9963 gained exactly 1 row (4 -> 5)")
    check(q("SELECT name FROM persons WHERE person_id=9963")
          == "Arabella B. Wright", "9963 NOT renamed (fenced)")
    notes9963 = cur.execute("SELECT notes FROM persons WHERE"
                            " person_id=9963").fetchone()[0]
    check(not notes9963 or "Horace Wright package" not in notes9963,
          "9963 notes untouched (fenced)")
    check(q("SELECT COUNT(*) FROM facts WHERE person_id=9963") == 0,
          "9963 fact count unchanged")
    check(touching(8911) == 3, "8911 rows unchanged (still 3)")
    check(rel(horace, 8911, "child_of") == 0
          and rel(8911, horace, "child_of") == 0
          and rel(horace, 8911, "spouse") == 0
          and rel(8911, horace, "spouse") == 0,
          "no Horace <-> 8911 row (8911 fenced)")
    check(q("SELECT name FROM persons WHERE person_id=8911")
          == "David Wesley Morris", "8911 is David Wesley Morris")
    for pid_ in (10538, 8712, 9964):
        notes = cur.execute("SELECT notes FROM persons WHERE"
                            " person_id=?", (pid_,)).fetchone()[0]
        check(notes and "Horace Wright package" in notes,
              f"{pid_} notes carry the package marker")
    con.close()

    r2 = run()
    check("ALREADY APPLIED" in r2.stdout, "second run is a no-op")
    print(f"\n{CHECKS[1]}/{CHECKS[0]} checks passed")
    return 0 if CHECKS[0] == CHECKS[1] else 1


if __name__ == "__main__":
    sys.exit(main())
