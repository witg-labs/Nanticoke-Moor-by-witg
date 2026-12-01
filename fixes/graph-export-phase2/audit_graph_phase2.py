import json
import os
import re
import sqlite3
from collections import defaultdict

DB = "preservation_output/genealogy_preservation.db"
GRAPH_JSON = "frontend/public/api/graph.json"
EXPECTED = {
    "persons": 3830,
    "facts": 25942,
    "citations": 35542,
    "relationships": 3943,
    "sources": 2714,
    "person_photos": 3214,
    "personas": 23458,
    "person_persona_links": 23458,
}

con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
cur = con.cursor()

def q1(sql, args=()):
    return cur.execute(sql, args).fetchone()[0]

def qall(sql, args=()):
    return cur.execute(sql, args).fetchall()

print("== SECTION 0: BASELINE COUNTS ==")
ok = True
for table, want in EXPECTED.items():
    got = q1("SELECT COUNT(*) FROM %s" % table)
    flag = "OK" if got == want else "MISMATCH"
    if got != want:
        ok = False
    print("%s: got %d, expected %d [%s]" % (table, got, want, flag))
if not ok:
    print("BASELINE MISMATCH: stop here and report.")
    raise SystemExit(0)

print()
print("== SECTION 1: RELATIONSHIPS BY TYPE ==")
for t, n in qall("SELECT relationship_type, COUNT(*) FROM relationships GROUP BY relationship_type ORDER BY COUNT(*) DESC"):
    print("%s: %d" % (t, n))

print()
print("== SECTION 2: RELATIONSHIPS BY CERTAINTY ==")
for c, n in qall("SELECT certainty, COUNT(*) FROM relationships GROUP BY certainty ORDER BY COUNT(*) DESC"):
    print("%r: %d" % (c, n))

print()
print("== SECTION 3: TYPE x CERTAINTY ==")
for t, c, n in qall("SELECT relationship_type, certainty, COUNT(*) FROM relationships GROUP BY relationship_type, certainty ORDER BY relationship_type, COUNT(*) DESC"):
    print("%s | %r: %d" % (t, c, n))

print()
print("== SECTION 4: EVIDENCE_TEXT SHAPE ==")
total = q1("SELECT COUNT(*) FROM relationships")
null_n = q1("SELECT COUNT(*) FROM relationships WHERE evidence_text IS NULL")
empty_n = q1("SELECT COUNT(*) FROM relationships WHERE evidence_text IS NOT NULL AND TRIM(evidence_text) = ''")
nonempty = total - null_n - empty_n
print("total: %d" % total)
print("evidence_text NULL: %d" % null_n)
print("evidence_text empty/whitespace: %d" % empty_n)
print("evidence_text non-empty: %d" % nonempty)
short_n = q1("SELECT COUNT(*) FROM relationships WHERE evidence_text IS NOT NULL AND LENGTH(TRIM(evidence_text)) BETWEEN 1 AND 39")
mid_n = q1("SELECT COUNT(*) FROM relationships WHERE evidence_text IS NOT NULL AND LENGTH(TRIM(evidence_text)) BETWEEN 40 AND 200")
long_n = q1("SELECT COUNT(*) FROM relationships WHERE evidence_text IS NOT NULL AND LENGTH(TRIM(evidence_text)) > 200")
print("non-empty length 1-39: %d" % short_n)
print("non-empty length 40-200: %d" % mid_n)
print("non-empty length >200: %d" % long_n)

print()
print("== SECTION 5: CERTAINTY x EVIDENCE OVERLAP ==")
for c, has_ev, n in qall("SELECT certainty, (evidence_text IS NOT NULL AND TRIM(evidence_text) != ''), COUNT(*) FROM relationships GROUP BY certainty, 2 ORDER BY certainty, 2"):
    print("certainty=%r, has_evidence_text=%s: %d" % (c, bool(has_ev), n))

print()
print("== SECTION 6: EVIDENCE_TEXT CONTENT PROFILE (non-empty only) ==")
texts = [r[0] for r in qall("SELECT evidence_text FROM relationships WHERE evidence_text IS NOT NULL AND TRIM(evidence_text) != ''")]
year_re = re.compile(r"\b(1[6-9]\d\d|20\d\d)\b")
print("contains a 4-digit year: %d" % sum(1 for t in texts if year_re.search(t)))
for kw in ["census", "certificate", "gedcom", "mitsawokett", "will", "deed", "obituary", "draft", "numident", "ssdi", "marriage", "birth", "death", "probate", "source"]:
    print("contains '%s': %d" % (kw, sum(1 for t in texts if kw in t.lower())))

print()
print("== SECTION 7: SAMPLE EVIDENCE_TEXT (verbatim, max 280 chars each) ==")
for rid, t, ty, c in qall("SELECT id, evidence_text, relationship_type, certainty FROM relationships WHERE evidence_text IS NOT NULL AND TRIM(evidence_text) != '' ORDER BY id LIMIT 12"):
    print("[%d | %s | %r] %s" % (rid, ty, c, t[:280].replace("\n", " ")))

print()
print("== SECTION 8: PAIR DUPLICATION ==")
rows = qall("SELECT person_a_id, person_b_id, relationship_type FROM relationships")
pair_rows = defaultdict(int)
for a, b, _t in rows:
    pair_rows[(min(a, b), max(a, b))] += 1
