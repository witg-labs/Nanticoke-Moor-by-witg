#!/usr/bin/env python3
"""Tinnie/Biggie correction apply (Family Archive).

Corrects profiles 10097 (Douglas Thompson (Tinnie)) and 10098
(Donnell Thompson (Biggie)), sons of Samuel Thompson Jr (8169). Both
men are LIVING twins (Jequan's statement, 2026-11-29); their profiles
carry a wrong-life layer machine-attached by nickname match: a burial
fact each (Find a Grave memorials #31896956 and #22932360, other
men), census boilerplate (1930/1950 on one, 1800/1860 on the other),
a 1925 SS-5 fact, and undated marriage boilerplate. None of those
citations quote either living man's own life, so under the
prevention rule they detach to the unassigned-evidence register.

Operations:
  - detach 7 facts to the register (full rows and their citations
    are recorded in the register before deletion)
  - detach 1 citation (33393, vital-return boilerplate) from Birth
    fact 9486 on 10098; the fact itself stays
  - rewrite both profiles' notes: the current notes are exactly the
    Find a Grave verification segment for the other man's memorial
    (gated on the exact string); the replacement records that each
    man is living and names his twin. The word "Living" is
    deliberate: it triggers the exporter's living redaction,
    consistent with the living-people rule
  - fix both person rows' first_name (nickname -> Douglas / Donnell)
  - gate the four child_of rows (3070, 3071, 3068, 3069) present
    before and after; they are kept, not touched

Safety contract (house standard):
  - already-applied is checked BEFORE any backup is written, so a
    same-second re-run cannot false-abort on "Backup already exists"
  - timestamped backup of the DB before any write; abort if it exists
  - schema discovered at runtime; nothing assumed beyond what is read
  - fact-set gates: each gated profile's exact fact id set must match
    the spec before any write (surprise = abort, DB untouched)
  - notes rewrites gate on the exact current notes string; person
    field updates gate on the exact current value
  - single transaction; any failure rolls back
  - idempotent: a re-run after a successful apply reports ALREADY
    APPLIED and exits 0 without writing
  - after commit, re-runs the repo export (both candidate paths,
    repo root and pipeline/export/) and checks the aggregate export

Usage:
    python3 apply_tinnie_biggie_package.py [path-to-db]

Default DB path is the live preservation DB on the desktop PC.
"""

import glob
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime

PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))
SPEC_PATH = os.path.join(PACKAGE_DIR, "tinnie_biggie_package.json")
OUT_REGISTER = os.path.join(PACKAGE_DIR, "unassigned_evidence_register.json")
DEFAULT_DB = (
    "/home/jequan/Desktop/Antigravity Projects/"
    "tidewater-archiver/preservation_output/"
    "genealogy_preservation.db"
)
REPO_ROOT_CANDIDATES = [
    "/home/jequan/Desktop/Antigravity Projects/tidewater-archiver",
]

TABLES = ("persons", "facts", "citations", "relationships",
          "sources", "person_photos")


