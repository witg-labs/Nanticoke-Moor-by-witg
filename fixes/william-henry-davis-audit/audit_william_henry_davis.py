import hashlib, json, sqlite3

DB = "preservation_output/genealogy_preservation.db"
con = sqlite3.connect("file:" + DB + "?mode=ro", uri=True)
con.row_factory = sqlite3.Row
cur = con.cursor()
CLUSTER = [4997, 5265, 4867, 10618]

EXPECTED = {
    "persons": 3844,
    "facts": 25904,
    "citations": 35489,
    "relationships": 3917,
    "sources": 2716,
    "person_photos": 3209,
    "person_obituaries": 122,
    "personas": 23475,
    "person_persona_links": 23475,
}


def q(sql, args=()):
    return cur.execute(sql, args).fetchall()


def val(s):
    return "NULL" if s is None else str(s)


def fingerprint(pid):
    h = hashlib.sha256()
    facts = q(
        "SELECT fact_id, fact_type, date_string, place_string, value_string "
        "FROM facts WHERE person_id=? ORDER BY fact_id",
        (pid,),
    )
    for f in facts:
        h.update(
            (
                "|F"
                + str(f["fact_id"])
                + "|"
                + str(f["fact_type"])
                + "|"
                + str(f["date_string"])
                + "|"
                + str(f["place_string"])
                + "|"
                + str(f["value_string"])
            ).encode("utf-8", "replace")
        )
        cits = q(
            "SELECT citation_id, source_id, evidence_text "
            "FROM citations WHERE fact_id=? ORDER BY citation_id",
            (f["fact_id"],),
        )
        for c in cits:
            h.update(
                (
                    "|C"
                    + str(c["citation_id"])
                    + "|"
                    + str(c["source_id"])
                    + "|"
                    + str(c["evidence_text"])
                ).encode("utf-8", "replace")
            )
    return h.hexdigest()


print("== SECTION 0: BASELINE ==", flush=True)
mismatches = []
for t, exp in EXPECTED.items():
    actual = q("SELECT COUNT(*) c FROM " + t)[0]["c"]
    flag = "" if actual == exp else " [MISMATCH: expected " + str(exp) + "]"
    if actual != exp:
        mismatches.append((t, actual, exp))
    print(t + ": " + str(actual) + flag, flush=True)
if mismatches:
    print("BASELINE FLAGS: " + str(len(mismatches)) + " mismatch(es)", flush=True)
else:
    print("BASELINE OK (all counts match expected)", flush=True)

