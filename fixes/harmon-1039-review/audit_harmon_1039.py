import hashlib, json, re, sqlite3, sys

DB = "preservation_output/genealogy_preservation.db"
con = sqlite3.connect("file:" + DB + "?mode=ro", uri=True)
con.row_factory = sqlite3.Row
cur = con.cursor()
PAIR = [1039, 9667]
YEAR = re.compile(r"\b(1[7-9]\d\d|20\d\d)\b")

def q(sql, args=()):
    return cur.execute(sql, args).fetchall()

def trunc(s, n):
    if s is None:
        return "NULL"
    s = str(s).replace("\n", " ")
    return s if len(s) <= n else s[:n] + "..."

print("== SECTION 0: BASELINE ==", flush=True)
for t in ["persons", "facts", "citations", "relationships", "sources", "person_photos", "person_obituaries", "personas", "person_persona_links"]:
    print(t + ": " + str(q("SELECT COUNT(*) c FROM " + t)[0]["c"]), flush=True)
if q("SELECT COUNT(*) c FROM personas")[0]["c"] != 23458 or q("SELECT COUNT(*) c FROM person_persona_links")[0]["c"] != 23458:
    print("PERSONA BASELINE MISMATCH. Stop.", flush=True)
    sys.exit(1)
print("persona baseline OK", flush=True)

def fingerprint(pid):
    h = hashlib.sha256()
    for f in q("SELECT fact_id, fact_type, date_string, place_string, value_string FROM facts WHERE person_id=? ORDER BY fact_id", (pid,)):
        h.update(("|F" + str(f["fact_id"]) + "|" + str(f["fact_type"]) + "|" + str(f["date_string"]) + "|" + str(f["place_string"]) + "|" + str(f["value_string"])).encode("utf-8", "replace"))
        for c in q("SELECT citation_id, source_id, evidence_text FROM citations WHERE fact_id=? ORDER BY citation_id", (f["fact_id"],)):
            h.update(("|C" + str(c["citation_id"]) + "|" + str(c["source_id"]) + "|" + str(c["evidence_text"])).encode("utf-8", "replace"))
    return h.hexdigest()

