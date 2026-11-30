#!/usr/bin/env python3
"""Phase 1 persona layer apply (Family Archive).

Creates the persona layer (personas, persona_facts,
person_persona_links) and backfills one persona per citation
cluster, keyed (person_id, source_id) through citations -> facts,
with one accepted link per persona recording the pre-layer state.
No existing table is altered; persona_facts is created empty and
earns its rows from future ingest only.

Discipline: backup first, single transaction, exact-count and
fingerprint gates armed from persona_layer_package.json (the PC
audit of 2026-11-30), stop-on-surprise, idempotent re-run keyed
on created_by = 'persona-layer-phase1'.

Usage:
    python3 apply_persona_layer.py [--db PATH] [--spec PATH]
"""

import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone

DEFAULT_DB = (
    "/home/jequan/Desktop/Antigravity Projects/"
    "tidewater-archiver/preservation_output/"
    "genealogy_preservation.db"
)
PACKAGE = "persona-layer-phase1"
CORE_TABLES = ("persons", "facts", "citations", "relationships",
               "sources", "person_photos")

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS personas (
        persona_id       INTEGER PRIMARY KEY,
        source_id        INTEGER,
        citation_id      INTEGER,
        name_as_recorded TEXT,
        recorded_text    TEXT,
        created_by       TEXT NOT NULL,
        created_at       TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS persona_facts (
        persona_fact_id  INTEGER PRIMARY KEY,
        persona_id       INTEGER NOT NULL,
        fact_type        TEXT NOT NULL,
        date_string      TEXT,
        place_string     TEXT,
        value_string     TEXT,
        place_id         INTEGER
    )""",
    """CREATE TABLE IF NOT EXISTS person_persona_links (
        link_id     INTEGER PRIMARY KEY,
        persona_id  INTEGER NOT NULL,
        person_id   INTEGER NOT NULL,
        status      TEXT NOT NULL,
        rationale   TEXT,
        decided_in  TEXT,
        decided_at  TEXT,
        UNIQUE (persona_id, person_id)
    )""",
    "CREATE INDEX IF NOT EXISTS idx_personas_source "
    "ON personas (source_id)",
    "CREATE INDEX IF NOT EXISTS idx_persona_facts_persona "
    "ON persona_facts (persona_id)",
    "CREATE INDEX IF NOT EXISTS idx_links_person "
    "ON person_persona_links (person_id)",
    "CREATE INDEX IF NOT EXISTS idx_links_persona "
    "ON person_persona_links (persona_id)",
    "CREATE INDEX IF NOT EXISTS idx_links_status "
    "ON person_persona_links (status)",
]


class GateError(Exception):
    pass


def fingerprint(cur, person_id):
    """sha256 over the profile's fact rows, citation rows and
    touching relationship rows. Identical construction to
    audit_persona_layer.py; the apply and the audit must agree."""
    h = hashlib.sha256()
    cur.execute("SELECT * FROM facts WHERE person_id = ? "
                "ORDER BY fact_id", (person_id,))
    cols = [d[0] for d in cur.description]
    facts = [dict(zip(cols, r)) for r in cur.fetchall()]
    h.update(json.dumps(facts, sort_keys=True, default=str)
             .encode("utf-8"))
    fact_ids = [f["fact_id"] for f in facts]
    cits = []
    if fact_ids:
        cur2 = cur.connection.cursor()
        marks = ",".join("?" for _ in fact_ids)
        cur2.execute("SELECT * FROM citations WHERE fact_id IN (%s) "
                     "ORDER BY citation_id" % marks, fact_ids)
        ccols = [d[0] for d in cur2.description]
        cits = [dict(zip(ccols, r)) for r in cur2.fetchall()]
    h.update(json.dumps(cits, sort_keys=True, default=str)
             .encode("utf-8"))
    cur.execute("SELECT * FROM relationships WHERE person_a_id = ? "
                "OR person_b_id = ? ORDER BY id",
                (person_id, person_id))
    rcols = [d[0] for d in cur.description]
    rels = [dict(zip(rcols, r)) for r in cur.fetchall()]
    h.update(json.dumps(rels, sort_keys=True, default=str)
             .encode("utf-8"))
    return h.hexdigest()


def core_counts(cur):
    out = {}
    for table in CORE_TABLES:
        cur.execute("SELECT COUNT(*) FROM %s" % table)
        out[table] = cur.fetchone()[0]
    return out


def table_exists(cur, name):
    cur.execute("SELECT COUNT(*) FROM sqlite_master "
                "WHERE type = 'table' AND name = ?", (name,))
    return cur.fetchone()[0] > 0


def check_fingerprints(cur, spec):
    bad = []
    for pid_s, want in spec["fingerprints"].items():
        got = fingerprint(cur, int(pid_s))
        if got != want:
            bad.append(int(pid_s))
    if bad:
        raise GateError("fingerprint mismatch on profiles %s "
                        "(concluded data differs from the audit)"
                        % bad)


def check_counts(cur, spec):
    got = core_counts(cur)
    if got != spec["expected_counts"]:
        raise GateError("core counts differ from the audit: "
                        "got %s, expected %s"
                        % (got, spec["expected_counts"]))


def build_clusters(cur):
    """(person_id, source_id) -> cluster dict, through citations
    joined to facts. fetchall first; no shared-cursor nesting."""
    cur.execute(
        "SELECT c.citation_id, c.fact_id, c.source_id, "
        "c.evidence_text, f.person_id, f.fact_type, f.value_string "
        "FROM citations c JOIN facts f ON f.fact_id = c.fact_id")
    rows = cur.fetchall()
    clusters = {}
    for cid, fid, sid, etext, pid, ftype, fval in rows:
        key = (pid, sid)
        cl = clusters.get(key)
        if cl is None:
            cl = clusters[key] = {
                "citation_ids": [], "evidence": {},
                "fact_ids": set(), "name_values": []}
        cl["citation_ids"].append(cid)
        cl["evidence"][cid] = etext
        cl["fact_ids"].add(fid)
        if ftype == "Name" and fval:
            cl["name_values"].append((fid, fval))
    return clusters


def main():
    args = sys.argv[1:]
    db_path = DEFAULT_DB
    spec_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "persona_layer_package.json")
    while args:
        a = args.pop(0)
        if a == "--db":
            db_path = args.pop(0)
        elif a == "--spec":
            spec_path = args.pop(0)
        else:
            print("unknown argument: %s" % a)
            return 2
    if not os.path.exists(db_path):
        print("DB not found: %s" % db_path)
        return 1
    with open(spec_path, "r", encoding="utf-8") as fh:
        spec = json.load(fh)
    created_by = spec["created_by"]
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_path = "%s.backup-%s" % (db_path, stamp)
    shutil.copy2(db_path, backup_path)
    print("backup: %s" % backup_path)

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    try:
        # Pre-flight gates, before any write.
        check_counts(cur, spec)
        check_fingerprints(cur, spec)
        clusters = build_clusters(cur)
        if len(clusters) != spec["expected_clusters"]:
            raise GateError("cluster count %d, expected %d"
                            % (len(clusters),
                               spec["expected_clusters"]))
        persons_with = len({p for p, _ in clusters})
        if persons_with != spec["expected_persons_with_clusters"]:
            raise GateError("persons with clusters %d, expected %d"
                            % (persons_with,
                               spec["expected_persons_with_clusters"]))
        null_source_clusters = sum(
            1 for (_, s) in clusters if s is None)
        null_source_citations = sum(
            len(c["citation_ids"])
            for (p, s), c in clusters.items() if s is None)
        covered = sum(len(c["citation_ids"])
                      for c in clusters.values())
        if covered != spec["expected_citations_covered"]:
            raise GateError("citations covered %d, expected %d"
                            % (covered,
                               spec["expected_citations_covered"]))

        already = 0
        if table_exists(cur, "personas"):
            cur.execute("SELECT COUNT(*) FROM personas "
                        "WHERE created_by = ?", (created_by,))
            already = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM personas")
            total_personas = cur.fetchone()[0]
            if total_personas != already:
                raise GateError(
                    "personas table holds %d rows not created by "
                    "this package; refusing to proceed"
                    % (total_personas - already))
        if already:
            if already != spec["expected_clusters"]:
                raise GateError(
                    "partial prior state: %d personas from this "
                    "package, expected %d; refusing to repair "
                    "silently" % (already, spec["expected_clusters"]))
            cur.execute("SELECT COUNT(*) FROM person_persona_links")
            n_links = cur.fetchone()[0]
            if n_links != already:
                raise GateError(
                    "prior state inconsistent: %d personas but %d "
                    "links" % (already, n_links))
            print("already applied: %d personas, %d links; core "
                  "counts and fingerprints verified unchanged"
                  % (already, n_links))
            conn.close()
            return 0

        cur.execute("SELECT person_id, name FROM persons")
        person_names = dict(cur.fetchall())

        for stmt in SCHEMA:
            cur.execute(stmt)

        n_personas = 0
        n_links = 0
        # Sort key must tolerate source_id None: the live DB
        # carries citations whose source_id IS NULL (22 rows at
        # the 2026-11-30 audit scale). They cluster under
        # (person_id, None) inside the audited cluster count and
        # form personas with source_id NULL: a mention whose
        # source was never recorded. Plain sorted() on the raw
        # keys raises TypeError comparing None to int (first
        # re-run abort, 2026-11-30).
        for (pid, sid) in sorted(
                clusters,
                key=lambda k: (k[0], k[1] is None,
                               k[1] if k[1] is not None else 0)):
            cl = clusters[(pid, sid)]
            if cl["name_values"]:
                name = sorted(cl["name_values"])[0][1]
                name_from = "name_fact"
            else:
                name = person_names[pid]
                name_from = "profile"
            recorded = {
                "citation_ids": sorted(cl["citation_ids"]),
                "fact_ids": sorted(cl["fact_ids"]),
                "evidence_texts": {
                    str(cid): cl["evidence"][cid]
                    for cid in sorted(cl["citation_ids"])},
                "name_from": name_from,
            }
            cur.execute(
                "INSERT INTO personas (source_id, citation_id, "
                "name_as_recorded, recorded_text, created_by, "
                "created_at) VALUES (?, NULL, ?, ?, ?, ?)",
                (sid, name, json.dumps(recorded, sort_keys=True),
                 created_by, now))
            persona_id = cur.lastrowid
            n_personas += 1
            cur.execute(
                "INSERT INTO person_persona_links (persona_id, "
                "person_id, status, rationale, decided_in, "
                "decided_at) VALUES (?, ?, ?, ?, ?, ?)",
                (persona_id, pid, spec["link_status"],
                 spec["link_rationale"], created_by, now))
            n_links += 1

        # Post gates, still inside the transaction.
        cur.execute("SELECT COUNT(*) FROM personas")
        if cur.fetchone()[0] != spec["expected_clusters"]:
            raise GateError("post: personas count wrong")
        cur.execute("SELECT COUNT(*) FROM person_persona_links")
        if cur.fetchone()[0] != spec["expected_clusters"]:
            raise GateError("post: links count wrong")
        cur.execute("SELECT COUNT(*) FROM persona_facts")
        if cur.fetchone()[0] != 0:
            raise GateError("post: persona_facts must stay empty "
                            "at backfill")
        cur.execute("SELECT COUNT(*) FROM person_persona_links "
                    "WHERE status != ?", (spec["link_status"],))
        if cur.fetchone()[0] != 0:
            raise GateError("post: a link is not %s"
                            % spec["link_status"])
        check_counts(cur, spec)
        check_fingerprints(cur, spec)
        conn.commit()
    except GateError as exc:
        conn.rollback()
        print("ABORT: %s" % exc)
        conn.close()
        return 1
    except Exception:
        conn.rollback()
        conn.close()
        raise

    register = {
        "package": PACKAGE,
        "applied_at": now,
        "db": db_path,
        "backup": backup_path,
        "personas_created": n_personas,
        "links_created": n_links,
        "null_source_clusters": null_source_clusters,
        "null_source_citations": null_source_citations,
        "persona_facts_created": 0,
        "core_counts_after": spec["expected_counts"],
        "fingerprints_verified": len(spec["fingerprints"]),
        "uncited_persons_no_persona": spec["uncited_persons"],
    }
    reg_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "persona_layer_register.json")
    with open(reg_path, "w", encoding="utf-8") as fh:
        json.dump(register, fh, indent=2, sort_keys=True)
    print("applied: %d personas, %d links, persona_facts empty; "
          "core counts and %d fingerprints verified"
          % (n_personas, n_links, len(spec["fingerprints"])))
    print("register: %s" % reg_path)
    conn.close()

    # Refresh the static export (house step). The new tables are
    # not exported in Phase 1, so exports should be unchanged;
    # running it proves the exporter is unaffected by the layer.
    repo_root = os.path.abspath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    candidates = [
        os.path.join(repo_root, "export_static_build_for_vercel.py"),
        os.path.join(repo_root, "pipeline", "export",
                     "export_static_build_for_vercel.py"),
    ]
    script = next((c for c in candidates if os.path.exists(c)), None)
    if script is None:
        print("WARNING: no export script found; exports not "
              "refreshed (DB change is committed and backed up)")
        return 0
    res = subprocess.run([sys.executable, script],
                         cwd=repo_root, capture_output=True,
                         text=True)
    sys.stdout.write(res.stdout[-3000:])
    if res.returncode != 0:
        sys.stderr.write(res.stderr[-3000:])
        print("EXPORT FAILED (exit %d); DB change is committed "
              "and backed up at %s" % (res.returncode, backup_path))
        return 1
    print("export refreshed: %s" % script)
    return 0


if __name__ == "__main__":
    sys.exit(main())
