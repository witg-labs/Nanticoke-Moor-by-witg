#!/usr/bin/env python3
"""Harness for the Phase 1 persona layer package.

Builds a mock DB with the real core-table columns and constraints,
seeds four citation-cluster shapes (single-source with a Name
fact; one fact cited by two sources, one with NULL evidence text;
a multi-citation cluster with no Name fact; a citation with a
NULL source_id, the shape that aborted the first live re-run)
plus one profile with an uncited fact, arms a temp copy of the spec from the mock (the
shipped persona_layer_package.json keeps its live-armed values),
runs the apply as a subprocess, and checks:

  - persona and link counts equal the mock cluster count
  - every link accepted with the backfill rationale and decider
  - name_as_recorded / name_from correct per shape
  - recorded_text carries citation ids, fact ids and evidence
    texts verbatim, NULLs included
  - persona_facts exists and is empty
  - the six core tables are unchanged (counts + fingerprints)
  - a register file is written
  - a second run is a no-op (idempotent)
  - a tampered mock (a concluded fact edited after arming) makes
    the apply abort on the fingerprint gate and create nothing

Run: python3 harness_persona_layer.py
"""

import importlib.util
import json
import os
import sqlite3
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
APPLY = os.path.join(HERE, "apply_persona_layer.py")
SHIPPED_SPEC = os.path.join(HERE, "persona_layer_package.json")

spec_mod = importlib.util.spec_from_file_location(
    "apply_persona_layer", APPLY)
apply_mod = importlib.util.module_from_spec(spec_mod)
spec_mod.loader.exec_module(apply_mod)

FAILURES = []


def check(label, cond):
    print(("PASS " if cond else "FAIL ") + label)
    if not cond:
        FAILURES.append(label)


CORE_SCHEMA = [
    """CREATE TABLE persons (
        person_id INTEGER PRIMARY KEY, name TEXT UNIQUE,
        source_page TEXT, birth_info TEXT, death_info TEXT,
        notes TEXT, dataset_source TEXT DEFAULT 'lynncjackson',
        first_name TEXT, middle_name TEXT, maiden_name TEXT,
        married_last_name TEXT, evidence_level INTEGER DEFAULT 1,
        suffix TEXT)""",
    """CREATE TABLE facts (
        fact_id INTEGER PRIMARY KEY, person_id INTEGER,
        fact_type TEXT NOT NULL, date_string TEXT,
        place_string TEXT, value_string TEXT, place_id INTEGER)""",
    """CREATE TABLE citations (
        citation_id INTEGER PRIMARY KEY, fact_id INTEGER,
        source_id INTEGER, evidence_text TEXT)""",
    """CREATE TABLE relationships (
        id INTEGER PRIMARY KEY, person_a_id INTEGER,
        person_b_id INTEGER, relationship_type TEXT,
        evidence_text TEXT, certainty TEXT DEFAULT 'confirmed')""",
    """CREATE TABLE sources (
        source_id INTEGER PRIMARY KEY, title TEXT, url TEXT,
        dataset TEXT)""",
    """CREATE TABLE person_photos (
        id INTEGER PRIMARY KEY, person_id INTEGER,
        photo_id INTEGER, confidence_score REAL,
        is_primary INTEGER NOT NULL DEFAULT 0)""",
]


