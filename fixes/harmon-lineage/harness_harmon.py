#!/usr/bin/env python3
"""Standalone harness for the Harmon lineage package.

Builds a mock DB at the live pre-state counts with the touched
profiles seeded at their live person ids. The armed row ids in the
shipped package JSON are the LIVE ids, so the harness RE-ARMS a
copy of the spec from the mock it built (every gated fact id and
relationship row id is read back from the mock, never inherited
from the shipped JSON and never hard-coded), runs the apply script
against the re-armed copy, and asserts the end state. The shipped
JSON on disk is never modified. NOT a pytest file.
Run: .venv/bin/python fixes/harmon-lineage/harness_harmon.py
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
SHIPPED = json.loads((HERE / "harmon_lineage_package.json").read_text())
CHECKS = [0, 0]
ARMED = {}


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
    # Touched profiles at their live person ids, plus the two
    # existing name holders (1686, 11119) so the collision gate and
    # the qualified-name design are exercised, plus 10214 for the
    # pre-existing chain seed.
    targets = {766: "Clinton Harmon", 767: "Patience Galloway",
               2098: "Edward Harmon", 10546: "Edward I Harmon",
               11663: "Agnes Jackson", 9982: "Robert Emanuel Harmon",
               9983: "Rachel Anne Johnson",
               5808: "Ephraim Charles Harmon", 5921: "Isaac W. Harmon",
               5839: "Isaac Wilson Harmon",
               790: "Ephraim Lincoln Harmon", 8862: "William Harmon",
               10540: "Job Harmon", 1686: "Jane Harmon",
               11119: "Eunice Carmean", 10214: "Sarah Jane Sockum"}
    cur.executemany("INSERT INTO persons (person_id, name) VALUES (?,?)",
                    [(pid, name) for pid, name in targets.items()])
    fillers = []
    fid = 1
    while len(fillers) < 3814 - len(targets):
        if fid not in targets:
            fillers.append((fid, f"Filler Person {fid}"))
        fid += 1
    cur.executemany("INSERT INTO persons (person_id, name) VALUES (?,?)",
                    fillers)
    # Sources: fillers to 2708 (79, cited by new facts, is among them).
    cur.executemany("INSERT INTO sources (source_id, title, dataset)"
                    " VALUES (?,?,?)",
                    [(i, f"Filler source {i}", "filler")
                     for i in range(1, 2709)])
    # Armed facts: auto-assigned mock ids, captured in insert order.
    # 766: two keepers (Name, Document Mention), then four detachables.
    # 767: one keeper (Name), then four detachables.
    def add_fact(pid, ftype, dstr):
        cur.execute("INSERT INTO facts (person_id, fact_type, date_string)"
                    " VALUES (?,?,?)", (pid, ftype, dstr))
        return cur.lastrowid

    f766 = [add_fact(766, "Name", None),
            add_fact(766, "Document Mention", None),
            add_fact(766, "Birth", "1880"),
            add_fact(766, "Census", "1880"),
            add_fact(766, "Social Security Application", "1880"),
            add_fact(766, "Marriage", None)]
    f767 = [add_fact(767, "Name", None),
            add_fact(767, "Birth", "1880"),
            add_fact(767, "Census", "1880"),
            add_fact(767, "Social Security Application", "1880"),
            add_fact(767, "Marriage", None)]
    ARMED["facts_766"] = f766
    ARMED["facts_767"] = f767
    for fid_ in f766[2:] + f767[1:]:
        cur.execute("INSERT INTO citations (fact_id, source_id,"
                    " evidence_text) VALUES (?,?,?)",
                    (fid_, 1270, "boilerplate"))
    used = set(f766) | set(f767)
    filler = []
    fid = 1
    while 11 + len(filler) < 25961:
        if fid not in used:
            filler.append((fid, 1, "Name", None))
        fid += 1
    cur.executemany("INSERT INTO facts (fact_id, person_id, fact_type,"
                    " date_string) VALUES (?,?,?,?)", filler)
    # Relationships: pre-existing chain rows and the armed rows,
    # auto-assigned mock ids captured for re-arming.
    def add_rel(a, b, rtype, ev=None):
        cur.execute("INSERT INTO relationships (person_a_id, person_b_id,"
                    " relationship_type, evidence_text) VALUES (?,?,?,?)",
                    (a, b, rtype, ev))
        return cur.lastrowid

    add_rel(2098, 8862, "child_of", "GEDCOM Family tree linkage")
    add_rel(10540, 2098, "child_of", "GEDCOM Family tree linkage")
    add_rel(10546, 10540, "child_of", "GEDCOM Family tree linkage")
    add_rel(5839, 5921, "child_of", "GEDCOM Family tree linkage")
    add_rel(5839, 10214, "child_of", "GEDCOM Family tree linkage")
    ARMED["rel_spouse_766"] = add_rel(
        766, 767, "spouse", "Clinton Harmon who married Patience Galloway")
    ARMED["rel_xdm_766"] = add_rel(766, 1024, "cross_dataset_match")
    ARMED["rel_agnes"] = add_rel(
        11663, 2098, "spouse", SHIPPED["repoint_spouse_row"]["evidence_text"])
    used = {r[0] for r in cur.execute("SELECT id FROM relationships")}
    filler = []
    rid = 1
    while 8 + len(filler) < 3927:
        if rid not in used:
            filler.append((rid, 1, 2, "spouse"))
        rid += 1
    cur.executemany("INSERT INTO relationships (id, person_a_id,"
                    " person_b_id, relationship_type) VALUES (?,?,?,?)",
                    filler)
    # person_photos: fillers to 3220, is_primary left at its default.
    cur.executemany("INSERT INTO person_photos (id, person_id, photo_id)"
                    " VALUES (?,?,?)",
                    [(i, 1, 1) for i in range(1, 3221)])
    con.commit()
    con.close()


def rearm():
    """Copy the shipped spec and rewrite every gated id from ARMED."""
    spec = copy.deepcopy(SHIPPED)
    spec["gates"]["person_766"]["fact_ids"] = ARMED["facts_766"]
    spec["gates"]["person_766"]["relationship_rows"] = [
        {"id": ARMED["rel_spouse_766"], "a": 766, "b": 767,
         "type": "spouse"},
        {"id": ARMED["rel_xdm_766"], "a": 766, "b": 1024,
         "type": "cross_dataset_match"}]
    spec["gates"]["person_767"]["fact_ids"] = ARMED["facts_767"]
    shipped_reasons = {}
    for d in SHIPPED["detach_facts"]:
        shipped_reasons.setdefault(d["person_id"], []).append(d["reason"])
    detach = []
    for pid, fids in ((766, ARMED["facts_766"][2:]),
                      (767, ARMED["facts_767"][1:])):
        for fid_, reason in zip(fids, shipped_reasons[pid]):
            detach.append({"fact_id": fid_, "person_id": pid,
                           "reason": reason})
    spec["detach_facts"] = detach
    spec["repoint_spouse_row"]["row_id"] = ARMED["rel_agnes"]
    return spec


def main():
    tmp = Path(tempfile.mkdtemp(prefix="harmon-harness-"))
    pkg = tmp / "fixes" / "harmon-lineage"
    pkg.mkdir(parents=True)
    for f in HERE.iterdir():
        if f.is_file() and f.name != Path(__file__).name:
            shutil.copy2(f, pkg / f.name)
    (tmp / "preservation_output").mkdir()
    db = tmp / "preservation_output" / "genealogy_preservation.db"
    build_mock(db)
    (pkg / "harmon_lineage_package.json").write_text(
        json.dumps(rearm(), indent=1))

    def run():
        return subprocess.run(
            [sys.executable, str(pkg / "apply_harmon_lineage_package.py")],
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
    check(q("SELECT COUNT(*) FROM sources") == 2710, "sources 2710")
    check(q("SELECT COUNT(*) FROM relationships") == 3943,
          "relationships 3943")
    check(q("SELECT COUNT(*) FROM person_photos") == 3220,
          "person_photos 3220")
    check(q("SELECT COUNT(*) FROM facts") == 25969, "facts 25969")

    row = cur.execute("SELECT name, birth_info, death_info FROM persons"
                      " WHERE person_id=766").fetchone()
    check(tuple(row) == ("Isaac Clinton Harmon", "23 Oct 1916",
                         "25 Mar 1992"),
          f"766 renamed with real dates: {row}")
    check(q("SELECT COUNT(*) FROM facts WHERE person_id=766") == 5,
          "766 has exactly 5 facts")
    kept = [r_[0] for r_ in cur.execute(
        "SELECT fact_id FROM facts WHERE person_id=766")]
    check(all(f in kept for f in ARMED["facts_766"][:2]),
          "766 keeps its two armed facts")
    check(q("SELECT COUNT(*) FROM facts WHERE person_id=767") == 1,
          "767 has exactly 1 fact")
    row767 = cur.execute("SELECT birth_info, death_info FROM persons"
                         " WHERE person_id=767").fetchone()
    check(row767 == (None, None), "767 carries no dates")

    check(q("SELECT person_b_id FROM relationships WHERE id=?",
            (ARMED["rel_agnes"],)) == 10546,
          "Agnes spouse row re-pointed to Edward I 10546")

    chain = [(2098, 8862), (10540, 2098), (10546, 10540), (9982, 10546),
             (5808, 9982), (5921, 5808), (5839, 5921), (790, 5839),
             (766, 790)]
    for child, parent in chain:
        check(q("SELECT COUNT(*) FROM relationships WHERE person_a_id=?"
                " AND person_b_id=? AND relationship_type='child_of'",
                (child, parent)) == 1,
              f"chain link {child} -> {parent}")

    expected_new = {"Jane Harmon (Wife of William)": 2,
                    "Comfort Harmon": 3,
                    "Eunice Carmean (b. 1805)": 2,
                    "Lavina Ann Harmon": 2,
                    "Elizabeth Patience Harmon": 4}
    new_ids = {}
    for name, n_facts in expected_new.items():
        hit = cur.execute("SELECT person_id FROM persons WHERE name=?",
                          (name,)).fetchone()
        ok = bool(hit) and q(
            "SELECT COUNT(*) FROM facts WHERE person_id=?",
            (hit[0],)) == n_facts
        check(ok, f"new person {name!r} with {n_facts} facts")
        if hit:
            new_ids[name] = hit[0]
    check(q("SELECT name FROM persons WHERE person_id=1686")
          == "Jane Harmon" and q(
              "SELECT name FROM persons WHERE person_id=11119")
          == "Eunice Carmean",
          "existing name holders 1686/11119 untouched")
    check(q("SELECT COUNT(*) FROM relationships WHERE person_a_id=766"
            " AND person_b_id=? AND relationship_type='child_of'",
            (new_ids["Elizabeth Patience Harmon"],)) == 1,
          "766 linked to his mother Elizabeth")
    check(q("SELECT COUNT(*) FROM sources WHERE dataset IN"
            " ('facebook','heinegg')") == 2,
          "two new sources with their datasets")

    detach_ids = ARMED["facts_766"][2:] + ARMED["facts_767"][1:]
    check(q("SELECT COUNT(*) FROM facts WHERE fact_id IN (%s)"
            % ",".join("?" * len(detach_ids)), detach_ids) == 0,
          "detached facts deleted")
    reg = json.loads((pkg / "unassigned_evidence_register.json").read_text())
    check(len(reg) == 8 and sorted(e["fact"]["fact_id"] for e in reg)
          == sorted(detach_ids),
          "register holds exactly the 8 detached facts")
    con.close()

    r2 = run()
    check("ALREADY APPLIED" in r2.stdout, "second run is a no-op")
    print(f"\n{CHECKS[1]}/{CHECKS[0]} checks passed")
    return 0 if CHECKS[0] == CHECKS[1] else 1


if __name__ == "__main__":
    sys.exit(main())
