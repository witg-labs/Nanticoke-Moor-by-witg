import hashlib, json, sqlite3

DB = "preservation_output/genealogy_preservation.db"
con = sqlite3.connect("file:" + DB + "?mode=ro", uri=True)
con.row_factory = sqlite3.Row
cur = con.cursor()

EXPECTED = {
    "persons": 3845,
    "facts": 25901,
    "citations": 35485,
    "relationships": 3917,
    "sources": 2716,
    "person_photos": 3209,
    "person_obituaries": 122,
    "personas": 23476,
    "person_persona_links": 23476,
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


def print_person_row_and_fp(pid):
    rows = q("SELECT * FROM persons WHERE person_id=?", (pid,))
    if not rows:
        print("PERSON " + str(pid) + ": NOT FOUND", flush=True)
        return False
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
    return True


def dump_full_profile(pid):
    print("== PROFILE " + str(pid) + " ==", flush=True)
    if not print_person_row_and_fp(pid):
        return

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
        "SELECT id, photo_id, confidence_score, is_primary "
        "FROM person_photos WHERE person_id=? ORDER BY id",
        (pid,),
    )
    print(
        "  PERSON_PHOTOS (" + str(len(photos)) + "): " + json.dumps([dict(x) for x in photos]),
        flush=True,
    )
    obits = q(
        "SELECT id, obituary_id, role, confidence_score "
        "FROM person_obituaries WHERE person_id=? ORDER BY id",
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

print("== SECTION 1: PROFILE 8381 ==", flush=True)
dump_full_profile(8381)

print("== SECTION 2: THE SPOUSE ==", flush=True)
spouse_rows = q(
    "SELECT id, person_a_id, person_b_id, relationship_type "
    "FROM relationships "
    "WHERE (person_a_id=8381 OR person_b_id=8381) AND LOWER(relationship_type)='spouse' "
    "ORDER BY id"
)
spouse_ids = []
for r in spouse_rows:
    sid = r["person_b_id"] if r["person_a_id"] == 8381 else r["person_a_id"]
    if sid not in spouse_ids:
        spouse_ids.append(sid)
print("SPOUSE_IDS (" + str(len(spouse_ids)) + "): " + json.dumps(spouse_ids), flush=True)
for sid in spouse_ids:
    dump_full_profile(sid)

print("== SECTION 3: THE FATHER LINK ==", flush=True)
parent_rows = q(
    "SELECT id, person_a_id, person_b_id FROM relationships "
    "WHERE person_a_id=8381 AND relationship_type='child_of' ORDER BY id"
)
parent_ids = []
for r in parent_rows:
    if r["person_b_id"] not in parent_ids:
        parent_ids.append(r["person_b_id"])
print("PARENT_IDS_VIA_CHILD_OF (" + str(len(parent_ids)) + "): " + json.dumps(parent_ids), flush=True)
for fid in parent_ids:
    print("== PARENT PROFILE " + str(fid) + " ==", flush=True)
    print_person_row_and_fp(fid)
    other_children = q(
        "SELECT r.id AS rel_id, r.person_a_id AS child_id, p.name AS child_name "
        "FROM relationships r LEFT JOIN persons p ON p.person_id = r.person_a_id "
        "WHERE r.person_b_id=? AND r.relationship_type='child_of' AND r.person_a_id != 8381 "
        "ORDER BY r.person_a_id, r.id",
        (fid,),
    )
    print("  OTHER_CHILD_OF_ROWS (" + str(len(other_children)) + "):", flush=True)
    for oc in other_children:
        print(
            "    rel "
            + str(oc["rel_id"])
            + " | child "
            + str(oc["child_id"])
            + " | "
            + val(oc["child_name"]),
            flush=True,
        )

print("== SECTION 4: THE CHILDREN ==", flush=True)
child_rows = q(
    "SELECT DISTINCT child_id, p.name AS child_name FROM ("
    "  SELECT person_a_id AS child_id FROM relationships WHERE person_b_id=8381 AND relationship_type='child_of' "
    "  UNION "
    "  SELECT person_b_id AS child_id FROM relationships WHERE person_a_id=8381 AND relationship_type='parent_of'"
    ") c LEFT JOIN persons p ON p.person_id = c.child_id "
    "ORDER BY child_id"
)
print("CHILDREN_COUNT (" + str(len(child_rows)) + "):", flush=True)
for ch in child_rows:
    print(str(ch["child_id"]) + " | " + val(ch["child_name"]), flush=True)

print("== SECTION 5: CANDIDATE SOURCES ==", flush=True)
substrings = [
    "delaware, death records",
    "delaware death",
    "marriage bond",
    "delaware, vital records",
    "1900 united states federal census",
    "1910",
    "1920",
    "familysearch",
]
cand_sources = []
for s in q("SELECT source_id, title FROM sources ORDER BY source_id"):
    tl = (s["title"] or "").lower()
    if any(sub in tl for sub in substrings):
        cand_sources.append(s)
print("CANDIDATE_SOURCES_COUNT (" + str(len(cand_sources)) + "):", flush=True)
for s in cand_sources:
    print(str(s["source_id"]) + " | " + val(s["title"]), flush=True)

print("== SECTION 6: NAME VARIANTS ==", flush=True)
variants = q(
    "SELECT person_id, name FROM persons "
    "WHERE name LIKE '%Thompson%' AND (name LIKE '%William%' OR name LIKE '%James%') "
    "ORDER BY person_id"
)
print("THOMPSON_WILLIAM_OR_JAMES (" + str(len(variants)) + "):", flush=True)
for r in variants:
    print(str(r["person_id"]) + " | " + val(r["name"]), flush=True)

exact = q(
    "SELECT person_id, name FROM persons WHERE name='William James Thompson' ORDER BY person_id"
)
if exact:
    print("EXACT_WILLIAM_JAMES_THOMPSON: YES (" + str(len(exact)) + "): " + json.dumps([dict(x) for x in exact]), flush=True)
else:
    print("EXACT_WILLIAM_JAMES_THOMPSON: NONE", flush=True)

print("AUDIT COMPLETE", flush=True)
