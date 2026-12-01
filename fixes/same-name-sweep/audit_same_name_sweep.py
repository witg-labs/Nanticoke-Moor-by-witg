import json, re, sqlite3, sys
from collections import defaultdict

DB = "preservation_output/genealogy_preservation.db"
con = sqlite3.connect("file:" + DB + "?mode=ro", uri=True)
con.row_factory = sqlite3.Row
cur = con.cursor()
YEAR = re.compile(r"\b(1[6-9]\d\d|20\d\d)\b")
SURNAMES = {"jackson", "davis", "harmon", "clark", "thompson", "miller", "norwood", "sockum", "street", "durham", "morris", "wright"}
SEEDS = [(5920, 10214), (9721, 10709), (9964, 11663)]

def q(sql, args=()):
    return cur.execute(sql, args).fetchall()

def year_of(s):
    if not s:
        return None
    m = YEAR.search(str(s))
    return int(m.group(1)) if m else None

print("== SECTION 0: BASELINE ==", flush=True)
got = q("SELECT COUNT(*) c FROM persons")[0]["c"]
print("persons: got " + str(got) + ", expected 3830 [" + ("OK" if got == 3830 else "MISMATCH") + "]", flush=True)
if got != 3830:
    print("BASELINE MISMATCH. Stop.", flush=True)
    sys.exit(1)

persons = {}
for p in q("SELECT person_id, name, first_name, maiden_name, married_last_name, birth_info, death_info, evidence_level, dataset_source FROM persons"):
    persons[p["person_id"]] = dict(p)
fact_counts = {r["person_id"]: r["c"] for r in q("SELECT person_id, COUNT(*) c FROM facts GROUP BY person_id")}
cit_counts = {r["person_id"]: r["c"] for r in q("SELECT f.person_id, COUNT(*) c FROM facts f JOIN citations c ON c.fact_id = f.fact_id GROUP BY f.person_id")}
adj = defaultdict(set)
for r in q("SELECT person_a_id, person_b_id, relationship_type FROM relationships"):
    if r["relationship_type"] == "cross_dataset_match":
        continue
    adj[r["person_a_id"]].add(r["person_b_id"])
    adj[r["person_b_id"]].add(r["person_a_id"])

def norm(name):
    s = re.sub(r"[^a-z ]", " ", (name or "").lower())
    return re.sub(r"\s+", " ", s).strip()

def base_and_parts(name):
    toks = norm(name).split(" ")
    suffix = ""
    if len(toks) > 1 and toks[-1] in ("jr", "sr"):
        suffix = toks[-1]
        toks = toks[:-1]
    base = " ".join(toks)
    first = toks[0] if toks else ""
    surname = toks[-1] if toks else ""
    return base, first, surname, suffix

info = {}
for pid, p in persons.items():
    base, first, surname, suffix = base_and_parts(p["name"])
    info[pid] = {"base": base, "first": first, "surname": surname, "suffix": suffix, "byear": year_of(p["birth_info"]), "dyear": year_of(p["death_info"])}
in_scope = {pid for pid in persons if info[pid]["surname"] in SURNAMES or norm(persons[pid]["maiden_name"] or "").split(" ")[-1] in SURNAMES or norm(persons[pid]["married_last_name"] or "").split(" ")[-1] in SURNAMES}
print("profiles in scope (12 core surnames, incl. maiden/married): " + str(len(in_scope)), flush=True)

tierA = {}
def addA(a, b, rule):
    if a == b:
        return
    key = (min(a, b), max(a, b))
    tierA.setdefault(key, set()).add(rule)

by_norm = defaultdict(list)
for pid in in_scope:
    by_norm[norm(persons[pid]["name"])].append(pid)
for nm, ids in by_norm.items():
    if len(ids) > 1:
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                addA(ids[i], ids[j], "exact_name")
by_base = defaultdict(list)
for pid in in_scope:
    by_base[info[pid]["base"]].append(pid)
for bs, ids in by_base.items():
    if len(ids) > 1:
        suffixes = {info[i]["suffix"] for i in ids}
        if len(suffixes) > 1 or "" in suffixes and len(ids) > len({norm(persons[i]['name']) for i in ids}):
            for i in range(len(ids)):
                for j in range(i + 1, len(ids)):
                    addA(ids[i], ids[j], "suffix_variant")
for pid in in_scope:
    p = persons[pid]
    alts = set()
    for fld in ["maiden_name", "married_last_name"]:
        v = norm(p[fld] or "")
        if v:
            alts.add(v.split(" ")[-1])
    alts.discard(info[pid]["surname"])
    for alt in alts:
        if alt not in SURNAMES:
            continue
        for other in in_scope:
            if other == pid:
                continue
            if info[other]["surname"] == alt and info[other]["first"] == info[pid]["first"]:
                by1, by2 = info[pid]["byear"], info[other]["byear"]
                if by1 is not None and by2 is not None and abs(by1 - by2) <= 2:
                    addA(pid, other, "maiden_married_match")
for (a, b) in SEEDS:
    addA(a, b, "seed_from_phase2_audit")
print("tier A pairs: " + str(len(tierA)), flush=True)
rules_count = defaultdict(int)
for v in tierA.values():
    for r in v:
        rules_count[r] += 1
print("tier A by rule: " + json.dumps(dict(rules_count)), flush=True)

def block(pid):
    p = persons[pid]
    return (str(pid) + " | " + str(p["name"]) + " | b: " + str(p["birth_info"]) + " | d: " + str(p["death_info"]) +
            " | level " + str(p["evidence_level"]) + " | " + str(p["dataset_source"]) + " | facts " + str(fact_counts.get(pid, 0)) +
            " | citations " + str(cit_counts.get(pid, 0)) + " | relationships " + str(len(adj.get(pid, set()))))

print("== SECTION 1: TIER A RULING PACKETS ==", flush=True)
for (a, b) in sorted(tierA):
    shared = adj.get(a, set()) & adj.get(b, set())
    print("PAIR " + str(a) + " <-> " + str(b) + " | rules: " + ", ".join(sorted(tierA[(a, b)])) + " | shared relatives: " + str(len(shared)), flush=True)
    print("  A " + block(a), flush=True)
    print("  B " + block(b), flush=True)
    for s in sorted(shared)[:10]:
        print("  shared: " + str(s) + " " + str(persons[s]["name"]), flush=True)

print("== SECTION 2: TIER B ONE-LINE CANDIDATES ==", flush=True)
by_sf = defaultdict(list)
for pid in in_scope:
    by_sf[(info[pid]["surname"], info[pid]["first"])].append(pid)
tierB = []
for key, ids in by_sf.items():
    if len(ids) < 2:
        continue
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            a, b = ids[i], ids[j]
            if (min(a, b), max(a, b)) in tierA:
                continue
            ya, yb = info[a]["byear"], info[b]["byear"]
            if ya is not None and yb is not None and abs(ya - yb) <= 3:
                shared = len(adj.get(a, set()) & adj.get(b, set()))
                tierB.append((a, b, ya, yb, shared))
tierB.sort(key=lambda t: (-t[4], t[0]))
print("tier B pairs: " + str(len(tierB)), flush=True)
for (a, b, ya, yb, shared) in tierB:
    print("B " + str(a) + " " + str(persons[a]["name"]) + " (b " + str(ya) + ") <-> " + str(b) + " " + str(persons[b]["name"]) + " (b " + str(yb) + ") | shared relatives: " + str(shared), flush=True)
print("AUDIT COMPLETE", flush=True)