print("== SECTION 1: PROFILES ==", flush=True)
for pid in CLUSTER:
    rows = q("SELECT * FROM persons WHERE person_id=?", (pid,))
    print("== PROFILE " + str(pid) + " ==", flush=True)
    if not rows:
        print("PERSON " + str(pid) + ": NOT FOUND", flush=True)
        continue
    p = rows[0]
    print(
        "PERSON "
        + str(p["person_id"])
        + " | name: "
        + val(p["name"])
        + " | first_name: "
        + val(p["first_name"])
        + " | middle_name: "
        + val(p["middle_name"])
        + " | maiden_name: "
        + val(p["maiden_name"])
        + " | married_last_name: "
        + val(p["married_last_name"])
        + " | suffix: "
        + val(p["suffix"])
        + " | evidence_level: "
        + val(p["evidence_level"])
        + " | dataset_source: "
        + val(p["dataset_source"])
        + " | source_page: "
        + val(p["source_page"]),
        flush=True,
    )
    print("  birth_info: " + val(p["birth_info"]), flush=True)
    print("  death_info: " + val(p["death_info"]), flush=True)
    print("  notes: " + val(p["notes"]), flush=True)
    print("  fingerprint: " + fingerprint(pid), flush=True)

    facts = q(
        "SELECT fact_id, fact_type, date_string, place_string, value_string "
        "FROM facts WHERE person_id=? ORDER BY fact_id",
        (pid,),
    )
    print("  FACTS (" + str(len(facts)) + "):", flush=True)
    total_cits = 0
    null_source_cits = 0
    empty_evidence_cits = 0
    for f in facts:
        print(
            "    fact "
            + str(f["fact_id"])
            + " | "
            + val(f["fact_type"])
            + " | date: "
            + val(f["date_string"])
            + " | place: "
            + val(f["place_string"])
            + " | value: "
            + val(f["value_string"]),
            flush=True,
        )
        cits = q(
            "SELECT c.citation_id, c.source_id, s.title AS source_title, c.evidence_text "
            "FROM citations c LEFT JOIN sources s ON s.source_id = c.source_id "
            "WHERE c.fact_id=? ORDER BY c.citation_id",
            (f["fact_id"],),
        )
        for c in cits:
            total_cits += 1
            if c["source_id"] is None:
                null_source_cits += 1
            if c["evidence_text"] is None or str(c["evidence_text"]).strip() == "":
                empty_evidence_cits += 1
            print(
                "      cit "
                + str(c["citation_id"])
                + " | source_id: "
                + val(c["source_id"])
                + " | source_title: "
                + val(c["source_title"])
                + " | evidence_text: "
                + val(c["evidence_text"]),
                flush=True,
            )
    print(
        "  CITATION_NULL_REPORT: total_citations="
        + str(total_cits)
        + " | source_id_IS_NULL="
        + str(null_source_cits)
        + " | evidence_text_NULL_or_empty="
        + str(empty_evidence_cits),
        flush=True,
    )

    rels = q(
        "SELECT id, person_a_id, person_b_id, relationship_type, certainty, evidence_text "
        "FROM relationships WHERE person_a_id=? OR person_b_id=? ORDER BY id",
        (pid, pid),
    )
    print("  RELATIONSHIPS (" + str(len(rels)) + "):", flush=True)
    for r in rels:
        other = r["person_b_id"] if r["person_a_id"] == pid else r["person_a_id"]
        oname_rows = q("SELECT name FROM persons WHERE person_id=?", (other,))
        oname = val(oname_rows[0]["name"]) if oname_rows else "NOT FOUND"
        print(
            "    rel "
            + str(r["id"])
            + " | a "
            + str(r["person_a_id"])
            + " -> b "
            + str(r["person_b_id"])
            + " | type: "
            + val(r["relationship_type"])
            + " | certainty: "
            + val(r["certainty"])
            + " | other: "
            + str(other)
            + " ("
            + oname
            + ")"
            + " | evidence_text: "
            + val(r["evidence_text"]),
            flush=True,
        )

    photos = q(
        "SELECT id, photo_id, is_primary FROM person_photos WHERE person_id=? ORDER BY id",
        (pid,),
    )
    print(
        "  PERSON_PHOTOS (" + str(len(photos)) + "): " + json.dumps([dict(x) for x in photos]),
        flush=True,
    )
    obits = q(
        "SELECT id, obituary_id, role, confidence_score FROM person_obituaries WHERE person_id=? ORDER BY id",
        (pid,),
    )
    print(
        "  PERSON_OBITUARIES (" + str(len(obits)) + "): " + json.dumps([dict(x) for x in obits]),
        flush=True,
    )
    links = q(
        "SELECT l.link_id, l.persona_id, l.status, p.source_id, p.name_as_recorded "
        "FROM person_persona_links l JOIN personas p ON p.persona_id = l.persona_id "
        "WHERE l.person_id=? ORDER BY l.link_id",
        (pid,),
    )
    print("  PERSONA_LINKS (" + str(len(links)) + "):", flush=True)
    for lk in links:
        print(
            "    link "
            + str(lk["link_id"])
            + " | persona "
            + str(lk["persona_id"])
            + " | status: "
            + val(lk["status"])
            + " | source_id: "
            + val(lk["source_id"])
            + " | name_as_recorded: "
            + val(lk["name_as_recorded"]),
            flush=True,
        )