multi = {p: n for p, n in pair_rows.items() if n > 1}
print("relationship rows: %d" % len(rows))
print("unique unordered pairs: %d" % len(pair_rows))
print("pairs with >1 row: %d" % len(multi))
names = dict(qall("SELECT person_id, name FROM persons"))
for p, n in sorted(multi.items(), key=lambda kv: -kv[1])[:10]:
    print("pair %s (%s) / %s (%s): %d rows" % (p[0], names.get(p[0]), p[1], names.get(p[1]), n))

print()
print("== SECTION 9: GRAPH SHAPE (undirected, unique pairs) ==")
adj = defaultdict(set)
for (a, b) in pair_rows:
    if a != b:
        adj[a].add(b)
        adj[b].add(a)
in_graph = len(adj)
print("persons appearing in >=1 relationship pair: %d" % in_graph)
print("persons with no relationships: %d" % (EXPECTED["persons"] - in_graph))
seen = set()
comps = 0
largest = 0
for start in adj:
    if start in seen:
        continue
    comps += 1
    stack = [start]
    seen.add(start)
    size = 0
    while stack:
        node = stack.pop()
        size += 1
        for nb in adj[node]:
            if nb not in seen:
                seen.add(nb)
                stack.append(nb)
    largest = max(largest, size)
print("connected components: %d" % comps)
print("largest component size: %d" % largest)

print()
print("== SECTION 10: MULTI-PATH PAIRS (simple paths, length <= 4) ==")
print("(counts are directed: each undirected path is counted once from each end)")
pair_paths = defaultdict(int)
total_paths = 0
cap_hit = False
for src in sorted(adj):
    stack = [(src, [src])]
    while stack:
        node, path = stack.pop()
        if len(path) > 1:
            pair = (min(src, path[-1]), max(src, path[-1]))
            pair_paths[pair] += 1
            total_paths += 1
            if total_paths > 3000000:
                cap_hit = True
                break
        if len(path) <= 4:
            for nb in adj[node]:
                if nb not in path:
                    stack.append((nb, path + [nb]))
    if cap_hit:
        break
print("path enumeration cap hit: %s (total counted: %d)" % (cap_hit, total_paths))
multi_path = [(p, n) for p, n in pair_paths.items() if n >= 4]
multi_path.sort(key=lambda kv: -kv[1])
print("pairs with >=2 distinct undirected paths of length <=4: %d" % len(multi_path))
for (a, b), n in multi_path[:15]:
    print("%s (%d) <-> %s (%d): %d directed paths" % (names.get(a), a, names.get(b), b, n))

print()
print("== SECTION 11: PERSONA LAYER TIE-IN ==")
accepted_persons = set(r[0] for r in qall("SELECT DISTINCT person_id FROM person_persona_links WHERE status = 'accepted'"))
both = sum(1 for a, b, _t in rows if a in accepted_persons and b in accepted_persons)
one = sum(1 for a, b, _t in rows if (a in accepted_persons) != (b in accepted_persons))
neither = len(rows) - both - one
print("persons with >=1 accepted persona link: %d" % len(accepted_persons))
print("relationship rows with both endpoints accepted-linked: %d" % both)
print("rows with exactly one endpoint accepted-linked: %d" % one)
print("rows with neither endpoint accepted-linked: %d" % neither)

print()
print("== SECTION 12: CANDIDATE 'DOCUMENTED' DEFINITIONS ==")
d1 = q1("SELECT COUNT(*) FROM relationships WHERE evidence_text IS NOT NULL AND TRIM(evidence_text) != ''")
d2 = q1("SELECT COUNT(*) FROM relationships WHERE certainty = 'confirmed'")
d3 = q1("SELECT COUNT(*) FROM relationships WHERE certainty = 'confirmed' AND evidence_text IS NOT NULL AND TRIM(evidence_text) != ''")
d4 = q1("SELECT COUNT(*) FROM relationships WHERE certainty = 'confirmed' AND evidence_text IS NOT NULL AND TRIM(evidence_text) != '' AND relationship_type != 'cross_dataset_match'")
print("D1 evidence_text non-empty: %d edges (asserted-only set: %d)" % (d1, total - d1))
print("D2 certainty='confirmed': %d edges (asserted-only set: %d)" % (d2, total - d2))
print("D3 D1 AND D2: %d edges (asserted-only set: %d)" % (d3, total - d3))
print("D4 D3 excluding cross_dataset_match: %d edges (asserted-only set: %d)" % (d4, total - d4))

print()
print("== SECTION 13: CURRENT graph.json EXPORT ==")
if os.path.exists(GRAPH_JSON):
    with open(GRAPH_JSON, encoding="utf-8") as fh:
        g = json.load(fh)
    print("file size bytes: %d" % os.path.getsize(GRAPH_JSON))
    print("top-level keys: %s" % sorted(g.keys()))
    for key in sorted(g.keys()):
        val = g[key]
        if isinstance(val, list):
            print("key '%s': list of %d" % (key, len(val)))
            if val:
                print("first element: %s" % json.dumps(val[0])[:600])
        else:
            print("key '%s': %s" % (key, json.dumps(val)[:200]))
    link_keys = set()
    for key in ("links", "edges"):
        if isinstance(g.get(key), list):
            for item in g[key][:500]:
                if isinstance(item, dict):
                    link_keys.update(item.keys())
    print("link/edge object keys seen (first 500): %s" % sorted(link_keys))
else:
    print("graph.json not found at %s" % GRAPH_JSON)

con.close()
print()
print("AUDIT COMPLETE")