def build_mock(db_path):
    if os.path.exists(db_path):
        os.remove(db_path)
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    for stmt in CORE_SCHEMA:
        cur.execute(stmt)
    cur.executemany(
        "INSERT INTO sources (source_id, title, url, dataset) "
        "VALUES (?, ?, NULL, 'mock')",
        [(501, "Mock Source A"), (502, "Mock Source B"),
         (503, "Mock Source C")])
    cur.executemany(
        "INSERT INTO persons (person_id, name) VALUES (?, ?)",
        [(1, "Alpha Test"), (2, "Beta Test"), (3, "Gamma Test"),
         (4, "Uncited Test")])
    cur.executemany(
        "INSERT INTO facts (fact_id, person_id, fact_type, "
        "date_string, place_string, value_string, place_id) "
        "VALUES (?, ?, ?, ?, NULL, ?, NULL)",
        [(11, 1, "Name", None, "Alpha Test"),
         (12, 1, "Birth", "1900", None),
         (21, 2, "Birth", "1880", None),
         (22, 2, "Death", "1950", None),
         (31, 3, "Census", "1910", None),
         (41, 4, "Birth", "1901", None)])
    cur.executemany(
        "INSERT INTO citations (citation_id, fact_id, source_id, "
        "evidence_text) VALUES (?, ?, ?, ?)",
        [(101, 11, 501, "Alpha Test named in Source A"),
         (102, 12, 501, "born 1900 per Source A"),
         (103, 21, 501, "born 1880 per Source A"),
         (104, 21, 502, None),
         (105, 22, 502, "died 1950 per Source B"),
         (106, 31, 503, "Gamma in 1910 census, line 1"),
         (107, 31, 503, "Gamma in 1910 census, line 2"),
         (108, 31, 503, None),
         (109, 12, None, "born 1900, source not recorded")])
    cur.execute(
        "INSERT INTO relationships (id, person_a_id, person_b_id, "
        "relationship_type, evidence_text, certainty) VALUES "
        "(1, 1, 2, 'spouse', 'mock marriage', 'confirmed')")
    cur.execute(
        "INSERT INTO person_photos (id, person_id, photo_id, "
        "confidence_score, is_primary) VALUES "
        "(1, 1, 9001, 1.0, 1)")
    conn.commit()
    conn.close()


def arm_spec(db_path, spec_out):
    """Re-arm a spec copy from the mock DB it will run against,
    using the apply's own fingerprint and cluster builders so the
    harness and the apply can never drift apart."""
    with open(SHIPPED_SPEC, "r", encoding="utf-8") as fh:
        spec = json.load(fh)
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    spec["expected_counts"] = apply_mod.core_counts(cur)
    clusters = apply_mod.build_clusters(cur)
    spec["expected_clusters"] = len(clusters)
    spec["expected_persons_with_clusters"] = len(
        {p for p, _ in clusters})
    spec["expected_citations_covered"] = sum(
        len(c["citation_ids"]) for c in clusters.values())
    spec["fingerprints"] = {
        str(pid): apply_mod.fingerprint(cur, pid)
        for pid in (1, 2, 3, 4)}
    conn.close()
    with open(spec_out, "w", encoding="utf-8") as fh:
        json.dump(spec, fh, indent=2, sort_keys=True)
    return spec


def run_apply(db_path, spec_path):
    return subprocess.run(
        [sys.executable, APPLY, "--db", db_path,
         "--spec", spec_path],
        capture_output=True, text=True)


def personas_by_key(db_path):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute(
        "SELECT l.person_id, p.source_id, p.name_as_recorded, "
        "p.recorded_text, p.citation_id, l.status, l.rationale, "
        "l.decided_in FROM personas p JOIN person_persona_links l "
        "ON l.persona_id = p.persona_id")
    out = {}
    for row in cur.fetchall():
        out[(row[0], row[1])] = row
    conn.close()
    return out