print("== SECTION 2: CROSS-COMPARISONS ==", flush=True)
adj = {pid: set() for pid in CLUSTER}
for r in q("SELECT person_a_id, person_b_id FROM relationships"):
    for pid in CLUSTER:
        if r["person_a_id"] == pid and r["person_b_id"] != pid:
            adj[pid].add(r["person_b_id"])
        if r["person_b_id"] == pid and r["person_a_id"] != pid:
            adj[pid].add(r["person_a_id"])

for i in range(len(CLUSTER)):
    for j in range(i + 1, len(CLUSTER)):
        a, b = CLUSTER[i], CLUSTER[j]
        print("PAIR " + str(a) + " <-> " + str(b), flush=True)
        shared = sorted(adj[a] & adj[b])
        print("  SHARED_RELATIVES (" + str(len(shared)) + "):", flush=True)
        for other in shared:
            oname_rows = q("SELECT name FROM persons WHERE person_id=?", (other,))
            oname = val(oname_rows[0]["name"]) if oname_rows else "NOT FOUND"
            print("    other " + str(other) + " | " + oname, flush=True)

        direct = q(
            "SELECT id, person_a_id, person_b_id, relationship_type, certainty, evidence_text "
            "FROM relationships "
            "WHERE (person_a_id=? AND person_b_id=?) OR (person_a_id=? AND person_b_id=?) "
            "ORDER BY id",
            (a, b, b, a),
        )
        print("  DIRECT_RELATIONSHIPS (" + str(len(direct)) + "):", flush=True)
        for r in direct:
            print(
                "    rel "
                + str(r["id"])
                + " | a "
                + str(r["person_a_id"])
                + " -> b "
                + str(r["person_b_id"])
                + " | type: "
                + val(r["relationship_type"])
                + " | certainty: "
                + val(r["certainty"])
                + " | evidence_text: "
                + val(r["evidence_text"]),
                flush=True,
            )

        fa = q(
            "SELECT fact_type, date_string, value_string FROM facts WHERE person_id=?",
            (a,),
        )
        fb = q(
            "SELECT fact_type, date_string, value_string FROM facts WHERE person_id=?",
            (b,),
        )
        sa = set((str(x["fact_type"]), str(x["date_string"]), str(x["value_string"])) for x in fa)
        sb = set((str(x["fact_type"]), str(x["date_string"]), str(x["value_string"])) for x in fb)
        ident = sorted(sa & sb)
        print(
            "  IDENTICAL_FACTS ("
            + str(len(ident))
            + " matching on fact_type, date_string, value_string):",
            flush=True,
        )
        for t in ident:
            print("    fact_type: " + t[0] + " | date_string: " + t[1] + " | value_string: " + t[2], flush=True)

        sp = q(
            "SELECT persona_id FROM person_persona_links WHERE person_id=? "
            "INTERSECT "
            "SELECT persona_id FROM person_persona_links WHERE person_id=? "
            "ORDER BY persona_id",
            (a, b),
        )
        print(
            "  SHARED_PERSONAS (" + str(len(sp)) + "): " + json.dumps([x["persona_id"] for x in sp]),
            flush=True,
        )

print("== SECTION 3: NAME VARIANTS ==", flush=True)
variants = q(
    "SELECT person_id, name FROM persons "
    "WHERE name LIKE '%William%' AND name LIKE '%Davis%' "
    "ORDER BY person_id"
)
print("CONTAINS_WILLIAM_AND_DAVIS (" + str(len(variants)) + "):", flush=True)
for r in variants:
    print("  " + str(r["person_id"]) + " | " + val(r["name"]), flush=True)

exact = q(
    "SELECT person_id, name FROM persons "
    "WHERE name IN ('William H Davis', 'William Henry Davis') "
    "ORDER BY person_id"
)
print("EXACT_WILLIAM_H_OR_HENRY_DAVIS (" + str(len(exact)) + "):", flush=True)
for r in exact:
    print("  " + str(r["person_id"]) + " | " + val(r["name"]), flush=True)

print("AUDIT COMPLETE", flush=True)
