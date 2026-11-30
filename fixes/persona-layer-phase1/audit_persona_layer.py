#!/usr/bin/env python3
"""Phase 1 persona layer audit (Family Archive). READ-ONLY.

Dumps everything the persona-layer design and package need:

  - live counts for all six core tables
  - citation cluster analysis: a cluster is one (person, source)
    pair joined through citations -> facts -> person, the proposed
    backfill unit for one persona (one mention of a person in one
    source). Reports cluster count, citations covered, the size
    distributions (citations per cluster, facts per cluster),
    persons and sources involved, and how many clusters include a
    Name fact (the backfill's name_as_recorded source)
  - multi-source facts: concluded facts cited by more than one
    distinct source (each such fact will be claimed by more than
    one backfill persona; the links, not the facts, carry that)
  - null evidence_text share, overall and for the top sources
  - top 15 sources by citation count, with dataset
  - a 25-profile before/after fingerprint sample: six conflation
    alumni (439, 3591, 8158, 10097, 10098, 12019) plus evenly
    spaced person ids. The fingerprint is sha256 over the
    profile's fact rows, citation rows and touching relationship
    rows, all columns, sorted. The Phase 1 apply re-computes the
    same fingerprints after the backfill and requires them
    identical: the gate that proves zero concluded-fact changes.

Usage:
    python3 audit_persona_layer.py [path-to-db]
"""

import hashlib
import json
import os
import sqlite3
import sys
from collections import Counter, defaultdict

DEFAULT_DB = (
    "/home/jequan/Desktop/Antigravity Projects/"
    "tidewater-archiver/preservation_output/"
    "genealogy_preservation.db"
)
ALUMNI = [439, 3591, 8158, 10097, 10098, 12019]
SAMPLE_N = 25


def fingerprint(cur, person_id):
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
    return {"person_id": person_id, "facts": len(facts),
            "citations": len(cits), "relationships": len(rels),
            "sha256": h.hexdigest()}


def main():
    db_path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DB
    if not os.path.exists(db_path):
        print("DB not found: %s" % db_path)
        return 1
    conn = sqlite3.connect("file:%s?mode=ro" % db_path, uri=True)
    cur = conn.cursor()
    print("DB: %s" % db_path)

    counts = {}
    for table in ("persons", "facts", "citations", "relationships",
                  "sources", "person_photos"):
        cur.execute("SELECT COUNT(*) FROM %s" % table)
        counts[table] = cur.fetchone()[0]
        print("COUNT %s = %d" % (table, counts[table]))
    print("-" * 70)

    cur.execute(
        "SELECT f.person_id, c.source_id, c.citation_id, c.fact_id "
        "FROM citations c JOIN facts f ON f.fact_id = c.fact_id")
    rows = cur.fetchall()
    clusters = defaultdict(list)
    for person_id, source_id, citation_id, fact_id in rows:
        clusters[(person_id, source_id)].append((citation_id, fact_id))
    print("CITATION CLUSTERS (person, source): %d" % len(clusters))
    print("Citations covered by clusters: %d of %d"
          % (len(rows), counts["citations"]))
    cit_sizes = Counter(len(v) for v in clusters.values())
    fact_sizes = Counter(len({fid for _, fid in v})
                         for v in clusters.values())

    def dist(counter):
        buckets = Counter()
        for size, n in counter.items():
            if size == 1:
                buckets["1"] += n
            elif size <= 5:
                buckets["2-5"] += n
            elif size <= 20:
                buckets["6-20"] += n
            else:
                buckets["21+"] += n
        return dict(sorted(buckets.items()))
    print("Citations per cluster:", dist(cit_sizes))
    print("Facts per cluster:", dist(fact_sizes))
    print("Persons with at least one cluster: %d"
          % len({p for p, _ in clusters}))
    print("Sources appearing in clusters: %d"
          % len({s for _, s in clusters}))

    cur.execute("SELECT fact_id, fact_type FROM facts")
    fact_types = dict(cur.fetchall())
    name_clusters = sum(
        1 for v in clusters.values()
        if any(fact_types.get(fid) == "Name" for _, fid in v))
    print("Clusters whose facts include a Name fact: %d of %d"
          % (name_clusters, len(clusters)))

    fact_sources = defaultdict(set)
    for _, source_id, _, fact_id in rows:
        fact_sources[fact_id].add(source_id)
    multi = sum(1 for s in fact_sources.values() if len(s) > 1)
    print("Facts cited by more than one distinct source: %d of %d"
          % (multi, len(fact_sources)))
    print("-" * 70)

    cur.execute("SELECT COUNT(*) FROM citations "
                "WHERE evidence_text IS NULL")
    print("Citations with NULL evidence_text: %d of %d"
          % (cur.fetchone()[0], counts["citations"]))
    cur.execute(
        "SELECT c.source_id, s.title, s.dataset, COUNT(*) AS n, "
        "SUM(c.evidence_text IS NULL) AS nulls FROM citations c "
        "LEFT JOIN sources s ON s.source_id = c.source_id "
        "GROUP BY c.source_id ORDER BY n DESC LIMIT 15")
    print("TOP 15 SOURCES BY CITATION COUNT:")
    for source_id, title, dataset, n, nulls in cur.fetchall():
        print("  source %s: %d citations (%d null text) dataset=%r "
              "title=%r" % (source_id, n, nulls, dataset, title))
    print("-" * 70)

    cur.execute("SELECT person_id FROM persons ORDER BY person_id")
    all_ids = [r[0] for r in cur.fetchall()]
    sample = list(ALUMNI)
    step = max(1, len(all_ids) // (SAMPLE_N - len(ALUMNI) + 1))
    for pid in all_ids[::step]:
        if len(sample) >= SAMPLE_N:
            break
        if pid not in sample:
            sample.append(pid)
    sample = sample[:SAMPLE_N]
    print("FINGERPRINT SAMPLE (%d profiles):" % len(sample))
    for pid in sample:
        print("  " + json.dumps(fingerprint(cur, pid)))
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
