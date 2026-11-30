#!/usr/bin/env python3
"""Hersel Davis merge package apply (Family Archive).

Merges profile 2646 (Hershel Davis, from DavisHesterMorris.htm)
into profile 8158 (Hersel R. Davis) and detaches the infant layer
that has sat on 8158, under Jequan Davis's ruling of 2026-11-18
that Hersel and Hershel Davis are one person:

  - moves fact 16041 (the 1920 census fact: Hershel, age 6, in his
    mother Hester's household) from 2646 to 8158, keeping citation
    14851 (the 1920 dwelling record); citation 20773 (1930 census
    boilerplate on a 1920 fact) detaches to the register
  - detaches the duplicated infant pair from 8158 (facts 3797 and
    7592, Birth 14 May 1921; facts 3798 and 7593, Death 12 Mar
    1922 aged 9 months; ten citations) to the register as an
    unattributed infant layer: none of the citations quotes those
    dates (two quote the superseded 1915 birth, two quote the
    adult's 2005 death), and no record on file identifies the
    infant, so under the prevention rule the facts attach nowhere
  - retires profile 2646: its remaining facts (2165 Name, 2166
    Birth 1926, 2167 Death 1930, 18743 boilerplate Marriage) and
    their citations, its two parent links (rows 440 and 32173;
    8158 already carries both parents), and its one photo link
    (person_photos row 208156, photo 3415, a 1940 census document
    titled 'Hershel David Household', a different surname) are
    recorded in the register; any unified_photo_catalog row whose
    primary_person_id is 2646 is nulled and recorded; then the
    person row is deleted. Persons 3831 -> 3830
  - appends the package note to 8158's notes, gated on the armed
    notes text and its exact tail
  - gates 8158's six relationship rows byte-identical before and
    after (2070, 3453, 3454, 32169, 32170, 32194); they are kept,
    not touched

Safety contract (house standard):
  - already-applied is checked BEFORE any backup is written
  - timestamped backup of the DB before any write; abort if it
    exists
  - schema discovered at runtime (PRAGMA table_info); the columns
    this package writes are asserted to exist before any write
  - gates: exact counts, exact person rows, exact fact sets, exact
    fact and citation rows for everything moved or detached,
    notes tail, relationship rows (stop-on-surprise throughout)
  - a pre-delete sweep asserts nothing references 2646 in facts,
    relationships, person_photos or person_obituaries before the
    person row is deleted
  - single transaction; any failure rolls back
  - idempotent: a re-run after a successful apply reports ALREADY
    APPLIED and exits 0 without writing
  - after commit, writes the run register, re-runs the repo export
    (both candidate paths, repo root and pipeline/export/) and
    checks the aggregate export (2646 absent, 3830 persons)

Usage:
    python3 apply_hersel_davis_package.py [path-to-db]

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
SPEC_PATH = os.path.join(PACKAGE_DIR, "hersel_davis_package.json")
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

REQUIRED_COLUMNS = {
    "persons": {"person_id", "name", "notes", "evidence_level",
                "birth_info", "death_info"},
    "facts": {"fact_id", "person_id", "fact_type", "date_string",
              "place_string", "value_string", "place_id"},
    "citations": {"citation_id", "fact_id", "source_id",
                  "evidence_text"},
    "relationships": {"id", "person_a_id", "person_b_id",
                      "relationship_type", "evidence_text",
                      "certainty"},
    "sources": {"source_id", "title", "url", "dataset"},
    "person_photos": {"id", "person_id", "photo_id",
                      "confidence_score", "is_primary"},
    "person_obituaries": {"id", "person_id", "obituary_id"},
}


def load_spec():
    with open(SPEC_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def check_schema(cur):
    for table, needed in REQUIRED_COLUMNS.items():
        cur.execute("PRAGMA table_info(%s)" % table)
        have = {r[1] for r in cur.fetchall()}
        if not have:
            raise AssertionError("table %s not found" % table)
        missing = needed - have
        if missing:
            raise AssertionError(
                "table %s is missing columns %s (has %s)"
                % (table, sorted(missing), sorted(have)))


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


def _row_dict(cur):
    row = cur.fetchone()
    if row is None:
        return None
    cols = [d[0] for d in cur.description]
    return dict(zip(cols, row))


def person_row(cur, person_id):
    cur.execute("SELECT * FROM persons WHERE person_id = ?",
                (person_id,))
    return _row_dict(cur)


def fact_row(cur, fact_id):
    cur.execute("SELECT * FROM facts WHERE fact_id = ?", (fact_id,))
    return _row_dict(cur)


def citation_row(cur, citation_id):
    cur.execute("SELECT * FROM citations WHERE citation_id = ?",
                (citation_id,))
    return _row_dict(cur)


def rel_row(cur, rel_id):
    cur.execute("SELECT * FROM relationships WHERE id = ?", (rel_id,))
    return _row_dict(cur)


def check_fields(kind, row, armed, fields):
    if row is None:
        raise AssertionError("%s is missing" % kind)
    for field in fields:
        if row.get(field) != armed[field]:
            raise AssertionError(
                "%s field %s is %r, spec expects %r"
                % (kind, field, row.get(field), armed[field]))


FACT_FIELDS = ("person_id", "fact_type", "date_string",
               "place_string", "value_string", "place_id")
CIT_FIELDS = ("fact_id", "source_id", "evidence_text")
REL_FIELDS = ("person_a_id", "person_b_id", "relationship_type",
              "evidence_text", "certainty")


def check_fact(cur, entry, person_id):
    armed = dict(entry)
    armed["person_id"] = person_id
    check_fields("fact %s" % entry["fact_id"],
                 fact_row(cur, entry["fact_id"]), armed, FACT_FIELDS)


def check_citations(cur, fact_id, citations):
    actual = {}
    cur.execute("SELECT citation_id FROM citations WHERE fact_id = ?",
                (fact_id,))
    ids = sorted(r[0] for r in cur.fetchall())
    expected = sorted(c["citation_id"] for c in citations)
    if ids != expected:
        raise AssertionError(
            "fact %s citation set %s != spec %s"
            % (fact_id, ids, expected))
    for entry in citations:
        armed = dict(entry)
        armed["fact_id"] = fact_id
        check_fields("citation %s" % entry["citation_id"],
                     citation_row(cur, entry["citation_id"]),
                     armed, CIT_FIELDS)


def check_rel(cur, entry):
    check_fields("relationship %s" % entry["id"],
                 rel_row(cur, entry["id"]), entry, REL_FIELDS)


def already_applied(cur, spec):
    pid = spec["notes_append"]["person_id"]
    prow = person_row(cur, pid)
    if prow is None or spec["marker"] not in (prow.get("notes") or ""):
        return False
    retire_id = spec["retire_person"]["person_id"]
    if person_row(cur, retire_id) is not None:
        return False
    if fact_ids_of(cur, pid) != sorted(spec["fact_set_after"][str(pid)]):
        return False
    moved = fact_row(cur, spec["move_fact"]["fact_id"])
    if moved is None or moved["person_id"] != pid:
        return False
    return True


def gate(cur, spec):
    counts = table_counts(cur)
    if counts != spec["counts_before"]:
        raise AssertionError(
            "count gate failed: live %s != spec %s"
            % (counts, spec["counts_before"]))
    for pid_s, armed in spec["person_rows"].items():
        prow = person_row(cur, int(pid_s))
        check_fields("person %s" % pid_s, prow, armed, tuple(armed))
    pid = spec["notes_append"]["person_id"]
    notes = person_row(cur, pid).get("notes") or ""
    if not notes.endswith(spec["notes_append"]["tail_gate"]):
        raise AssertionError(
            "person %s notes do not end with the armed tail %r"
            % (pid, spec["notes_append"]["tail_gate"]))
    for pid_s, expected in spec["fact_set_gates"].items():
        actual = fact_ids_of(cur, int(pid_s))
        if actual != sorted(expected):
            raise AssertionError(
                "fact-set gate failed for person %s: live %s != spec %s"
                % (pid_s, actual, sorted(expected)))
    for entry in spec["kept_facts"]:
        row = fact_row(cur, entry["fact_id"])
        if row is None or row["person_id"] != entry["person_id"] \
                or row["fact_type"] != entry["fact_type"]:
            raise AssertionError(
                "kept fact %s not on profile %s as %s"
                % (entry["fact_id"], entry["person_id"],
                   entry["fact_type"]))
    mv = spec["move_fact"]
    check_fact(cur, mv, mv["from_person_id"])
    check_citations(cur, mv["fact_id"], mv["citations"])
    for entry in spec["detach_citations"]:
        armed = {"fact_id": entry["fact_id"],
                 "source_id": entry["source_id"],
                 "evidence_text": entry["evidence_text"]}
        check_fields("citation %s" % entry["citation_id"],
                     citation_row(cur, entry["citation_id"]),
                     armed, CIT_FIELDS)
    for entry in spec["detach_facts"]:
        check_fact(cur, entry, entry["person_id"])
        check_citations(cur, entry["fact_id"], entry["citations"])
    retire = spec["retire_person"]
    for entry in retire["facts"]:
        check_fact(cur, entry, retire["person_id"])
        check_citations(cur, entry["fact_id"], entry["citations"])
    for entry in retire["relationships"]:
        check_rel(cur, entry)
    cur.execute("SELECT * FROM person_photos WHERE person_id = ?",
                (retire["person_id"],))
    photo_rows = []
    cols = [d[0] for d in cur.description]
    for r in cur.fetchall():
        photo_rows.append(dict(zip(cols, r)))
    expected_photos = retire["person_photos"]
    if len(photo_rows) != len(expected_photos):
        raise AssertionError(
            "person_photos gate for %s: live %s != spec %s"
            % (retire["person_id"], photo_rows, expected_photos))
    for entry in expected_photos:
        match = [p for p in photo_rows if p["id"] == entry["id"]]
        if not match:
            raise AssertionError(
                "person_photos row %s missing" % entry["id"])
        check_fields("person_photos %s" % entry["id"], match[0],
                     entry, ("person_id", "photo_id",
                             "confidence_score", "is_primary"))
    cur.execute("SELECT COUNT(*) FROM person_obituaries "
                "WHERE person_id = ?", (retire["person_id"],))
    if cur.fetchone()[0] != retire["person_obituaries_expected"]:
        raise AssertionError(
            "person_obituaries gate for %s failed"
            % retire["person_id"])
    for entry in spec["relationship_gates"]:
        check_rel(cur, entry)


def upc_primary_rows(cur, person_id):
    """unified_photo_catalog rows whose primary_person_id points at
    the retired profile. Discovered at runtime; the table or column
    may not exist in every checkout, so absence reads as no rows."""
    cur.execute("SELECT name FROM sqlite_master WHERE type = 'table' "
                "AND name = 'unified_photo_catalog'")
    if cur.fetchone() is None:
        return None
    cur.execute("PRAGMA table_info(unified_photo_catalog)")
    cols = {r[1] for r in cur.fetchall()}
    if "primary_person_id" not in cols:
        return None
    if "photo_id" not in cols and "id" not in cols:
        return None
    cur.execute(
        "SELECT * FROM unified_photo_catalog "
        "WHERE primary_person_id = ?", (person_id,))
    rows = []
    colnames = [d[0] for d in cur.description]
    for r in cur.fetchall():
        rows.append(dict(zip(colnames, r)))
    return rows


def apply_changes(cur, spec):
    detached = {"facts": [], "citations": [], "relationships": [],
                "person_photos": [], "upc_updates": []}
    retire = spec["retire_person"]
    retire_id = retire["person_id"]
    pid = spec["notes_append"]["person_id"]

    mv = spec["move_fact"]
    cur.execute("UPDATE facts SET person_id = ? WHERE fact_id = ?",
                (mv["to_person_id"], mv["fact_id"]))
    print("Moved fact %s from %s to %s"
          % (mv["fact_id"], mv["from_person_id"], mv["to_person_id"]))

    for entry in spec["detach_citations"]:
        row = citation_row(cur, entry["citation_id"])
        detached["citations"].append(
            {"citation_id": row["citation_id"], "fact_id": row["fact_id"],
             "source_id": row["source_id"],
             "evidence_text": row["evidence_text"],
             "reason": entry["reason"]})
        cur.execute("DELETE FROM citations WHERE citation_id = ?",
                    (entry["citation_id"],))
        print("Detached citation %s to the register"
              % entry["citation_id"])

    def detach_fact(entry, person_id, reason):
        frow = fact_row(cur, entry["fact_id"])
        cits = []
        for centry in entry["citations"]:
            crow = citation_row(cur, centry["citation_id"])
            cits.append({"citation_id": crow["citation_id"],
                         "fact_id": crow["fact_id"],
                         "source_id": crow["source_id"],
                         "evidence_text": crow["evidence_text"]})
            cur.execute("DELETE FROM citations WHERE citation_id = ?",
                        (centry["citation_id"],))
        detached["facts"].append(
            {"fact_id": frow["fact_id"], "person_id": person_id,
             "fact_type": frow["fact_type"],
             "date_string": frow["date_string"],
             "place_string": frow["place_string"],
             "value_string": frow["value_string"],
             "place_id": frow["place_id"], "citations": cits,
             "reason": reason})
        cur.execute("DELETE FROM facts WHERE fact_id = ?",
                    (entry["fact_id"],))
        print("Detached fact %s (%s) to the register"
              % (entry["fact_id"], entry["fact_type"]))

    for entry in spec["detach_facts"]:
        detach_fact(entry, entry["person_id"],
                    "Duplicated infant layer on 8158 (b. 14 May 1921 / "
                    "d. 12 Mar 1922): no citation quotes these dates; "
                    "detached as an unattributed infant under the "
                    "prevention rule.")
    for entry in retire["facts"]:
        detach_fact(entry, retire_id,
                    "Fact of retired duplicate profile 2646 (Hershel "
                    "Davis), merged into 8158 under the 2026-11-18 "
                    "one-person ruling; recorded here as the retired "
                    "layer.")

    for entry in retire["relationships"]:
        row = rel_row(cur, entry["id"])
        detached["relationships"].append(dict(row))
        cur.execute("DELETE FROM relationships WHERE id = ?",
                    (entry["id"],))
        print("Deleted duplicate relationship row %s" % entry["id"])

    for entry in retire["person_photos"]:
        cur.execute("SELECT * FROM person_photos WHERE id = ?",
                    (entry["id"],))
        row = _row_dict(cur)
        detached["person_photos"].append(dict(row))
        cur.execute("DELETE FROM person_photos WHERE id = ?",
                    (entry["id"],))
        print("Detached person_photos row %s (photo %s) to the register"
              % (entry["id"], entry["photo_id"]))

    upc_rows = upc_primary_rows(cur, retire_id)
    if upc_rows:
        for row in upc_rows:
            if row.get("photo_id") is not None:
                key_col, key = "photo_id", row["photo_id"]
            else:
                key_col, key = "id", row["id"]
            detached["upc_updates"].append(
                {"photo_id": key, "primary_person_id_was": retire_id,
                 "primary_person_id_now": None})
            cur.execute(
                "UPDATE unified_photo_catalog SET primary_person_id "
                "= NULL WHERE primary_person_id = ? AND %s = ?"
                % key_col, (retire_id, key))
            print("Nulled unified_photo_catalog primary_person_id "
                  "for photo %s" % key)

    for table, column in (("facts", "person_id"),
                          ("person_photos", "person_id"),
                          ("person_obituaries", "person_id")):
        cur.execute("SELECT COUNT(*) FROM %s WHERE %s = ?"
                    % (table, column), (retire_id,))
        left = cur.fetchone()[0]
        if left:
            raise AssertionError(
                "pre-delete sweep: %s still references %s (%d rows)"
                % (table, retire_id, left))
    cur.execute("SELECT COUNT(*) FROM relationships WHERE "
                "person_a_id = ? OR person_b_id = ?",
                (retire_id, retire_id))
    if cur.fetchone()[0]:
        raise AssertionError(
            "pre-delete sweep: relationships still reference %s"
            % retire_id)

    retired_row = person_row(cur, retire_id)
    cur.execute("DELETE FROM persons WHERE person_id = ?",
                (retire_id,))
    print("Deleted retired profile %s (%s)"
          % (retire_id, retired_row["name"]))

    prow = person_row(cur, pid)
    new_notes = (prow.get("notes") or "") + spec["notes_append"]["append"]
    cur.execute("UPDATE persons SET notes = ? WHERE person_id = ?",
                (new_notes, pid))
    print("Appended the package note to %s" % pid)
    return detached, retired_row


def verify(cur, spec, detached, retired_row, rels_before):
    counts = table_counts(cur)
    if counts != spec["counts_after"]:
        raise AssertionError("post counts %s != expected %s"
                             % (counts, spec["counts_after"]))
    retire_id = spec["retire_person"]["person_id"]
    if person_row(cur, retire_id) is not None:
        raise AssertionError("retired profile %s still present"
                             % retire_id)
    pid = spec["notes_append"]["person_id"]
    if fact_ids_of(cur, pid) != sorted(spec["fact_set_after"][str(pid)]):
        raise AssertionError(
            "post fact set for person %s is %s, expected %s"
            % (pid, fact_ids_of(cur, pid),
               sorted(spec["fact_set_after"][str(pid)])))
    mv = spec["move_fact"]
    moved = fact_row(cur, mv["fact_id"])
    if moved is None or moved["person_id"] != pid:
        raise AssertionError("moved fact %s not on %s"
                             % (mv["fact_id"], pid))
    cur.execute("SELECT citation_id FROM citations WHERE fact_id = ?",
                (mv["fact_id"],))
    if sorted(r[0] for r in cur.fetchall()) \
            != sorted(mv["kept_citation_ids"]):
        raise AssertionError(
            "moved fact %s citations are not the kept set %s"
            % (mv["fact_id"], mv["kept_citation_ids"]))
    for entry in spec["detach_facts"]:
        if fact_row(cur, entry["fact_id"]) is not None:
            raise AssertionError("detached fact %s still present"
                                 % entry["fact_id"])
    for entry in spec["relationship_gates"]:
        if rel_row(cur, entry["id"]) != rels_before[entry["id"]]:
            raise AssertionError(
                "relationship row %s changed during the run"
                % entry["id"])
    prow = person_row(cur, pid)
    armed_notes = spec["person_rows"][str(pid)]["notes"] \
        + spec["notes_append"]["append"]
    if (prow.get("notes") or "") != armed_notes:
        raise AssertionError("post notes do not equal armed notes + append")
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
        if len(summary) != spec["counts_after"]["persons"]:
            raise AssertionError(
                "export summary count %s != expected %s"
                % (len(summary), spec["counts_after"]["persons"]))
        ids = {p["id"] for p in summary}
        retire_id = spec["retire_person"]["person_id"]
        if retire_id in ids:
            raise AssertionError(
                "retired person %s still in the export summary"
                % retire_id)
        pid = spec["notes_append"]["person_id"]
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
        check_schema(cur)
        if already_applied(cur, spec):
            print("ALREADY APPLIED: hersel-davis-infant-pair state is "
                  "present; no writes made.")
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
        rels_before = {e["id"]: rel_row(cur, e["id"])
                       for e in spec["relationship_gates"]}
        detached, retired_row = apply_changes(cur, spec)
        verify(cur, spec, detached, retired_row, rels_before)
        conn.commit()
        print("Committed.")
    except Exception as exc:  # noqa: BLE001 - stop-on-surprise contract
        conn.rollback()
        print("ABORTED, DB unchanged: %s" % exc)
        return 1
    finally:
        conn.close()

    register = {"register": "unassigned_evidence",
                "created_by_package": spec["package"],
                "retired_person": retired_row,
                "detached_facts": detached["facts"],
                "detached_relationships": detached["relationships"],
                "detached_citations": detached["citations"],
                "detached_person_photos": detached["person_photos"],
                "upc_updates": detached["upc_updates"]}
    with open(OUT_REGISTER, "w", encoding="utf-8") as fh:
        json.dump(register, fh, indent=2, ensure_ascii=False)
    print("Register written: %s (%d facts, %d citations, %d "
          "relationships, %d photo links detached; profile %s retired)"
          % (OUT_REGISTER, len(detached["facts"]),
             len(detached["citations"]),
             len(detached["relationships"]),
             len(detached["person_photos"]),
             spec["retire_person"]["person_id"]))

    run_export(db_path)
    export_integrity_check(spec)
    print("DONE: hersel-davis-infant-pair package applied.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
