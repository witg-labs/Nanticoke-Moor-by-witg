#!/usr/bin/env python3
"""William E. Jackson obituary package apply (Family Archive).

Files profile 12019's own obituary (Watson Funeral Home, Millsboro;
published 16 Jul 2003; Mitsawokett obituary collection) as a new
source and builds the profile out from it:

  - creates the William obituary source (id allocated dynamically,
    max+1 at run time; dataset read from source 2711 and reused)
  - adds two facts on 12019, each with one citation to the new
    source: Occupation ("retired carpenter and farmer") and
    Affiliation ("Member of Harmony United Methodist Church,
    Millsboro, Delaware" -- a deliberate new fact_type; no existing
    type fits church membership and fact_type is free text with
    only a NOT NULL constraint)
  - attaches four citations: Death 10131 (died at home in
    Millsboro), Burial 28332 (service 11 a.m. Friday 18 Jul 2003,
    burial in the church cemetery; the citation carries the 18 Jul
    vs 19 Jul conflict as a flag, not a fix), Marriage 28333 (wife
    "Doreen Clark Jackson," 53 years; no date set), and Name 10129
    (his mother Agnes G. Jackson's obituary naming him a surviving
    son, cited as corroboration only)
  - the Agnes citation's source is resolved at runtime: an existing
    Agnes obituary source (title LIKE '%Agnes%Jackson%obituary%' or
    '%Obituary of Agnes%') is reused, else a second new source is
    created. The apply prints which branch it took. The obituary is
    NOT attached to profile 9964: its 'Agnes G. Jackson' died
    23 Apr 2000, while 9964 carries 23 Aug 2000
  - appends the package note to 12019's notes, gated on the current
    notes ending with the exact armed tail
  - gates the two child_of rows (32198 to Samuel Jackson 10725,
    32199 to Agnes Beatrice Wright 9964) byte-identical before and
    after; they are kept, not touched

Safety contract (house standard):
  - already-applied is checked BEFORE any backup is written, so a
    same-second re-run cannot false-abort on "Backup already exists"
  - timestamped backup of the DB before any write; abort if it exists
  - schema discovered at runtime (PRAGMA table_info); the columns
    this package writes are asserted to exist before any write
  - gates: exact counts, exact fact set on 12019, kept-fact shapes,
    notes tail, relationship rows, source 2711 present, and the new
    William source title not already present (surprise = abort)
  - new ids are allocated max+1 inside the transaction, never
    hardcoded in the spec
  - single transaction; any failure rolls back
  - idempotent: a re-run after a successful apply reports ALREADY
    APPLIED and exits 0 without writing
  - after commit, writes the run register, re-runs the repo export
    (both candidate paths, repo root and pipeline/export/) and
    checks the aggregate export

Usage:
    python3 apply_william_jackson_package.py [path-to-db]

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
SPEC_PATH = os.path.join(PACKAGE_DIR, "william_jackson_package.json")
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
    "persons": {"person_id", "name", "notes", "evidence_level"},
    "facts": {"fact_id", "person_id", "fact_type", "date_string",
              "place_string", "value_string", "place_id"},
    "citations": {"citation_id", "fact_id", "source_id",
                  "evidence_text"},
    "relationships": {"id", "person_a_id", "person_b_id",
                      "relationship_type"},
    "sources": {"source_id", "title", "url", "dataset"},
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


def source_by_title(cur, title):
    cur.execute("SELECT * FROM sources WHERE title = ?", (title,))
    row = cur.fetchone()
    if row is None:
        return None
    cols = [d[0] for d in cur.description]
    return dict(zip(cols, row))


def find_agnes_source(cur, spec):
    patterns = spec["agnes_branch"]["like_patterns"]
    where = " OR ".join("title LIKE ?" for _ in patterns)
    cur.execute("SELECT * FROM sources WHERE %s ORDER BY source_id"
                % where, tuple(patterns))
    rows = cur.fetchall()
    if not rows:
        return None
    cols = [d[0] for d in cur.description]
    return dict(zip(cols, rows[0]))


def citation_exists(cur, fact_id, evidence_text):
    cur.execute(
        "SELECT citation_id FROM citations WHERE fact_id = ? "
        "AND evidence_text = ?", (fact_id, evidence_text))
    return cur.fetchone() is not None


def new_fact_present(cur, entry):
    cur.execute(
        "SELECT fact_id FROM facts WHERE person_id = ? "
        "AND fact_type = ? AND value_string = ?",
        (entry["person_id"], entry["fact_type"], entry["value_string"]))
    return cur.fetchone() is not None


def already_applied(cur, spec):
    prow = person_row(cur, spec["notes_append"]["person_id"])
    if prow is None or spec["marker"] not in (prow.get("notes") or ""):
        return False
    for entry in spec["new_sources"]:
        if source_by_title(cur, entry["title"]) is None:
            return False
    for entry in spec["new_facts"]:
        if not new_fact_present(cur, entry):
            return False
        if not citation_exists(cur, _fact_id_of(cur, entry),
                               entry["citation"]["evidence_text"]):
            return False
    for entry in spec["citation_attaches"]:
        if not citation_exists(cur, entry["fact_id"],
                               entry["evidence_text"]):
            return False
    for entry in spec["relationship_gates"]:
        if not rel_gate_ok(cur, entry):
            return False
    return True


def _fact_id_of(cur, entry):
    cur.execute(
        "SELECT fact_id FROM facts WHERE person_id = ? "
        "AND fact_type = ? AND value_string = ?",
        (entry["person_id"], entry["fact_type"], entry["value_string"]))
    row = cur.fetchone()
    return row[0] if row else None


def rel_gate_ok(cur, entry):
    row = rel_row(cur, entry["id"])
    return row is not None \
        and row["person_a_id"] == entry["person_a_id"] \
        and row["person_b_id"] == entry["person_b_id"] \
        and row["relationship_type"] == entry["relationship_type"]


def gate(cur, spec):
    counts = table_counts(cur)
    if counts != spec["counts_before"]:
        raise AssertionError(
            "count gate failed: live %s != spec %s"
            % (counts, spec["counts_before"]))
    pid = spec["notes_append"]["person_id"]
    prow = person_row(cur, pid)
    armed = spec["person_rows"][str(pid)]
    if prow is None:
        raise AssertionError("person %s missing" % pid)
    if prow["name"] != armed["name"]:
        raise AssertionError("person %s name is %r, spec expects %r"
                             % (pid, prow["name"], armed["name"]))
    if prow.get("evidence_level") != armed["evidence_level"]:
        raise AssertionError(
            "person %s evidence_level is %r, spec expects %r"
            % (pid, prow.get("evidence_level"), armed["evidence_level"]))
    notes = prow.get("notes") or ""
    if notes != armed["notes"]:
        raise AssertionError(
            "person %s notes do not match the armed audit text exactly"
            % pid)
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
        cur.execute("SELECT person_id, fact_type FROM facts "
                    "WHERE fact_id = ?", (entry["fact_id"],))
        row = cur.fetchone()
        if row is None or row[0] != entry["person_id"] \
                or row[1] != entry["fact_type"]:
            raise AssertionError("kept fact %s not on profile %s as %s"
                                 % (entry["fact_id"], entry["person_id"],
                                    entry["fact_type"]))
    for entry in spec["relationship_gates"]:
        if not rel_gate_ok(cur, entry):
            raise AssertionError(
                "relationship gate failed for row %s (%s: %s -> %s)"
                % (entry["id"], entry["relationship_type"],
                   entry["person_a_id"], entry["person_b_id"]))
    gate_src = spec["dataset_gate"]["source_id"]
    cur.execute("SELECT COUNT(*) FROM sources WHERE source_id = ?",
                (gate_src,))
    if cur.fetchone()[0] != 1:
        raise AssertionError("dataset gate source %s missing" % gate_src)
    for entry in spec["new_sources"]:
        if source_by_title(cur, entry["title"]) is not None:
            raise AssertionError(
                "new source title already present but the package is "
                "not applied: %r" % entry["title"])
    for entry in spec["new_facts"]:
        if new_fact_present(cur, entry):
            raise AssertionError(
                "new fact already present but the package is not "
                "applied: %s on %s" % (entry["fact_type"],
                                       entry["person_id"]))


def next_id(cur, table, column):
    cur.execute("SELECT COALESCE(MAX(%s), 0) + 1 FROM %s"
                % (column, table))
    return cur.fetchone()[0]


def apply_changes(cur, spec):
    created = {"sources": [], "facts": [], "citations": []}
    pid = spec["notes_append"]["person_id"]

    gate_src = spec["dataset_gate"]["source_id"]
    cur.execute("SELECT dataset FROM sources WHERE source_id = ?",
                (gate_src,))
    dataset = cur.fetchone()[0]
    print("Dataset reused from source %s: %r" % (gate_src, dataset))

    source_ids = {}
    for entry in spec["new_sources"]:
        sid = next_id(cur, "sources", "source_id")
        cur.execute(
            "INSERT INTO sources (source_id, title, url, dataset) "
            "VALUES (?, ?, ?, ?)",
            (sid, entry["title"], entry.get("url"), dataset))
        source_ids[entry["key"]] = sid
        created["sources"].append(
            {"source_id": sid, "title": entry["title"],
             "url": entry.get("url"), "dataset": dataset})
        print("Created source %s: %s" % (sid, entry["title"]))

    agnes = find_agnes_source(cur, spec)
    if agnes is not None:
        branch = "existing"
        source_ids["agnes_obituary"] = agnes["source_id"]
        print("Agnes branch: existing, source_id %s (%s)"
              % (agnes["source_id"], agnes["title"]))
    else:
        branch = "created"
        centry = spec["agnes_branch"]["created_source"]
        sid = next_id(cur, "sources", "source_id")
        cur.execute(
            "INSERT INTO sources (source_id, title, url, dataset) "
            "VALUES (?, ?, ?, ?)",
            (sid, centry["title"], centry.get("url"), dataset))
        source_ids["agnes_obituary"] = sid
        created["sources"].append(
            {"source_id": sid, "title": centry["title"],
             "url": centry.get("url"), "dataset": dataset})
        print("Agnes branch: created, source_id %s (%s)"
              % (sid, centry["title"]))

    for entry in spec["new_facts"]:
        fid = next_id(cur, "facts", "fact_id")
        cur.execute(
            "INSERT INTO facts (fact_id, person_id, fact_type, "
            "date_string, place_string, value_string, place_id) "
            "VALUES (?, ?, ?, ?, ?, ?, NULL)",
            (fid, entry["person_id"], entry["fact_type"],
             entry["date_string"], entry["place_string"],
             entry["value_string"]))
        created["facts"].append(
            {"fact_id": fid, "person_id": entry["person_id"],
             "fact_type": entry["fact_type"],
             "value_string": entry["value_string"]})
        print("Created fact %s: %s on %s"
              % (fid, entry["fact_type"], entry["person_id"]))
        cid = next_id(cur, "citations", "citation_id")
        sid = source_ids[entry["citation"]["source_key"]]
        cur.execute(
            "INSERT INTO citations (citation_id, fact_id, source_id, "
            "evidence_text) VALUES (?, ?, ?, ?)",
            (cid, fid, sid, entry["citation"]["evidence_text"]))
        created["citations"].append(
            {"citation_id": cid, "fact_id": fid, "source_id": sid,
             "evidence_text": entry["citation"]["evidence_text"]})

    for entry in spec["citation_attaches"]:
        cid = next_id(cur, "citations", "citation_id")
        sid = source_ids[entry["source_key"]]
        cur.execute(
            "INSERT INTO citations (citation_id, fact_id, source_id, "
            "evidence_text) VALUES (?, ?, ?, ?)",
            (cid, entry["fact_id"], sid, entry["evidence_text"]))
        created["citations"].append(
            {"citation_id": cid, "fact_id": entry["fact_id"],
             "source_id": sid,
             "evidence_text": entry["evidence_text"]})
        print("Attached citation %s to fact %s (source %s)"
              % (cid, entry["fact_id"], sid))

    prow = person_row(cur, pid)
    new_notes = (prow.get("notes") or "") + spec["notes_append"]["append"]
    cur.execute("UPDATE persons SET notes = ? WHERE person_id = ?",
                (new_notes, pid))
    return branch, created


def verify(cur, spec, branch, created, rels_before):
    expected = spec["counts_after"] if branch == "existing" \
        else spec["counts_after_agnes_source_created"]
    counts = table_counts(cur)
    if counts != expected:
        raise AssertionError("post counts %s != expected %s (branch %s)"
                             % (counts, expected, branch))
    pid = spec["notes_append"]["person_id"]
    expected_facts = sorted(
        spec["fact_set_gates"][str(pid)]
        + [f["fact_id"] for f in created["facts"]])
    actual_facts = fact_ids_of(cur, pid)
    if actual_facts != expected_facts:
        raise AssertionError(
            "post fact set for person %s: %s != expected %s"
            % (pid, actual_facts, expected_facts))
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
    for fact in created["facts"]:
        cur.execute("SELECT person_id, fact_type, value_string "
                    "FROM facts WHERE fact_id = ?", (fact["fact_id"],))
        row = cur.fetchone()
        if row is None or row[0] != fact["person_id"] \
                or row[1] != fact["fact_type"] \
                or row[2] != fact["value_string"]:
            raise AssertionError("created fact %s does not read back"
                                 % fact["fact_id"])
    for cit in created["citations"]:
        cur.execute("SELECT fact_id, source_id, evidence_text "
                    "FROM citations WHERE citation_id = ?",
                    (cit["citation_id"],))
        row = cur.fetchone()
        if row is None or row[0] != cit["fact_id"] \
                or row[1] != cit["source_id"] \
                or row[2] != cit["evidence_text"]:
            raise AssertionError("created citation %s does not read back"
                                 % cit["citation_id"])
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
        check_schema(cur)
        if already_applied(cur, spec):
            print("ALREADY APPLIED: william-jackson-obituary state is "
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
        branch, created = apply_changes(cur, spec)
        verify(cur, spec, branch, created, rels_before)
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
                "agnes_branch": branch,
                "created_sources": created["sources"],
                "created_facts": created["facts"],
                "created_citations": created["citations"],
                "detached_facts": [], "detached_relationships": [],
                "detached_citations": []}
    with open(OUT_REGISTER, "w", encoding="utf-8") as fh:
        json.dump(register, fh, indent=2, ensure_ascii=False)
    print("Register written: %s (%d sources, %d facts, %d citations "
          "created; branch %s)"
          % (OUT_REGISTER, len(created["sources"]),
             len(created["facts"]), len(created["citations"]), branch))

    run_export(db_path)
    export_integrity_check(spec)
    print("DONE: william-jackson-obituary package applied.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