def main():
    tmp = tempfile.mkdtemp(prefix="persona-harness-")
    db_path = os.path.join(tmp, "mock.db")
    spec_path = os.path.join(tmp, "spec.json")
    build_mock(db_path)
    spec = arm_spec(db_path, spec_path)
    check("mock arms 5 clusters", spec["expected_clusters"] == 5)
    check("mock arms 3 persons with clusters",
          spec["expected_persons_with_clusters"] == 3)
    check("mock arms 9 citations covered",
          spec["expected_citations_covered"] == 9)

    res = run_apply(db_path, spec_path)
    print(res.stdout[-1500:])
    check("apply exits 0", res.returncode == 0)

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM personas")
    check("personas == 5", cur.fetchone()[0] == 5)
    cur.execute("SELECT COUNT(*) FROM person_persona_links")
    check("links == 5", cur.fetchone()[0] == 5)
    cur.execute("SELECT COUNT(*) FROM persona_facts")
    check("persona_facts empty", cur.fetchone()[0] == 0)
    cur.execute("SELECT COUNT(*) FROM person_persona_links "
                "WHERE status = 'accepted' AND decided_in = "
                "'persona-layer-phase1' AND rationale = ?",
                (spec["link_rationale"],))
    check("all links accepted with rationale and decider",
          cur.fetchone()[0] == 5)
    counts_after = apply_mod.core_counts(cur)
    check("core counts unchanged",
          counts_after == spec["expected_counts"])
    fp_ok = all(
        apply_mod.fingerprint(cur, int(pid)) == want
        for pid, want in spec["fingerprints"].items())
    check("fingerprints unchanged after backfill", fp_ok)
    conn.close()

    by_key = personas_by_key(db_path)
    p1 = by_key[(1, 501)]
    check("shape 1: name from Name fact",
          p1[2] == "Alpha Test"
          and json.loads(p1[3])["name_from"] == "name_fact")
    check("shape 1: citation_id NULL on cluster personas",
          p1[4] is None)
    p2b = by_key[(2, 502)]
    rec2 = json.loads(p2b[3])
    check("shape 2: name from profile (no Name fact)",
          rec2["name_from"] == "profile"
          and p2b[2] == "Beta Test")
    check("shape 2: multi-source fact in both personas",
          21 in rec2["fact_ids"]
          and 21 in json.loads(by_key[(2, 501)][3])["fact_ids"])
    check("shape 2: NULL evidence text carried verbatim",
          rec2["evidence_texts"]["104"] is None
          and rec2["evidence_texts"]["105"]
          == "died 1950 per Source B")
    rec3 = json.loads(by_key[(3, 503)][3])
    check("shape 3: 3-citation cluster, ids sorted",
          rec3["citation_ids"] == [106, 107, 108])
    pnull = by_key.get((1, None))
    check("shape 4: NULL-source citation forms a persona",
          pnull is not None)
    if pnull is not None:
        recn = json.loads(pnull[3])
        check("shape 4: persona source_id is NULL, citation and "
              "evidence carried, name from profile",
              pnull[1] is None
              and recn["citation_ids"] == [109]
              and recn["evidence_texts"]["109"]
              == "born 1900, source not recorded"
              and recn["name_from"] == "profile")
    check("uncited profile got no persona",
          all(pid != 4 for pid, _ in by_key))

    reg = os.path.join(HERE, "persona_layer_register.json")
    # The apply writes its register beside the apply script, which
    # in the harness run is HERE. Confirm its contents, then
    # remove it so the shipped folder stays clean for the real
    # run (the real run writes the real register).
    if os.path.exists(reg):
        with open(reg, "r", encoding="utf-8") as fh:
            reg_data = json.load(fh)
        check("register records 5 personas / 5 links",
              reg_data["personas_created"] == 5
              and reg_data["links_created"] == 5)
        check("register records the NULL-source cluster",
              reg_data["null_source_clusters"] == 1
              and reg_data["null_source_citations"] == 1)
        os.remove(reg)
    else:
        check("register file exists beside apply", False)

    res2 = run_apply(db_path, spec_path)
    check("second run exits 0 (idempotent)",
          res2.returncode == 0 and "already applied" in res2.stdout)
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM personas")
    check("personas still 5 after re-run", cur.fetchone()[0] == 5)
    conn.close()

    # Tamper test: fresh mock, arm, edit a concluded fact, apply
    # must abort on the fingerprint gate and create nothing.
    db2 = os.path.join(tmp, "mock2.db")
    spec2 = os.path.join(tmp, "spec2.json")
    build_mock(db2)
    arm_spec(db2, spec2)
    conn = sqlite3.connect(db2)
    conn.execute("UPDATE facts SET date_string = '9999' "
                 "WHERE fact_id = 12")
    conn.commit()
    conn.close()
    res3 = run_apply(db2, spec2)
    check("tampered mock aborts (exit != 0)",
          res3.returncode != 0 and "ABORT" in res3.stdout)
    conn = sqlite3.connect(db2)
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM sqlite_master "
                "WHERE type = 'table' AND name = 'personas'")
    has_table = cur.fetchone()[0] > 0
    n = 0
    if has_table:
        cur.execute("SELECT COUNT(*) FROM personas")
        n = cur.fetchone()[0]
    check("tampered run created no personas", n == 0)
    conn.close()

    print("-" * 60)
    if FAILURES:
        print("HARNESS FAILED: %d check(s): %s"
              % (len(FAILURES), FAILURES))
        return 1
    print("HARNESS PASSED: all checks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