def load_spec():
    with open(SPEC_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def table_counts(cur):
    counts = {}
    for table in TABLES:
        cur.execute("SELECT COUNT(*) FROM %s" % table)
        counts[table] = cur.fetchone()[0]
    return counts


def fact_ids_of(cur, person_id):
    cur.execute("SELECT fact_id FROM facts WHERE person_id = ?",
                (person_id,))
    return sorted(r[0] for r in cur.fetchall())


def person_row(cur, person_id):
    cur.execute("SELECT * FROM persons WHERE person_id = ?", (person_id,))
    row = cur.fetchone()
    if row is None:
        return None
    cols = [d[0] for d in cur.description]
    return dict(zip(cols, row))


def rel_row(cur, rel_id):
    cur.execute("SELECT * FROM relationships WHERE id = ?", (rel_id,))
    row = cur.fetchone()
    if row is None:
        return None
    cols = [d[0] for d in cur.description]
    return dict(zip(cols, row))


def rel_gate_ok(cur, entry):
    row = rel_row(cur, entry["id"])
    return row is not None \
        and row["person_a_id"] == entry["person_a_id"] \
        and row["person_b_id"] == entry["person_b_id"] \
        and row["relationship_type"] == entry["relationship_type"]


def already_applied(cur, spec):
    for entry in spec["detach_facts"]:
        cur.execute("SELECT COUNT(*) FROM facts WHERE fact_id = ?",
                    (entry["fact_id"],))
        if cur.fetchone()[0] != 0:
            return False
    for entry in spec["detach_citations"]:
        cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id = ?",
                    (entry["citation_id"],))
        if cur.fetchone()[0] != 0:
            return False
    for entry in spec["kept_facts"]:
        cur.execute("SELECT person_id FROM facts WHERE fact_id = ?",
                    (entry["fact_id"],))
        row = cur.fetchone()
        if row is None or row[0] != entry["person_id"]:
            return False
    for entry in spec["notes_rewrites"]:
        prow = person_row(cur, entry["person_id"])
        if prow is None or (prow.get("notes") or "") != entry["to"]:
            return False
    for entry in spec["person_field_updates"]:
        prow = person_row(cur, entry["person_id"])
        if prow is None or prow.get(entry["field"]) != entry["to"]:
            return False
    for entry in spec["relationship_gates"]:
        if not rel_gate_ok(cur, entry):
            return False
    return True


def gate(cur, spec):
    counts = table_counts(cur)
    if counts != spec["counts_before"]:
        raise AssertionError(
            "count gate failed: live %s != spec %s"
            % (counts, spec["counts_before"]))
    for pid_s, expected in spec["fact_set_gates"].items():
        actual = fact_ids_of(cur, int(pid_s))
        if actual != sorted(expected):
            raise AssertionError(
                "fact-set gate failed for person %s: live %s != spec %s"
                % (pid_s, actual, sorted(expected)))
    for entry in spec["detach_facts"]:
        cur.execute(
            "SELECT person_id, fact_type FROM facts WHERE fact_id = ?",
            (entry["fact_id"],))
        row = cur.fetchone()
        if row is None:
            raise AssertionError("detach fact %s missing"
                                 % entry["fact_id"])
        if row[0] != entry["person_id"] or row[1] != entry["fact_type"]:
            raise AssertionError(
                "detach fact %s is (%s, %s), spec says (%s, %s)"
                % (entry["fact_id"], row[0], row[1],
                   entry["person_id"], entry["fact_type"]))
        cur.execute("SELECT citation_id FROM citations WHERE fact_id = ?",
                    (entry["fact_id"],))
        cits = sorted(r[0] for r in cur.fetchall())
        if cits != sorted(entry["citation_ids"]):
            raise AssertionError(
                "detach fact %s citations %s != spec %s"
                % (entry["fact_id"], cits, sorted(entry["citation_ids"])))
    for entry in spec["detach_citations"]:
        cur.execute(
            "SELECT fact_id, source_id FROM citations "
            "WHERE citation_id = ?", (entry["citation_id"],))
        row = cur.fetchone()
        if row is None:
            raise AssertionError("detach citation %s missing"
                                 % entry["citation_id"])
        if row[0] != entry["fact_id"] or row[1] != entry["source_id"]:
            raise AssertionError(
                "detach citation %s is (fact %s, source %s), spec says "
                "(%s, %s)" % (entry["citation_id"], row[0], row[1],
                              entry["fact_id"], entry["source_id"]))
        cur.execute("SELECT person_id FROM facts WHERE fact_id = ?",
                    (entry["fact_id"],))
        frow = cur.fetchone()
        if frow is None or frow[0] != entry["person_id"]:
            raise AssertionError(
                "detach citation %s: fact %s not on profile %s"
                % (entry["citation_id"], entry["fact_id"],
                   entry["person_id"]))
    for entry in spec["kept_facts"]:
        cur.execute("SELECT person_id, fact_type FROM facts "
                    "WHERE fact_id = ?", (entry["fact_id"],))
        row = cur.fetchone()
        if row is None or row[0] != entry["person_id"] \
                or row[1] != entry["fact_type"]:
            raise AssertionError("kept fact %s not on profile %s"
                                 % (entry["fact_id"], entry["person_id"]))
    for entry in spec["notes_rewrites"]:
        prow = person_row(cur, entry["person_id"])
        if prow is None:
            raise AssertionError("notes rewrite target %s missing"
                                 % entry["person_id"])
        if (prow.get("notes") or "") != entry["from"]:
            raise AssertionError(
                "notes rewrite %s: live notes do not match the spec's "
                "'from' exactly" % entry["person_id"])
    for entry in spec["person_field_updates"]:
        prow = person_row(cur, entry["person_id"])
        if prow is None or prow["name"] != entry["name"]:
            raise AssertionError("person field update target %s mismatch"
                                 % entry["person_id"])
        if prow.get(entry["field"]) != entry["from"]:
            raise AssertionError(
                "person %s %s is %r, spec expects %r"
                % (entry["person_id"], entry["field"],
                   prow.get(entry["field"]), entry["from"]))
    for entry in spec["relationship_gates"]:
        if not rel_gate_ok(cur, entry):
            raise AssertionError(
                "relationship gate failed for row %s (%s: %s -> %s)"
                % (entry["id"], entry["relationship_type"],
                   entry["person_a_id"], entry["person_b_id"]))


