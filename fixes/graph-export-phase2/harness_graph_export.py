#!/usr/bin/env python3
"""Harness for the Phase 2 graph export.

Builds a mock database with every live shape the classification must handle
(GEDCOM text, census certainty, record quotation with a year, keyword-only
record text, compiled one-liner, NULL evidence, inferred_nlp,
cross_dataset_match alone and mixed with a family row, reciprocal
child_of/parent_of rows, a class-spanning pair, NULL-source personas),
arms a mock spec from the mock's own hand-computed counts, runs the export
script against it, and asserts the outputs. Also runs a negative test:
a tampered spec must abort and write nothing.

Run: python3 harness_graph_export.py  (exit 0 = all checks passed)
"""
import json
import os
import sqlite3
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
EXPORT = os.path.join(HERE, "export_documented_links.py")

CHECKS = []


def check(label, cond):
    CHECKS.append((label, bool(cond)))
    print("%s: %s" % ("PASS" if cond else "FAIL", label))


def build_mock(db_path):
    con = sqlite3.connect(db_path)
    cur = con.cursor()
    cur.executescript(
        """
        CREATE TABLE persons (person_id INTEGER PRIMARY KEY, name TEXT);
        CREATE TABLE relationships (id INTEGER PRIMARY KEY, person_a_id INT,
            person_b_id INT, relationship_type TEXT, certainty TEXT,
            evidence_text TEXT);
        CREATE TABLE facts (fact_id INTEGER PRIMARY KEY, person_id INT);
        CREATE TABLE citations (citation_id INTEGER PRIMARY KEY, fact_id INT);
        CREATE TABLE personas (persona_id INTEGER PRIMARY KEY, source_id INT);
        CREATE TABLE person_persona_links (link_id INTEGER PRIMARY KEY,
            persona_id INT, person_id INT, status TEXT);
        """
    )
    persons = [(1, "Alice"), (2, "Bob"), (3, "Carol"), (4, "Dan"),
               (5, "Erin"), (6, "Frank"), (7, "Grace"), (8, "Henry"),
               (9, "Ida"), (10, "Jack"), (11, "Kate"), (12, "Liam"),
               (13, "Mona"), (14, "Noah")]
    cur.executemany("INSERT INTO persons VALUES (?, ?)", persons)
    rels = [
        (1, 3, 1, "child_of", "confirmed",
         "Carol the daughter of Alice was born May 3, 1901"),
        (2, 1, 3, "parent_of", "confirmed",
         "Carol daughter of Alice (GEDCOM import)"),
        (3, 1, 2, "spouse", "census_confirmed",
         "Alice and Bob, household, 1900 census"),
        (4, 2, 4, "spouse", "confirmed", "Bob married Dan"),
        (5, 4, 5, "child_of", "confirmed", "Dan son of Erin (GEDCOM)"),
        (6, 5, 4, "parent_of", "confirmed", None),
        (7, 6, 7, "cross_dataset_match", "confirmed",
         "Cross-dataset entity match (80.0% confidence)"),
        (8, 6, 7, "spouse", "confirmed", "Frank married Grace in 1888"),
        (9, 8, 9, "cross_dataset_match", "confirmed",
         "Cross-dataset entity match (75.0% confidence)"),
        (10, 10, 11, "child_of", "inferred_nlp", "machine inferred link"),
        (11, 11, 12, "spouse", "confirmed",
         "Kate married Liam, per the family bible register"),
        (12, 13, 14, "spouse", "confirmed", "Mona married Noah (died before 1845)"),
        (13, 13, 10, "child_of", "confirmed", "Mona daughter of Jack"),
    ]
    cur.executemany("INSERT INTO relationships VALUES (?, ?, ?, ?, ?, ?)", rels)
    facts = [(1, 1), (2, 1), (3, 3)]
    cur.executemany("INSERT INTO facts VALUES (?, ?)", facts)
    citations = [(1, 1), (2, 1), (3, 2), (4, 3)]
    cur.executemany("INSERT INTO citations VALUES (?, ?)", citations)
    personas = [(1, 100), (2, 101), (3, 100), (4, None), (5, 100)]
    cur.executemany("INSERT INTO personas VALUES (?, ?)", personas)
    links = [(1, 1, 1, "accepted"), (2, 2, 1, "accepted"),
             (3, 3, 3, "accepted"), (4, 4, 3, "accepted"),
             (5, 5, 2, "accepted")]
    cur.executemany("INSERT INTO person_persona_links VALUES (?, ?, ?, ?)", links)
    con.commit()
    con.close()


MOCK_SPEC = {
    "package": "graph-export-phase2-mock",
    "baseline": {"persons": 14, "relationships": 13, "personas": 5,
                 "person_persona_links": 5},
    "row_classes": {"documented": 5, "compiled": 2, "asserted": 4,
                    "excluded_cross_dataset_match": 2},
    "pair_strongest": {"documented": 5, "compiled": 2, "asserted": 2,
                       "excluded_cross_dataset_match": 1},
    "total_pairs": 10,
    "family_edges": 9,
    "persons_in_any_pair": 14,
    "null_evidence_row_ids": [6],
    "spot_check_pairs": [[1, 2]],
}


def run_export(db, spec_path, out_dir, register):
    return subprocess.run(
        [sys.executable, EXPORT, "--db", db, "--spec", spec_path,
         "--out-dir", out_dir, "--register", register],
        capture_output=True, text=True)


