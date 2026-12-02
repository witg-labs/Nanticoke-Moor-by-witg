import hashlib, json, sqlite3, sys

DB = "preservation_output/genealogy_preservation.db"
con = sqlite3.connect("file:" + DB + "?mode=ro", uri=True)
con.row_factory = sqlite3.Row
cur = con.cursor()
FULL = [409, 410]
FACTS = [11742, 11743, 11744, 11745]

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

for pid in FULL:
    p = q("SELECT * FROM persons WHERE person_id=?", (pid,))
    print("== PROFILE " + str(pid) + " ==", flush=True)
    if not p:
        print("PERSON " + str(pid) + ": NOT FOUND", flush=True)
        continue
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
            print("      cit " + str(c["citation_id"]) + " | source: " + ("NULL" if c["source_id"] is None else str(c["source_id"])) + " | " + trunc(c["evidence_text"], 200), flush=True)
    rels = q("SELECT id, person_a_id, person_b_id, relationship_type, certainty, evidence_text FROM relationships WHERE person_a_id=? OR person_b_id=? ORDER BY id", (pid, pid))
    print("  RELATIONSHIPS (" + str(len(rels)) + "):", flush=True)
    for r in rels:
        other = r["person_b_id"] if r["person_a_id"] == pid else r["person_a_id"]
        oname = q("SELECT name FROM persons WHERE person_id=?", (other,))
        print("    rel " + str(r["id"]) + " | a " + str(r["person_a_id"]) + " -> b " + str(r["person_b_id"]) + " | " + str(r["relationship_type"]) + " | " + str(r["certainty"]) + " | other: " + str(other) + " " + (str(oname[0]["name"]) if oname else "?") + " | " + trunc(r["evidence_text"], 160), flush=True)
    lk = q("SELECT l.link_id, l.persona_id, l.status, p.name_as_recorded, p.source_id FROM person_persona_links l JOIN personas p ON p.persona_id = l.persona_id WHERE l.person_id=? ORDER BY l.link_id", (pid,))
    print("  PERSONA_LINKS (" + str(len(lk)) + "):", flush=True)
    for x in lk:
        print("    link " + str(x["link_id"]) + " | persona " + str(x["persona_id"]) + " | " + str(x["status"]) + " | source: " + ("NULL" if x["source_id"] is None else str(x["source_id"])) + " | " + trunc(x["name_as_recorded"], 80), flush=True)

print("== SECTION 2: THE FOUR FENCED FACTS ==", flush=True)
for fid in FACTS:
    f = q("SELECT fact_id, person_id, fact_type, date_string, place_string, value_string FROM facts WHERE fact_id=?", (fid,))
    if not f:
        print("FACT " + str(fid) + ": NOT FOUND", flush=True)
        continue
    f = f[0]
    print("FACT " + str(f["fact_id"]) + " | on person " + str(f["person_id"]) + " | " + str(f["fact_type"]) + " | date: " + trunc(f["date_string"], 80) + " | place: " + trunc(f["place_string"], 80) + " | value: " + trunc(f["value_string"], 200), flush=True)
    for c in q("SELECT c.citation_id, c.source_id, c.evidence_text, s.title, s.url FROM citations c LEFT JOIN sources s ON s.source_id = c.source_id WHERE c.fact_id=? ORDER BY c.citation_id", (fid,)):
        print("  cit " + str(c["citation_id"]) + " | source: " + ("NULL" if c["source_id"] is None else str(c["source_id"])) + " | title: " + trunc(c["title"], 120) + " | url: " + trunc(c["url"], 120) + " | " + trunc(c["evidence_text"], 240), flush=True)
    lk = q("SELECT l.link_id, l.persona_id, l.person_id, l.status FROM person_persona_links l JOIN personas p ON p.persona_id = l.persona_id JOIN citations c ON c.citation_id = p.citation_id WHERE c.fact_id=?", (fid,))
    print("  PERSONAS VIA CITATION_ID (" + str(len(lk)) + "): " + json.dumps([dict(x) for x in lk]), flush=True)

print("== SECTION 3: EVERY JOHN JACKSON PROFILE ==", flush=True)
rows = q("SELECT person_id, name, birth_info, death_info, dataset_source FROM persons WHERE name LIKE '%John%Jackson%' ORDER BY person_id")
print("COUNT: " + str(len(rows)), flush=True)
for r in rows:
    print("  " + str(r["person_id"]) + " | " + str(r["name"]) + " | b: " + trunc(r["birth_info"], 60) + " | d: " + trunc(r["death_info"], 60) + " | " + str(r["dataset_source"]), flush=True)

print("== SECTION 4: JACKSNJA SOURCE ROWS ==", flush=True)
for s in q("SELECT source_id, title, url, dataset FROM sources WHERE url LIKE '%jacksnja%' OR title LIKE '%jacksnja%'"):
    print("  source " + str(s["source_id"]) + " | " + trunc(s["title"], 120) + " | " + trunc(s["url"], 160) + " | " + str(s["dataset"]), flush=True)
print("AUDIT COMPLETE", flush=True)