def apply_changes(cur, spec):
    register = {"register": "unassigned_evidence",
                "created_by_package": spec["package"],
                "detached_facts": [], "detached_relationships": [],
                "detached_citations": []}
    for entry in spec["detach_facts"]:
        cur.execute("SELECT * FROM facts WHERE fact_id = ?",
                    (entry["fact_id"],))
        cols = [d[0] for d in cur.description]
        fact = dict(zip(cols, cur.fetchone()))
        cur.execute("SELECT * FROM citations WHERE fact_id = ?",
                    (entry["fact_id"],))
        ccols = [d[0] for d in cur.description]
        cits = [dict(zip(ccols, r)) for r in cur.fetchall()]
        register["detached_facts"].append(
            {"fact": fact, "citations": cits, "reason": entry["reason"]})
        cur.execute("DELETE FROM citations WHERE fact_id = ?",
                    (entry["fact_id"],))
        cur.execute("DELETE FROM facts WHERE fact_id = ?",
                    (entry["fact_id"],))
    for entry in spec["detach_citations"]:
        cur.execute("SELECT * FROM citations WHERE citation_id = ?",
                    (entry["citation_id"],))
        cols = [d[0] for d in cur.description]
        cit = dict(zip(cols, cur.fetchone()))
        register["detached_citations"].append(
            {"citation": cit, "reason": entry["reason"]})
        cur.execute("DELETE FROM citations WHERE citation_id = ?",
                    (entry["citation_id"],))
    for entry in spec["notes_rewrites"]:
        cur.execute("UPDATE persons SET notes = ? WHERE person_id = ?",
                    (entry["to"], entry["person_id"]))
    for entry in spec["person_field_updates"]:
        cur.execute("UPDATE persons SET %s = ? WHERE person_id = ?"
                    % entry["field"],
                    (entry["to"], entry["person_id"]))
    return register


def expected_fact_set_after(spec, person_id):
    before = set(spec["fact_set_gates"][str(person_id)])
    detached = {e["fact_id"] for e in spec["detach_facts"]
                if e["person_id"] == person_id}
    return sorted(before - detached)