def main():
    tmp = tempfile.mkdtemp(prefix="graph-harness-")
    db = os.path.join(tmp, "mock.db")
    build_mock(db)
    spec_path = os.path.join(tmp, "spec.json")
    with open(spec_path, "w", encoding="utf-8") as fh:
        json.dump(MOCK_SPEC, fh)
    out_dir = os.path.join(tmp, "api")
    register = os.path.join(tmp, "register.json")

    res = run_export(db, spec_path, out_dir, register)
    print(res.stdout)
    check("export exits 0 on the mock", res.returncode == 0)
    if res.returncode != 0:
        print(res.stderr)
        return finish()

    with open(os.path.join(out_dir, "documented-links.json"),
              encoding="utf-8") as fh:
        doc = json.load(fh)
    with open(register, encoding="utf-8") as fh:
        reg = json.load(fh)
    graphml = open(os.path.join(out_dir, "documented-links.graphml"),
                   encoding="utf-8").read()

    nodes = {n["id"]: n for n in doc["nodes"]}
    edges = {(e["source"], e["target"]): e for e in doc["edges"]}
    check("node count is 12 (excluded-only endpoints 8 and 9 absent)",
          len(nodes) == 12 and 8 not in nodes and 9 not in nodes)
    check("edge count is 9", len(edges) == 9)
    check("no edge touches person 8", all(8 not in k for k in edges))

    e13 = edges[(1, 3)]
    check("pair (1,3) strongest class documented",
          e13["class"] == "documented")
    check("pair (1,3) classes_present [documented, asserted]",
          e13["classes_present"] == ["documented", "asserted"])
    check("pair (1,3) parent_child resolved {parent 1, child 3}",
          e13["parent_child"] == {"parent": 1, "child": 3})
    check("pair (1,3) shared sources = [100] (NULL-source persona excluded)",
          e13["shared_source_ids"] == [100] and e13["shared_source_count"] == 1)
    check("pair (1,3) carries both rows", len(e13["rows"]) == 2)
    r1 = [r for r in e13["rows"] if r["id"] == 1][0]
    r2 = [r for r in e13["rows"] if r["id"] == 2][0]
    check("row 1 basis record_text_year",
          r1["class"] == "documented" and r1["basis"] == "record_text_year")
    check("row 2 basis gedcom_text",
          r2["class"] == "asserted" and r2["basis"] == "gedcom_text")

    e12 = edges[(1, 2)]
    check("pair (1,2) documented via census basis",
          e12["rows"][0]["basis"] == "census_certainty")
    check("pair (1,2) shared sources = [100]", e12["shared_source_ids"] == [100])
    check("pair (1,2) spouse flag true", e12["spouse"] is True)

    e67 = edges[(6, 7)]
    check("pair (6,7) documented, cross_dataset row not on the edge",
          e67["class"] == "documented" and len(e67["rows"]) == 1
          and e67["rows"][0]["id"] == 8)

    e45 = edges[(4, 5)]
    check("pair (4,5) asserted with both rows (GEDCOM + NULL evidence)",
          e45["class"] == "asserted" and len(e45["rows"]) == 2)
    check("pair (4,5) parent_child resolved {parent 5, child 4}",
          e45["parent_child"] == {"parent": 5, "child": 4})

    e1112 = edges[(11, 12)]
    check("pair (11,12) documented via keyword-only basis",
          e1112["rows"][0]["basis"] == "record_text_keyword")
    e1314 = edges[(13, 14)]
    check("pair (13,14) documented via year in narrative text (known shape)",
          e1314["rows"][0]["basis"] == "record_text_year")
    e1011 = edges[(10, 11)]
    check("pair (10,11) asserted via inferred_nlp",
          e1011["rows"][0]["basis"] == "inferred_nlp")

    n1 = nodes[1]
    check("node 1 counts: facts 2, citations 3, personas 2",
          n1["fact_count"] == 2 and n1["citation_count"] == 3
          and n1["persona_count"] == 2)
    n3 = nodes[3]
    check("node 3 counts: facts 1, citations 1, personas 2",
          n3["fact_count"] == 1 and n3["citation_count"] == 1
          and n3["persona_count"] == 2)

    check("register gates_passed", reg["gates_passed"] is True)
    check("register family_rows_on_edges = 11 (13 rows - 2 excluded)",
          reg["family_rows_on_edges"] == 11)
    check("register pairs_spanning_classes = 2 ((1,3) and (6,7))",
          reg["pairs_spanning_classes"] == 2)
    check("register spot-check pair (1,2) has exactly 1 documented path",
          reg["spot_checks"][0]["documented_paths_len_le_4"] == 1)
    check("GraphML contains node n1 and an evidence_class key",
          '<node id="n1">' in graphml and "evidence_class" in graphml)

    # Negative test: tampered spec must abort and write nothing.
    bad_spec = dict(MOCK_SPEC)
    bad_spec["row_classes"] = dict(MOCK_SPEC["row_classes"], documented=999)
    bad_path = os.path.join(tmp, "bad-spec.json")
    with open(bad_path, "w", encoding="utf-8") as fh:
        json.dump(bad_spec, fh)
    out2 = os.path.join(tmp, "api2")
    res2 = run_export(db, bad_path, out2, os.path.join(tmp, "register2.json"))
    check("tampered spec aborts with exit 1", res2.returncode == 1)
    check("tampered run wrote no output files",
          not os.path.exists(os.path.join(out2, "documented-links.json")))

    return finish()


def finish():
    failed = [label for label, ok in CHECKS if not ok]
    print()
    print("HARNESS: %d/%d checks passed" % (len(CHECKS) - len(failed), len(CHECKS)))
    if failed:
        print("FAILED: %s" % failed)
        return 1
    print("HARNESS COMPLETE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
