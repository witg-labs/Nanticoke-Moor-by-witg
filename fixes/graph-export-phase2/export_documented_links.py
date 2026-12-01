#!/usr/bin/env python3
"""Phase 2: documented-links graph export.

Reads the preservation database read-only and emits:
  - documented-links.json   (nodes + classified edges, full row detail)
  - documented-links.graphml (same graph, scalar attributes, for Gephi/Cytoscape)
  - a register JSON reconciling every relationship row and pair

Classification precedence (approved 2026-11-30, sized by the Stage 1B audit):
  1. cross_dataset_match            -> excluded (never an edge)
  2. 'gedcom' in evidence_text      -> asserted
  3. inferred_nlp or no evidence    -> asserted
  4. census certainty               -> documented (basis census_certainty)
  5. 4-digit year in evidence_text  -> documented (basis record_text_year)
  6. record keyword in evidence     -> documented (basis record_text_keyword)
  7. otherwise                      -> compiled  (basis compiled_statement)

Gates: any mismatch against the armed spec aborts before anything is written.
The database is opened with a read-only URI and is never written to.
"""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime, timezone
from xml.sax.saxutils import escape as xml_escape

YEAR_RE = re.compile(r"\b(1[6-9]\d\d|20\d\d)\b")
KW_RE = re.compile(
    r"\b(census|certificate|deed|probate|obituary|bible|register|church|court|will)\b",
    re.IGNORECASE,
)
RANK = {"documented": 0, "compiled": 1, "asserted": 2,
        "excluded_cross_dataset_match": 3}
CLASSES = ("documented", "compiled", "asserted", "excluded_cross_dataset_match")


def classify(typ, cert, ev):
    """Return (class, basis) for one relationship row. Mirrors the Stage 1B audit."""
    if typ == "cross_dataset_match":
        return "excluded_cross_dataset_match", "cross_dataset_match"
    text = ev or ""
    low = text.lower()
    if "gedcom" in low:
        return "asserted", "gedcom_text"
    if cert == "inferred_nlp":
        return "asserted", "inferred_nlp"
    if text.strip() == "":
        return "asserted", "no_evidence_text"
    if cert in ("census_confirmed", "census_and_research"):
        return "documented", "census_certainty"
    if YEAR_RE.search(text):
        return "documented", "record_text_year"
    if KW_RE.search(text):
        return "documented", "record_text_keyword"
    return "compiled", "compiled_statement"


def abort(msg):
    print("ABORT: %s" % msg)
    print("Nothing was written.")
    sys.exit(1)


def count_paths(adj, start, goal, max_len=4, cap=100000):
    """Count distinct simple paths start->goal of length <= max_len (undirected)."""
    count = 0
    stack = [(start, [start])]
    while stack:
        node, path = stack.pop()
        if node == goal and len(path) > 1:
            count += 1
            if count >= cap:
                return count
            continue
        if len(path) <= max_len:
            for nb in adj[node]:
                if nb not in path:
                    stack.append((nb, path + [nb]))
    return count