def verify(cur, spec):
    counts = table_counts(cur)
    if counts != spec["counts_after"]:
        raise AssertionError("post counts %s != expected %s"
                             % (counts, spec["counts_after"]))
    for pid_s in spec["fact_set_gates"]:
        actual = fact_ids_of(cur, int(pid_s))
        expected = expected_fact_set_after(spec, int(pid_s))
        if actual != expected:
            raise AssertionError(
                "post fact set for person %s: %s != expected %s"
                % (pid_s, actual, expected))
    for entry in spec["detach_citations"]:
        cur.execute("SELECT citation_id FROM citations WHERE fact_id = ?",
                    (entry["fact_id"],))
        remaining = sorted(r[0] for r in cur.fetchall())
        if entry["citation_id"] in remaining:
            raise AssertionError("detach citation %s still present"
                                 % entry["citation_id"])
    if not already_applied(cur, spec):
        raise AssertionError("post-state does not read as applied")


def run_export(db_path):
    script = None
    for root in REPO_ROOT_CANDIDATES:
        for cand in (os.path.join(root, "export_static_build_for_vercel.py"),
                     os.path.join(root, "pipeline", "export",
                                  "export_static_build_for_vercel.py")):
            if os.path.exists(cand):
                script = cand
                break
        if script:
            break
    if script is None:
        hits = []
        for root in REPO_ROOT_CANDIDATES:
            hits.extend(glob.glob(os.path.join(
                root, "**", "export_static_build_for_vercel.py"),
                recursive=True))
        if hits:
            script = hits[0]
    if script is None:
        print("WARNING: no export script found; export skipped. "
              "Run the export manually before committing.")
        return
    env = dict(os.environ)
    env["GENEALOGY_DB_PATH"] = db_path
    result = subprocess.run([sys.executable, script], env=env,
                            capture_output=True, text=True)
    print(result.stdout[-2000:])
    if result.returncode != 0:
        print(result.stderr[-2000:])
        raise AssertionError("export script failed")


def export_integrity_check(spec):
    export_dir = None
    for root in REPO_ROOT_CANDIDATES:
        cand = os.path.join(root, "frontend", "public", "api")
        if os.path.isdir(cand):
            export_dir = cand
            break
    if export_dir is None:
        print("WARNING: export dir not found; integrity check skipped.")
        return
    stats_path = os.path.join(export_dir, "stats.json")
    if os.path.exists(stats_path):
        with open(stats_path, encoding="utf-8") as fh:
            stats = json.load(fh)
        print("export stats.json:", stats)
    summary_path = os.path.join(export_dir, "persons_summary.json")
    if os.path.exists(summary_path):
        with open(summary_path, encoding="utf-8") as fh:
            summary = json.load(fh)
        print("export persons_summary count:", len(summary))
        ids = {p["id"] for p in summary}
        for pid_s in spec["fact_set_gates"]:
            if int(pid_s) not in ids:
                raise AssertionError(
                    "person %s missing from export summary" % pid_s)


def main():
    db_path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DB
    if not os.path.exists(db_path):
        print("DB not found: %s" % db_path)
        return 1
    spec = load_spec()

    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()
        if already_applied(cur, spec):
            print("ALREADY APPLIED: tinnie-biggie state is present; "
                  "no writes made.")
            return 0
    finally:
        conn.close()

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = "%s.backup-%s" % (db_path, stamp)
    if os.path.exists(backup):
        print("Backup already exists: %s" % backup)
        return 1
    shutil.copy2(db_path, backup)
    print("Backup written: %s" % backup)

    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()
        gate(cur, spec)
        print("Gates passed.")
        register = apply_changes(cur, spec)
        verify(cur, spec)
        conn.commit()
        print("Committed.")
    except Exception as exc:  # noqa: BLE001 - stop-on-surprise contract
        conn.rollback()
        print("ABORTED, DB unchanged: %s" % exc)
        return 1
    finally:
        conn.close()

    with open(OUT_REGISTER, "w", encoding="utf-8") as fh:
        json.dump(register, fh, indent=2, ensure_ascii=False)
    print("Register written: %s (%d facts, %d relationships, "
          "%d citations)"
          % (OUT_REGISTER, len(register["detached_facts"]),
             len(register["detached_relationships"]),
             len(register["detached_citations"])))

    run_export(db_path)
    export_integrity_check(spec)
    print("DONE: tinnie-biggie correction applied.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
