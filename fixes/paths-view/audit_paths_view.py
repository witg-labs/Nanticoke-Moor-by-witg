import json, os, subprocess, sys, time
from collections import defaultdict
from statistics import median

LINKS = "frontend/public/api/documented-links.json"
STATS = "frontend/public/api/stats.json"
SUMMARY = "frontend/public/api/persons_summary.json"
CAP = 10000

def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)

print("== SECTION 0: GATES AND SCHEMA ==", flush=True)
doc = load(LINKS)
stats = load(STATS)
counts = doc.get("counts", {})
byc = counts.get("edges_by_class", {})
state = {"ok": True}
def gate(label, got, exp):
    good = got == exp
    state["ok"] = state["ok"] and good
    print(label + ": got " + str(got) + ", expected " + str(exp) + " [" + ("OK" if good else "MISMATCH") + "]", flush=True)
gate("links nodes", counts.get("nodes"), 1824)
gate("links edges", counts.get("edges"), 2529)
gate("edges documented", byc.get("documented"), 528)
gate("edges compiled", byc.get("compiled"), 532)
gate("edges asserted", byc.get("asserted"), 1469)
gate("stats persons", stats.get("persons"), 3830)
gate("stats relationships", stats.get("relationships"), 3943)
if not state["ok"]:
    print("GATE FAILURE: shipped export does not match the Phase 2 register. Stop.", flush=True)
    sys.exit(1)
nodes = doc["nodes"]
edges = doc["edges"]
names = {}
for n in nodes:
    names[n["id"]] = n["name"]
print("node keys: " + ", ".join(sorted(nodes[0].keys())), flush=True)
e0 = edges[0]
print("edge keys: " + ", ".join(sorted(e0.keys())), flush=True)
EP = None
for cand in [("a", "b"), ("from", "to"), ("source", "target"), ("person_a_id", "person_b_id"), ("x", "y")]:
    if cand[0] in e0 and cand[1] in e0:
        EP = cand
        break
CLASSKEY = None
for cand in ["class", "strongest_class", "edge_class", "classification"]:
    if cand in e0:
        CLASSKEY = cand
        break
print("endpoint keys: " + str(EP) + " | class key: " + str(CLASSKEY), flush=True)
if EP is None or CLASSKEY is None:
    print("SCHEMA DISCOVERY FAILED. One full edge follows; stop after printing.", flush=True)
    print(json.dumps(e0)[:1200], flush=True)
    sys.exit(1)
sample_doc = None
for e in edges:
    if e[CLASSKEY] == "documented":
        sample_doc = e
        break
print("one documented edge, verbatim (first 1200 chars):", flush=True)
print(json.dumps(sample_doc)[:1200], flush=True)
pairmap = {}
for e in edges:
    a = e[EP[0]]
    b = e[EP[1]]
    pairmap[(min(a, b), max(a, b))] = e

def build(classes):
    adj = defaultdict(set)
    used = 0
    for e in edges:
        if e[CLASSKEY] in classes:
            a = e[EP[0]]
            b = e[EP[1]]
            adj[a].add(b)
            adj[b].add(a)
            used += 1
    return adj, used

def components(adj):
    seen = set()
    comps = []
    for start in adj:
        if start in seen:
            continue
        comp = []
        stack = [start]
        seen.add(start)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for nb in adj[cur]:
                if nb not in seen:
                    seen.add(nb)
                    stack.append(nb)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    return comps

def count_paths(adj, src, dst, maxlen, cap):
    if src == dst:
        return 0
    total = 0
    stack = [(src, frozenset([src]), 0)]
    while stack:
        node, seen, depth = stack.pop()
        if depth >= maxlen:
            continue
        for nb in adj.get(node, ()):
            if nb == dst:
                total += 1
                if total >= cap:
                    return total
            elif nb not in seen:
                stack.append((nb, seen | {nb}, depth + 1))
    return total

def all_pairs(adj, comps, maxlen, cap):
    results = []
    for comp in comps:
        L = len(comp)
        for i in range(L):
            for j in range(i + 1, L):
                c = count_paths(adj, comp[i], comp[j], maxlen, cap)
                results.append((comp[i], comp[j], c))
    return results