def print_block(pid):
    p = q("SELECT * FROM persons WHERE person_id=?", (pid,))
    print("== PROFILE " + str(pid) + " ==", flush=True)
    if not p:
        print("PERSON " + str(pid) + ": NOT FOUND", flush=True)
        return
    p = p[0]
    print("PERSON " + str(pid) + " | name: " + str(p["name"]) + " | first: " + str(p["first_name"]) + " | middle: " + str(p["middle_name"]) + " | maiden: " + str(p["maiden_name"]) + " | married: " + str(p["married_last_name"]) + " | suffix: " + str(p["suffix"]) + " | level: " + str(p["evidence_level"]) + " | dataset: " + str(p["dataset_source"]) + " | source_page: " + str(p["source_page"]), flush=True)
    print("  birth_info: " + trunc(p["birth_info"], 200), flush=True)
    print("  death_info: " + trunc(p["death_info"], 200), flush=True)
    print("  notes: " + trunc(p["notes"], 400), flush=True)
    print("  fingerprint: " + fingerprint(pid), flush=True)
    facts = q("SELECT fact_id, fact_type, date_string, place_string, value_string FROM facts WHERE person_id=? ORDER BY fact_id", (pid,))
    print("  FACTS (" + str(len(facts)) + "):", flush=True)
    for f in facts:
        print("    fact " + str(f["fact_id"]) + " | " + str(f["fact_type"]) + " | date: " + trunc(f["date_string"], 80) + " | place: " + trunc(f["place_string"], 80) + " | value: " + trunc(f["value_string"], 160), flush=True)
        for c in q("SELECT citation_id, source_id, evidence_text FROM citations WHERE fact_id=? ORDER BY citation_id", (f["fact_id"],)):
            print("      cit " + str(c["citation_id"]) + " | source: " + ("NULL" if c["source_id"] is None else str(c["source_id"])) + " | " + trunc(c["evidence_text"], 160), flush=True)
    rels = q("SELECT id, person_a_id, person_b_id, relationship_type, certainty, evidence_text FROM relationships WHERE person_a_id=? OR person_b_id=? ORDER BY id", (pid, pid))
    print("  RELATIONSHIPS (" + str(len(rels)) + "):", flush=True)
    for r in rels:
        other = r["person_b_id"] if r["person_a_id"] == pid else r["person_a_id"]
        oname = q("SELECT name FROM persons WHERE person_id=?", (other,))
        print("    rel " + str(r["id"]) + " | a " + str(r["person_a_id"]) + " -> b " + str(r["person_b_id"]) + " | " + str(r["relationship_type"]) + " | " + str(r["certainty"]) + " | other: " + str(other) + " " + (str(oname[0]["name"]) if oname else "?") + " | " + trunc(r["evidence_text"], 160), flush=True)
    ph = q("SELECT id, photo_id, confidence_score, is_primary FROM person_photos WHERE person_id=? ORDER BY id", (pid,))
    print("  PERSON_PHOTOS (" + str(len(ph)) + "): " + json.dumps([dict(x) for x in ph]), flush=True)
    ob = q("SELECT id, obituary_id, role, confidence_score FROM person_obituaries WHERE person_id=? ORDER BY id", (pid,))
    print("  PERSON_OBITUARIES (" + str(len(ob)) + "): " + json.dumps([dict(x) for x in ob]), flush=True)
    lk = q("SELECT l.link_id, l.persona_id, l.status, p.name_as_recorded, p.source_id FROM person_persona_links l JOIN personas p ON p.persona_id = l.persona_id WHERE l.person_id=? ORDER BY l.link_id", (pid,))
    print("  PERSONA_LINKS (" + str(len(lk)) + "):", flush=True)
    for x in lk:
        print("    link " + str(x["link_id"]) + " | persona " + str(x["persona_id"]) + " | " + str(x["status"]) + " | source: " + ("NULL" if x["source_id"] is None else str(x["source_id"])) + " | " + trunc(x["name_as_recorded"], 80), flush=True)

for pid in PAIR:
    print_block(pid)

print("== SECTION 2: 1039 FACTS BUCKETED BY YEAR ==", flush=True)
facts = q("SELECT fact_id, fact_type, date_string, place_string, value_string FROM facts WHERE person_id=1039 ORDER BY fact_id")
buckets = {"before_1880": [], "1880_to_1910": [], "after_1910": [], "no_year": []}
for f in facts:
    text = " ".join([str(f["date_string"] or ""), str(f["value_string"] or "")])
    years = [int(y) for y in YEAR.findall(text)]
    if not years:
        buckets["no_year"].append(f["fact_id"])
    elif min(years) < 1880:
        buckets["before_1880"].append(f["fact_id"])
    elif min(years) <= 1910:
        buckets["1880_to_1910"].append(f["fact_id"])
    else:
        buckets["after_1910"].append(f["fact_id"])
for name in ["before_1880", "1880_to_1910", "after_1910", "no_year"]:
    print("BUCKET " + name + " (" + str(len(buckets[name])) + "): " + json.dumps(buckets[name]), flush=True)
print("1039 FACT TOTAL: " + str(len(facts)), flush=True)
both = q("SELECT id, person_a_id, person_b_id, relationship_type, certainty FROM relationships WHERE (person_a_id=1039 AND person_b_id=9667) OR (person_a_id=9667 AND person_b_id=1039)")
print("DIRECT ROWS BETWEEN THE PAIR (" + str(len(both)) + "): " + json.dumps([dict(x) for x in both]), flush=True)
sp = q("SELECT persona_id FROM person_persona_links WHERE person_id=1039 INTERSECT SELECT persona_id FROM person_persona_links WHERE person_id=9667")
print("PERSONAS LINKED TO BOTH (" + str(len(sp)) + "): " + json.dumps([x["persona_id"] for x in sp]), flush=True)
print("AUDIT COMPLETE", flush=True)
