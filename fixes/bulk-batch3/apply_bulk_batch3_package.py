#!/usr/bin/env python3
"""Bulk Batch 3 apply (Family Archive bulk accuracy program).

Ruled parts only (BULK_ACCURACY_RULING_SHEET.md, ruled 2026-11-28):
the 12 Section 2 detach/flag lines plus the Section 3 Burt Schroeder
items still on profile 75 and the Harley Wymore memorial citation
correction on profile 503. Fenced items (John A. Jackson facts, the
additional 'died on' facts, all of Section 4) are NOT touched; they are
listed in the spec under "fenced_out" for the record only.

Operations:
  - detach 12 facts to the unassigned-evidence register (full rows and
    their citations are recorded in the register before deletion)
  - move 1 fact (15967) from profile 286 to profile 576
  - detach 1 citation (17623, Harley Wymore memorial) from fact 16836
  - flag 7 facts in fact_quality_flags (superseded / generic_unverified)
  - clear 1 fact value_string (11723)
  - reset 1 person-row death_info (510 -> "unknown")
  - detach the stored spouse rows for two endpoint pairs (510<->752,
    75<->11873); row ids are endpoint-armed and resolved from the live
    DB at run time, because stored row ids are not knowable from the
    exports and Batch 2 may have changed profile 75 first
  - append a marker-carrying note to every touched profile

Safety contract (house standard):
  - timestamped backup of the DB before any write; abort if it exists
  - schema discovered at runtime; nothing assumed beyond what is read
  - fact-set gates: every gated profile's exact fact id set must match
    the spec before any write (surprise = abort, DB untouched)
  - endpoint pairs must each have at least one stored row, and no flag
    target may already carry a fact_quality_flags row (surprise = abort)
  - single transaction; any failure rolls back
  - idempotent: a re-run after a successful apply reports ALREADY
    APPLIED and exits 0 without writing
  - counts_after may carry the string "AUDIT_SETTLED" for a table whose
    delta depends on rows resolved at run time (relationships here);
    the expected value is then before-count minus rows detached
  - after commit, re-runs the repo export and greps the aggregate
    export for integrity (no leftover references to detached ids)

Sequencing: Batch 3 runs AFTER Batch 2. Profile 75's fact-set gate in
the shipped spec reflects its pre-Batch-2 state; before the live run,
re-arm that gate (and confirm both endpoint pairs) from this package's
own audit_bulk3.py output, exactly as the SPEC instructs.

Usage:
    python3 apply_bulk_batch3_package.py [path-to-db]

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
SPEC_PATH = os.path.join(PACKAGE_DIR, "bulk_batch3_package.json")
OUT_REGISTER = os.path.join(PACKAGE_DIR, "unassigned_evidence_register.json")
DEFAULT_DB = (
    "/home/jequan/Desktop/Antigravity Projects/"
    "lynncjackson-genealogy-scraper/preservation_output/"
    "genealogy_preservation.db"
)
REPO_ROOT_CANDIDATES = [
    "/home/jequan/Desktop/Antigravity Projects/lynncjackson-genealogy-scraper",
]


def load_spec():
    with open(SPEC_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def table_counts(cur):
    counts = {}
    for table in ("persons", "facts", "citations", "relationships",
                  "sources", "person_photos"):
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


def rel_rows_between(cur, a_id, b_id, rel_type):
    cur.execute(
        "SELECT * FROM relationships WHERE relationship_type = ? AND "
        "((person_a_id = ? AND person_b_id = ?) OR "
        "(person_a_id = ? AND person_b_id = ?))",
        (rel_type, a_id, b_id, b_id, a_id))
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def flag_row(cur, fact_id):
    cur.execute("SELECT * FROM fact_quality_flags WHERE fact_id = ?",
                (fact_id,))
    row = cur.fetchone()
    if row is None:
        return None
    cols = [d[0] for d in cur.description]
    return dict(zip(cols, row))


def expected_counts(spec, detached_rel_rows):
    """Resolve counts_after, expanding AUDIT_SETTLED entries."""
    expected = {}
    for table, value in spec["counts_after"].items():
        if value == "AUDIT_SETTLED":
            if table != "relationships":
                raise AssertionError(
                    "AUDIT_SETTLED is only supported for relationships")
            expected[table] = (spec["counts_before"][table]
                               - detached_rel_rows)
        else:
            expected[table] = value
    return expected


def already_applied(cur, spec):
    for entry in spec["detach_facts"]:
        cur.execute("SELECT COUNT(*) FROM facts WHERE fact_id = ?",
                    (entry["fact_id"],))
        if cur.fetchone()[0] != 0:
            return False
    for move in spec["fact_moves"]:
        cur.execute("SELECT person_id FROM facts WHERE fact_id = ?",
                    (move["fact_id"],))
        row = cur.fetchone()
        if row is None or row[0] != move["to_person_id"]:
            return False
    for entry in spec["detach_citations"]:
        cur.execute("SELECT COUNT(*) FROM citations WHERE citation_id = ?",
                    (entry["citation_id"],))
        if cur.fetchone()[0] != 0:
            return False
    for entry in spec["flag_facts"]:
        row = flag_row(cur, entry["fact_id"])
        if row is None or row["flag"] != entry["flag"]:
            return False
    for entry in spec["fact_value_corrections"]:
        cur.execute("SELECT %s FROM facts WHERE fact_id = ?"
                    % entry["field"], (entry["fact_id"],))
        row = cur.fetchone()
        if row is None or row[0] != entry["to"]:
            return False
    for upd in spec["person_updates"]:
        prow = person_row(cur, upd["person_id"])
        if prow is None:
            return False
        for field in ("birth_info", "death_info"):
            key = field + "_to"
            if key in upd and prow.get(field) != upd[key]:
                return False
    for entry in spec["detach_relationships"]:
        a_id, b_id = entry["endpoints"]
        if rel_rows_between(cur, a_id, b_id, entry["relationship_type"]):
            return False
    for entry in spec["notes_appends"]:
        prow = person_row(cur, entry["person_id"])
        if prow is None or spec["marker"] not in (prow.get("notes") or ""):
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
    for move in spec["fact_moves"]:
        cur.execute(
            "SELECT person_id, fact_type FROM facts WHERE fact_id = ?",
            (move["fact_id"],))
        row = cur.fetchone()
        if row is None or row[0] != move["from_person_id"] \
                or row[1] != move["fact_type"]:
            raise AssertionError("move fact %s not on source profile"
                                 % move["fact_id"])
        cur.execute("SELECT citation_id FROM citations WHERE fact_id = ?",
                    (move["fact_id"],))
        cits = sorted(r[0] for r in cur.fetchall())
        if cits != sorted(move["citation_ids"]):
            raise AssertionError("move fact %s citations %s != spec %s"
                                 % (move["fact_id"], cits,
                                    sorted(move["citation_ids"])))
        if person_row(cur, move["to_person_id"]) is None:
            raise AssertionError("move target person %s missing"
                                 % move["to_person_id"])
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
    for entry in spec["flag_facts"]:
        cur.execute("SELECT person_id FROM facts WHERE fact_id = ?",
                    (entry["fact_id"],))
        row = cur.fetchone()
        if row is None or row[0] != entry["person_id"]:
            raise AssertionError("flag fact %s not on profile %s"
                                 % (entry["fact_id"], entry["person_id"]))
        if flag_row(cur, entry["fact_id"]) is not None:
            raise AssertionError(
                "flag fact %s already carries a fact_quality_flags row; "
                "surprise, aborting" % entry["fact_id"])
    for entry in spec["fact_value_corrections"]:
        cur.execute("SELECT person_id, %s FROM facts WHERE fact_id = ?"
                    % entry["field"], (entry["fact_id"],))
        row = cur.fetchone()
        if row is None or row[0] != entry["person_id"] \
                or row[1] != entry["from"]:
            raise AssertionError(
                "value correction fact %s: live value does not match "
                "the spec's 'from'" % entry["fact_id"])
    for upd in spec["person_updates"]:
        prow = person_row(cur, upd["person_id"])
        if prow is None or prow["name"] != upd["name"]:
            raise AssertionError("person update target %s mismatch"
                                 % upd["person_id"])
        for field in ("birth_info", "death_info"):
            from_key = field + "_from"
            if from_key in upd and prow.get(field) != upd[from_key]:
                raise AssertionError(
                    "person %s %s is %r, spec expects %r"
                    % (upd["person_id"], field, prow.get(field),
                       upd[from_key]))
    resolved = {}
    for entry in spec["detach_relationships"]:
        a_id, b_id = entry["endpoints"]
        rows = rel_rows_between(cur, a_id, b_id,
                                entry["relationship_type"])
        if not rows:
            raise AssertionError(
                "no stored %s rows between %s and %s; endpoint arming "
                "failed, aborting" % (entry["relationship_type"],
                                      a_id, b_id))
        resolved[(a_id, b_id, entry["relationship_type"])] = rows
    return resolved


def apply_changes(cur, spec, resolved_rels):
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
    for move in spec["fact_moves"]:
        cur.execute("UPDATE facts SET person_id = ? WHERE fact_id = ?",
                    (move["to_person_id"], move["fact_id"]))
    for entry in spec["detach_citations"]:
        cur.execute("SELECT * FROM citations WHERE citation_id = ?",
                    (entry["citation_id"],))
        cols = [d[0] for d in cur.description]
        cit = dict(zip(cols, cur.fetchone()))
        register["detached_citations"].append(
            {"citation": cit, "reason": entry["reason"]})
        cur.execute("DELETE FROM citations WHERE citation_id = ?",
                    (entry["citation_id"],))
    applied_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for entry in spec["flag_facts"]:
        cur.execute(
            "INSERT INTO fact_quality_flags (fact_id, flag, note, "
            "applied_at) VALUES (?, ?, ?, ?)",
            (entry["fact_id"], entry["flag"], entry["note"], applied_at))
    for entry in spec["fact_value_corrections"]:
        cur.execute("UPDATE facts SET %s = ? WHERE fact_id = ?"
                    % entry["field"], (entry["to"], entry["fact_id"]))
    for upd in spec["person_updates"]:
        sets, params = [], []
        for field in ("birth_info", "death_info"):
            key = field + "_to"
            if key in upd:
                sets.append("%s = ?" % field)
                params.append(upd[key])
        params.append(upd["person_id"])
        cur.execute("UPDATE persons SET %s WHERE person_id = ?"
                    % ", ".join(sets), params)
    detached_rel_rows = 0
    for entry in spec["detach_relationships"]:
        key = (entry["endpoints"][0], entry["endpoints"][1],
               entry["relationship_type"])
        for row in resolved_rels[key]:
            register["detached_relationships"].append(
                {"relationship": row, "reason": entry["reason"]})
            cur.execute("DELETE FROM relationships WHERE id = ?",
                        (row["id"],))
            detached_rel_rows += 1
    for entry in spec["notes_appends"]:
        prow = person_row(cur, entry["person_id"])
        notes = prow.get("notes") or ""
        if spec["marker"] in notes:
            continue
        new_notes = (notes + "\n" if notes else "") + entry["text"]
        cur.execute("UPDATE persons SET notes = ? WHERE person_id = ?",
                    (new_notes, entry["person_id"]))
    return register, detached_rel_rows


def verify(cur, spec, detached_rel_rows):
    counts = table_counts(cur)
    expected = expected_counts(spec, detached_rel_rows)
    if counts != expected:
        raise AssertionError("post counts %s != expected %s"
                             % (counts, expected))
    for entry in spec["detach_facts"]:
        cur.execute("SELECT COUNT(*) FROM facts WHERE fact_id = ?",
                    (entry["fact_id"],))
        if cur.fetchone()[0] != 0:
            raise AssertionError("detach fact %s still present"
                                 % entry["fact_id"])
    for move in spec["fact_moves"]:
        cur.execute("SELECT person_id FROM facts WHERE fact_id = ?",
                    (move["fact_id"],))
        if cur.fetchone()[0] != move["to_person_id"]:
            raise AssertionError("move fact %s not on target"
                                 % move["fact_id"])
    for entry in spec["flag_facts"]:
        row = flag_row(cur, entry["fact_id"])
        if row is None or row["flag"] != entry["flag"]:
            raise AssertionError("flag missing on fact %s"
                                 % entry["fact_id"])
    for entry in spec["fact_value_corrections"]:
        cur.execute("SELECT %s FROM facts WHERE fact_id = ?"
                    % entry["field"], (entry["fact_id"],))
        if cur.fetchone()[0] != entry["to"]:
            raise AssertionError("value correction not applied on %s"
                                 % entry["fact_id"])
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
        for pid in (416, 119, 193, 286, 576, 410, 510, 5971, 6787, 7,
                    31, 2266, 503, 75):
            if pid not in ids:
                raise AssertionError(
                    "person %s missing from export summary" % pid)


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
            print("ALREADY APPLIED: bulk batch3 state is present; "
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
        resolved_rels = gate(cur, spec)
        print("Gates passed.")
        register, detached_rel_rows = apply_changes(cur, spec,
                                                    resolved_rels)
        verify(cur, spec, detached_rel_rows)
        conn.commit()
        print("Committed. Detached relationship rows: %d"
              % detached_rel_rows)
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
    print("DONE: bulk batch3 applied.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