def report_paths(label, results, elapsed):
    buckets = {"0": 0, "1": 0, "2-5": 0, "6-25": 0, "26-100": 0, "101-1000": 0, ">1000": 0}
    mx = 0
    for (_, _, c) in results:
        if c > mx:
            mx = c
        if c == 0:
            buckets["0"] += 1
        elif c == 1:
            buckets["1"] += 1
        elif c <= 5:
            buckets["2-5"] += 1
        elif c <= 25:
            buckets["6-25"] += 1
        elif c <= 100:
            buckets["26-100"] += 1
        elif c <= 1000:
            buckets["101-1000"] += 1
        else:
            buckets[">1000"] += 1
    withpath = sum(1 for (_, _, c) in results if c >= 1)
    print(label + ": pairs evaluated " + str(len(results)) + ", pairs with >=1 path " + str(withpath) + ", max paths " + str(mx) + ", elapsed " + str(round(elapsed, 1)) + "s", flush=True)
    print(label + " buckets: " + json.dumps(buckets), flush=True)
    top = sorted(results, key=lambda r: r[2], reverse=True)[:5]
    for (a, b, c) in top:
        print(label + " top: " + str(a) + " " + str(names.get(a)) + " <-> " + str(b) + " " + str(names.get(b)) + ": " + str(c) + " paths", flush=True)
    return [(a, b) for (a, b, _) in top]

print("== SECTION 1: DOCUMENTED SUBGRAPH SHAPE ==", flush=True)
adjD, usedD = build({"documented"})
print("documented edges: " + str(usedD) + " | persons with >=1 documented edge: " + str(len(adjD)), flush=True)
comps = components(adjD)
print("components: " + str(len(comps)) + " | sizes top 5: " + str([len(c) for c in comps[:5]]), flush=True)
degs = sorted(len(v) for v in adjD.values())
print("degree min " + str(degs[0]) + " median " + str(median(degs)) + " max " + str(degs[-1]), flush=True)
hubs = sorted(adjD.items(), key=lambda kv: len(kv[1]), reverse=True)[:10]
for (pid, nbrs) in hubs:
    print("hub: " + str(pid) + " " + str(names.get(pid)) + " degree " + str(len(nbrs)), flush=True)

print("== SECTION 2: ALL-PAIRS DOCUMENTED PATHS, DEPTH <=4 ==", flush=True)
t0 = time.time()
res4 = all_pairs(adjD, comps, 4, CAP)
top_pairs = report_paths("depth4", res4, time.time() - t0)

print("== SECTION 3: ALL-PAIRS DOCUMENTED PATHS, DEPTH <=6 ==", flush=True)
t0 = time.time()
res6 = all_pairs(adjD, comps, 6, CAP)
report_paths("depth6", res6, time.time() - t0)

print("== SECTION 4: SPOT PAIRS ==", flush=True)
spots = [(9964, 10725), (5921, 11872), (8679, 8837)]
for (a, b) in spots:
    e = pairmap.get((min(a, b), max(a, b)))
    cls = e[CLASSKEY] if e else "no direct edge"
    c4 = count_paths(adjD, a, b, 4, CAP)
    c6 = count_paths(adjD, a, b, 6, CAP)
    print("spot " + str(a) + " " + str(names.get(a)) + " <-> " + str(b) + " " + str(names.get(b)) + ": direct edge class " + str(cls) + " | documented paths <=4: " + str(c4) + " | <=6: " + str(c6), flush=True)

print("== SECTION 5: DOCUMENTED+COMPILED COMPARISON (SAMPLE PAIRS) ==", flush=True)
adjDC, usedDC = build({"documented", "compiled"})
print("documented+compiled edges: " + str(usedDC) + " | persons: " + str(len(adjDC)), flush=True)
sample = []
for p in spots + top_pairs:
    if p not in sample:
        sample.append(p)
for (a, b) in sample:
    c4 = count_paths(adjDC, a, b, 4, CAP)
    c6 = count_paths(adjDC, a, b, 6, CAP)
    print("sample " + str(a) + " " + str(names.get(a)) + " <-> " + str(b) + " " + str(names.get(b)) + ": doc+compiled paths <=4: " + str(c4) + " | <=6: " + str(c6), flush=True)

print("== SECTION 6: FRONTEND INVENTORY ==", flush=True)
print("documented-links.json bytes: " + str(os.path.getsize(LINKS)), flush=True)
summary = load(SUMMARY)
if isinstance(summary, list):
    print("persons_summary entries: " + str(len(summary)) + " | bytes: " + str(os.path.getsize(SUMMARY)), flush=True)
else:
    print("persons_summary is not a list; keys: " + ", ".join(sorted(summary.keys())[:10]), flush=True)
for root, dirs, files in os.walk("frontend/src"):
    depth = root.count(os.sep) - "frontend/src".count(os.sep)
    if depth <= 1:
        print("dir " + root + ": " + ", ".join(sorted(files)), flush=True)
for term in ["graph.json", "documented-links", "family-interconnections", "persons_summary"]:
    r = subprocess.run(["grep", "-rn", term, "frontend/src"], capture_output=True, text=True)
    lines = r.stdout.strip().split("\n") if r.stdout.strip() else []
    print("grep " + term + ": " + str(len(lines)) + " hits", flush=True)
    for ln in lines[:15]:
        print("  " + ln[:200], flush=True)
print("AUDIT COMPLETE", flush=True)
