import re
import sqlite3
from collections import defaultdict

DB = "preservation_output/genealogy_preservation.db"
EXPECTED = {"persons": 3830, "relationships": 3943, "personas": 23458}

con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
cur = con.cursor()

def q1(sql, args=()):
    return cur.execute(sql, args).fetchone()[0]

def qall(sql, args=()):
    return cur.execute(sql, args).fetchall()

print("== SECTION 0: BASELINE ==")
ok = True
for table, want in EXPECTED.items():
    got = q1("SELECT COUNT(*) FROM %s" % table)
    if got != want:
        ok = False
    print("%s: got %d, expected %d [%s]" % (table, got, want, "OK" if got == want else "MISMATCH"))
if not ok:
    print("BASELINE MISMATCH: stop here and report.")
    raise SystemExit(0)

names = dict(qall("SELECT person_id, name FROM persons"))
rows = qall("SELECT id, person_a_id, person_b_id, relationship_type, certainty, evidence_text FROM relationships ORDER BY id")

year_re = re.compile(r"\b(1[6-9]\d\d|20\d\d)\b")
kw_re = re.compile(r"\b(census|certificate|deed|probate|obituary|bible|register|church|court|will)\b", re.IGNORECASE)

def classify(r):
    _rid, _a, _b, typ, cert, ev = r
    if typ == "cross_dataset_match":
        return "excluded_cross_dataset_match"
    text = ev or ""
    low = text.lower()
    if "gedcom" in low:
        return "asserted"
    if cert == "inferred_nlp" or text.strip() == "":
        return "asserted"
    if cert in ("census_confirmed", "census_and_research"):
        return "documented"
    if year_re.search(text) or kw_re.search(text):
        return "documented"
    return "compiled"

print()
print("== SECTION 1: ROW COUNTS BY CLASS ==")
by_class = defaultdict(int)
by_class_type = defaultdict(int)
row_class = {}
for r in rows:
    cls = classify(r)
    row_class[r[0]] = cls
    by_class[cls] += 1
    by_class_type[(cls, r[3])] += 1
for cls in ("documented", "compiled", "asserted", "excluded_cross_dataset_match"):
    print("%s: %d" % (cls, by_class[cls]))
print("total classified: %d (must equal 3943)" % sum(by_class.values()))

print()
print("== SECTION 2: CLASS x TYPE ==")
for (cls, typ), n in sorted(by_class_type.items()):
    print("%s | %s: %d" % (cls, typ, n))

print()
print("== SECTION 3: DOCUMENTED SUBCLASS SIGNALS ==")
census_cls = sum(1 for r in rows if row_class[r[0]] == "documented" and r[4] in ("census_confirmed", "census_and_research"))
sig_year = 0
sig_kw_only = 0
for r in rows:
    if row_class[r[0]] == "documented" and r[4] not in ("census_confirmed", "census_and_research"):
        text = r[5] or ""
        if year_re.search(text):
            sig_year += 1
        else:
            sig_kw_only += 1
print("documented via census certainty: %d" % census_cls)
print("documented via 4-digit year in evidence_text: %d" % sig_year)
print("documented via record keyword only (no year): %d" % sig_kw_only)

print()
print("== SECTION 4: PAIRS BY STRONGEST CLASS ==")
rank = {"documented": 0, "compiled": 1, "asserted": 2, "excluded_cross_dataset_match": 3}
pair_classes = defaultdict(set)
for r in rows:
    pair = (min(r[1], r[2]), max(r[1], r[2]))
    pair_classes[pair].add(row_class[r[0]])
pair_strongest = defaultdict(int)
spanning = 0
for pair, classes in pair_classes.items():
    strongest = min(classes, key=lambda c: rank[c])
    pair_strongest[strongest] += 1
    if len(classes) > 1:
        spanning += 1
for cls in ("documented", "compiled", "asserted", "excluded_cross_dataset_match"):
    print("pairs whose strongest class is %s: %d" % (cls, pair_strongest[cls]))
print("total unique pairs: %d (must equal 2626)" % len(pair_classes))
print("pairs whose rows span >1 class: %d" % spanning)

print()
print("== SECTION 5: THE 8 NULL-EVIDENCE ROWS ==")
for r in rows:
    if r[5] is None:
        print("id %d | %s | certainty %r | %s (%d) <-> %s (%d)" % (r[0], r[3], r[4], names.get(r[1]), r[1], names.get(r[2]), r[2]))

print()
print("== SECTION 6: cross_dataset_match SAMPLES ==")
shown = 0
for r in rows:
    if r[3] == "cross_dataset_match" and shown < 5:
        print("id %d | certainty %r | %s" % (r[0], r[4], (r[5] or "")[:200].replace("\n", " ")))
        shown += 1

print()
print("== SECTION 7: spouse_of AND associated ROWS (all) ==")
for r in rows:
    if r[3] in ("spouse_of", "associated"):
        print("id %d | %s | certainty %r | %s (%d) <-> %s (%d) | %s" % (r[0], r[3], r[4], names.get(r[1]), r[1], names.get(r[2]), r[2], (r[5] or "")[:200].replace("\n", " ")))

print()
print("== SECTION 8: MITSAWOKETT-MENTIONING ROWS BY CLASS ==")
mit = defaultdict(int)
for r in rows:
    if "mitsawokett" in (r[5] or "").lower():
        mit[row_class[r[0]]] += 1
for cls, n in sorted(mit.items()):
    print("%s: %d" % (cls, n))
print("total mitsawokett-mentioning rows: %d" % sum(mit.values()))

print()
print("== SECTION 9: COMPILED SAMPLES (verbatim, max 200 chars) ==")
shown = 0
for r in rows:
    if row_class[r[0]] == "compiled" and shown < 10:
        print("id %d | %s | %s" % (r[0], r[3], (r[5] or "")[:200].replace("\n", " ")))
        shown += 1

print()
print("== SECTION 10: DOCUMENTED (non-census) SAMPLES (verbatim, max 200 chars) ==")
shown = 0
for r in rows:
    if row_class[r[0]] == "documented" and r[4] not in ("census_confirmed", "census_and_research") and shown < 10:
        print("id %d | %s | %s" % (r[0], r[3], (r[5] or "")[:200].replace("\n", " ")))
        shown += 1

con.close()
print()
print("AUDIT 1B COMPLETE")