def build_graphml(nodes, edges):
    lines = []
    lines.append('<?xml version="1.0" encoding="UTF-8"?>')
    lines.append('<graphml xmlns="http://graphml.graphdrawing.org/xmlns" '
                 'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
                 'xsi:schemaLocation="http://graphml.graphdrawing.org/xmlns '
                 'http://graphml.graphdrawing.org/xmlns/1.0/graphml.xsd">')
    lines.append('<key id="n_name" for="node" attr.name="name" attr.type="string"/>')
    lines.append('<key id="n_facts" for="node" attr.name="fact_count" attr.type="int"/>')
    lines.append('<key id="n_citations" for="node" attr.name="citation_count" attr.type="int"/>')
    lines.append('<key id="n_personas" for="node" attr.name="persona_count" attr.type="int"/>')
    lines.append('<key id="e_class" for="edge" attr.name="evidence_class" attr.type="string"/>')
    lines.append('<key id="e_types" for="edge" attr.name="relationship_types" attr.type="string"/>')
    lines.append('<key id="e_shared" for="edge" attr.name="shared_source_count" attr.type="int"/>')
    lines.append('<key id="e_rows" for="edge" attr.name="row_count" attr.type="int"/>')
    lines.append('<graph id="tidewater-kinship" edgedefault="undirected">')
    for n in nodes:
        lines.append('<node id="n%d">' % n["id"])
        lines.append('<data key="n_name">%s</data>' % xml_escape(n["name"]))
        lines.append('<data key="n_facts">%d</data>' % n["fact_count"])
        lines.append('<data key="n_citations">%d</data>' % n["citation_count"])
        lines.append('<data key="n_personas">%d</data>' % n["persona_count"])
        lines.append('</node>')
    for i, e in enumerate(edges):
        lines.append('<edge id="e%d" source="n%d" target="n%d">'
                     % (i, e["source"], e["target"]))
        lines.append('<data key="e_class">%s</data>' % xml_escape(e["class"]))
        lines.append('<data key="e_types">%s</data>'
                     % xml_escape(",".join(e["relationship_types"])))
        lines.append('<data key="e_shared">%d</data>' % e["shared_source_count"])
        lines.append('<data key="e_rows">%d</data>' % len(e["rows"]))
        lines.append('</edge>')
    lines.append('</graph>')
    lines.append('</graphml>')
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    here = os.path.dirname(os.path.abspath(__file__))
    repo_default = os.path.abspath(os.path.join(here, "..", ".."))
    ap.add_argument("--db", default=os.path.join(
        repo_default, "preservation_output", "genealogy_preservation.db"))
    ap.add_argument("--spec", default=os.path.join(here, "graph_export_spec.json"))
    ap.add_argument("--out-dir", default=os.path.join(
        repo_default, "frontend", "public", "api"))
    ap.add_argument("--register", default=os.path.join(
        here, "graph_export_register.json"))
    args = ap.parse_args()

    with open(args.spec, encoding="utf-8") as fh:
        spec = json.load(fh)

    con = sqlite3.connect("file:%s?mode=ro" % args.db, uri=True)
    cur = con.cursor()

    def q1(sql, a=()):
        return cur.execute(sql, a).fetchone()[0]

    def qall(sql, a=()):
        return cur.execute(sql, a).fetchall()

    # Gate 1: baseline
    baseline = {
        "persons": q1("SELECT COUNT(*) FROM persons"),
        "relationships": q1("SELECT COUNT(*) FROM relationships"),
        "personas": q1("SELECT COUNT(*) FROM personas"),
        "person_persona_links": q1("SELECT COUNT(*) FROM person_persona_links"),
    }
    if baseline != spec["baseline"]:
        abort("baseline mismatch: got %s, spec %s" % (baseline, spec["baseline"]))
    print("baseline OK: %s" % baseline)

    names = dict(qall("SELECT person_id, name FROM persons"))
    rows = qall("SELECT id, person_a_id, person_b_id, relationship_type, "
                "certainty, evidence_text FROM relationships ORDER BY id")

    # Classify every row
    row_info = {}
    row_class_counts = defaultdict(int)
    null_ids = []
    for rid, a, b, typ, cert, ev in rows:
        cls, basis = classify(typ, cert, ev)
        row_info[rid] = {"id": rid, "a": a, "b": b, "type": typ,
                         "certainty": cert, "class": cls, "basis": basis,
                         "evidence_text": ev}
        row_class_counts[cls] += 1
        if ev is None:
            null_ids.append(rid)

    # Gate 2: row class counts
    if dict(row_class_counts) != spec["row_classes"]:
        abort("row class counts mismatch: got %s, spec %s"
              % (dict(row_class_counts), spec["row_classes"]))
    print("row classes OK: %s" % dict(row_class_counts))

    # Gate 3: the NULL-evidence rows are exactly the armed ids
    if sorted(null_ids) != spec["null_evidence_row_ids"]:
        abort("NULL-evidence row ids mismatch: got %s, spec %s"
              % (sorted(null_ids), spec["null_evidence_row_ids"]))
    print("NULL-evidence rows OK: %s" % sorted(null_ids))

    # Node metrics
    fact_counts = dict(qall("SELECT person_id, COUNT(*) FROM facts GROUP BY person_id"))
    citation_counts = dict(qall(
        "SELECT f.person_id, COUNT(c.citation_id) FROM facts f "
        "LEFT JOIN citations c ON c.fact_id = f.fact_id GROUP BY f.person_id"))
    persona_counts = dict(qall(
        "SELECT person_id, COUNT(*) FROM person_persona_links "
        "WHERE status = 'accepted' GROUP BY person_id"))
    persona_sources = defaultdict(set)
    for pid, sid in qall(
            "SELECT l.person_id, p.source_id FROM person_persona_links l "
            "JOIN personas p ON p.persona_id = l.persona_id "
            "WHERE l.status = 'accepted' AND p.source_id IS NOT NULL"):
        persona_sources[pid].add(sid)

    # Pairs
    pair_rows = defaultdict(list)
    for info in row_info.values():
        pair = (min(info["a"], info["b"]), max(info["a"], info["b"]))
        pair_rows[pair].append(info)
    persons_in_any_pair = set()
    for a, b in pair_rows:
        persons_in_any_pair.add(a)
        persons_in_any_pair.add(b)

    pair_strongest = defaultdict(int)
    family_pairs = {}
    excluded_only_pairs = 0
    spanning_pairs = 0
    for pair, infos in pair_rows.items():
        classes = {i["class"] for i in infos}
        strongest = min(classes, key=lambda c: RANK[c])
        pair_strongest[strongest] += 1
        if len(classes) > 1:
            spanning_pairs += 1
        if strongest == "excluded_cross_dataset_match":
            excluded_only_pairs += 1
        else:
            family_pairs[pair] = (strongest, infos)

    # Gate 4: pair reconciliation
    if dict(pair_strongest) != spec["pair_strongest"]:
        abort("pair strongest-class counts mismatch: got %s, spec %s"
              % (dict(pair_strongest), spec["pair_strongest"]))
    if len(pair_rows) != spec["total_pairs"]:
        abort("total pairs mismatch: got %d, spec %d"
              % (len(pair_rows), spec["total_pairs"]))
    if len(family_pairs) != spec["family_edges"]:
        abort("family edges mismatch: got %d, spec %d"
              % (len(family_pairs), spec["family_edges"]))
    if len(persons_in_any_pair) != spec["persons_in_any_pair"]:
        abort("persons in any pair mismatch: got %d, spec %d"
              % (len(persons_in_any_pair), spec["persons_in_any_pair"]))
    print("pairs OK: %d total, %d family edges, %d excluded-only"
          % (len(pair_rows), len(family_pairs), excluded_only_pairs))

    # Build edges
    edges = []
    node_ids = set()
    pc_conflicts = 0
    for (a, b) in sorted(family_pairs):
        strongest, infos = family_pairs[(a, b)]
        fam_infos = [i for i in infos
                     if i["class"] != "excluded_cross_dataset_match"]
        fam_infos.sort(key=lambda i: i["id"])
        types = sorted({i["type"] for i in fam_infos})
        claims = set()
        for i in fam_infos:
            if i["type"] == "child_of":
                claims.add((i["b"], i["a"]))  # (parent, child)
            elif i["type"] == "parent_of":
                claims.add((i["a"], i["b"]))
        parent_child = None
        if len(claims) == 1:
            p, c = next(iter(claims))
            parent_child = {"parent": p, "child": c}
        elif len(claims) > 1:
            pc_conflicts += 1
        shared = sorted(persona_sources.get(a, set())
                        & persona_sources.get(b, set()))
        edges.append({
            "source": a,
            "target": b,
            "class": strongest,
            "classes_present": sorted(
                {i["class"] for i in fam_infos}, key=lambda c: RANK[c]),
            "relationship_types": types,
            "parent_child": parent_child,
            "spouse": any(t in ("spouse", "spouse_of") for t in types),
            "shared_source_count": len(shared),
            "shared_source_ids": shared,
            "rows": [{"id": i["id"], "type": i["type"],
                      "certainty": i["certainty"], "class": i["class"],
                      "basis": i["basis"], "evidence_text": i["evidence_text"]}
                     for i in fam_infos],
        })
        node_ids.add(a)
        node_ids.add(b)

    nodes = [{"id": pid, "name": names.get(pid),
              "fact_count": fact_counts.get(pid, 0),
              "citation_count": citation_counts.get(pid, 0),
              "persona_count": persona_counts.get(pid, 0)}
             for pid in sorted(node_ids)]

    # Spot-checks: documented-graph path counts (report-only)
    doc_adj = defaultdict(set)
    for (a, b), (strongest, _infos) in family_pairs.items():
        if strongest == "documented":
            doc_adj[a].add(b)
            doc_adj[b].add(a)
    spot = []
    for a, b in spec["spot_check_pairs"]:
        spot.append({"pair": [a, b],
                     "names": [names.get(a), names.get(b)],
                     "documented_paths_len_le_4": count_paths(doc_adj, a, b)})
        print("spot-check %s <-> %s: %d documented paths (len<=4)"
              % (names.get(a), names.get(b), spot[-1]["documented_paths_len_le_4"]))

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    doc = {
        "generated_at": generated_at,
        "generator": "graph-export-phase2 (fixes/graph-export-phase2/export_documented_links.py)",
        "classification_note": (
            "Evidence-text classification, not a per-link proof audit. "
            "documented = census-linked or record-quoting text; compiled = a "
            "one-line assertion from a compiled source page (secondary, never "
            "the terminal citation); asserted = tree/GEDCOM layer or no "
            "evidence text. shared_source_count counts sources attesting both "
            "endpoints through accepted persona links; it is not a citation "
            "count for the edge (citations attach to facts, not relationships)."),
        "counts": {
            "nodes": len(nodes),
            "edges": len(edges),
            "edges_by_class": {c: pair_strongest[c] for c in
                               ("documented", "compiled", "asserted")},
        },
        "nodes": nodes,
        "edges": edges,
    }
    json_text = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
    graphml_text = build_graphml(nodes, edges)

    os.makedirs(args.out_dir, exist_ok=True)
    json_path = os.path.join(args.out_dir, "documented-links.json")
    graphml_path = os.path.join(args.out_dir, "documented-links.graphml")
    with open(json_path, "w", encoding="utf-8") as fh:
        fh.write(json_text)
    with open(graphml_path, "w", encoding="utf-8") as fh:
        fh.write(graphml_text)

    register = {
        "package": "graph-export-phase2",
        "generated_at": generated_at,
        "baseline": baseline,
        "row_classes": dict(row_class_counts),
        "rows_total": len(rows),
        "excluded_cross_dataset_rows": row_class_counts["excluded_cross_dataset_match"],
        "family_rows_on_edges": sum(len(e["rows"]) for e in edges),
        "pair_strongest": dict(pair_strongest),
        "pairs_total": len(pair_rows),
        "pairs_spanning_classes": spanning_pairs,
        "excluded_only_pairs": excluded_only_pairs,
        "family_edges": len(edges),
        "persons_in_any_pair": len(persons_in_any_pair),
        "nodes_exported": len(nodes),
        "parent_child_direction_conflicts": pc_conflicts,
        "null_evidence_rows": [
            {"id": rid, "type": row_info[rid]["type"],
             "a": row_info[rid]["a"], "a_name": names.get(row_info[rid]["a"]),
             "b": row_info[rid]["b"], "b_name": names.get(row_info[rid]["b"])}
            for rid in sorted(null_ids)],
        "spot_checks": spot,
        "outputs": {
            "documented-links.json": {
                "bytes": len(json_text.encode("utf-8")),
                "sha256": hashlib.sha256(json_text.encode("utf-8")).hexdigest(),
            },
            "documented-links.graphml": {
                "bytes": len(graphml_text.encode("utf-8")),
                "sha256": hashlib.sha256(graphml_text.encode("utf-8")).hexdigest(),
            },
        },
        "gates_passed": True,
    }
    with open(args.register, "w", encoding="utf-8") as fh:
        json.dump(register, fh, ensure_ascii=False, indent=1)
        fh.write("\n")

    con.close()
    print("edges written: %d (nodes %d)" % (len(edges), len(nodes)))
    print("wrote %s" % json_path)
    print("wrote %s" % graphml_path)
    print("wrote %s" % args.register)
    print("EXPORT COMPLETE")


if __name__ == "__main__":
    main()
