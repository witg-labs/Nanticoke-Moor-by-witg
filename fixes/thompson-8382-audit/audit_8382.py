import hashlib, json, sqlite3

DB = "/home/jequan/Desktop/Antigravity Projects/tidewater-archiver/preservation_output/genealogy_preservation.db"
con = sqlite3.connect("file:" + DB + "?mode=ro", uri=True)
con.row_factory = sqlite3.Row
cur = con.cursor()

US = "\x1f"

EXPECTED = {
    "persons": 3845,
    "facts": 25904,
    "citations": 35488,
    "relationships": 3917,
    "sources": 2718,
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
    parts = []
    prows = q(
        "SELECT person_id, name, source_page, birth_info, death_info, notes, dataset_source, "
        "first_name, middle_name, maiden_name, married_last_name, evidence_level, suffix "
        "FROM persons WHERE person_id=?",
        (pid,),
    )
    for p in prows:
        parts.extend([
            "P",
            val(p["person_id"]),
            val(p["name"]),
            val(p["source_page"]),
            val(p["birth_info"]),
            val(p["death_info"]),
            val(p["notes"]),
            val(p["dataset_source"]),
            val(p["first_name"]),
            val(p["middle_name"]),
            val(p["maiden_name"]),
            val(p["married_last_name"]),
            val(p["evidence_level"]),
            val(p["suffix"]),
        ])

    facts = q(
        "SELECT fact_id, fact_type, date_string, place_string, value_string, place_id "
        "FROM facts WHERE person_id=? ORDER BY fact_id",
        (pid,),
    )
    fact_ids = [f["fact_id"] for f in facts]
    for f in facts:
        parts.extend([
            "F",
            val(f["fact_id"]),
            val(f["fact_type"]),
            val(f["date_string"]),
            val(f["place_string"]),
            val(f["value_string"]),
            val(f["place_id"]),
        ])

    if fact_ids:
        ph = ",".join("?" for _ in fact_ids)
        cits = q(
            "SELECT citation_id, fact_id, source_id, evidence_text "
            "FROM citations WHERE fact_id IN (" + ph + ") ORDER BY citation_id",
            tuple(fact_ids),
        )
        for c in cits:
            parts.extend([
                "C",
                val(c["citation_id"]),
                val(c["fact_id"]),
                val(c["source_id"]),
                val(c["evidence_text"]),
            ])

        flags = q(
            "SELECT fact_id, flag, note "
            "FROM fact_quality_flags WHERE fact_id IN (" + ph + ") ORDER BY fact_id, flag, note",
            tuple(fact_ids),
        )
        for fl in flags:
            parts.extend([
                "Q",
                val(fl["fact_id"]),
                val(fl["flag"]),
                val(fl["note"]),
            ])

    return hashlib.sha256(US.join(parts).encode("utf-8", "replace")).hexdigest()


def print_person_row(pid):
    rows = q(
        "SELECT person_id, name, source_page, birth_info, death_info, notes, dataset_source, "
        "first_name, middle_name, maiden_name, married_last_name, evidence_level, suffix "
        "FROM persons WHERE person_id=?",
        (pid,),
    )
    if not rows:
        print("PERSON " + str(pid) + ": NOT FOUND", flush=True)
        return False
    p = rows[0]
    print("PERSON " + str(p["person_id"]) + ":", flush=True)
    for col in [
        "person_id", "name", "first_name", "middle_name", "maiden_name",
        "married_last_name", "suffix", "birth_info", "death_info", "notes",
        "dataset_source", "source_page", "evidence_level",
    ]:
        print("  " + col + ": " + val(p[col]), flush=True)
    return True


def print_rels_for(pid):
    rels = q(
        "SELECT id, person_a_id, person_b_id, relationship_type, evidence_text, certainty "
        "FROM relationships WHERE person_a_id=? OR person_b_id=? ORDER BY id",
        (pid, pid),
    )
    print("RELATIONSHIPS FOR " + str(pid) + " (" + str(len(rels)) + "):", flush=True)
    for r in rels:
        other = r["person_b_id"] if r["person_a_id"] == pid else r["person_a_id"]
        orows = q("SELECT name FROM persons WHERE person_id=?", (other,))
        oname = val(orows[0]["name"]) if orows else "NOT FOUND"
        print(
            "  rel "
            + str(r["id"])
            + " | person_a_id: "
            + str(r["person_a_id"])
            + " | person_b_id: "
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


print("== BASELINE ==", flush=True)
mismatches = []
for t, exp in EXPECTED.items():
    actual = q("SELECT COUNT(*) c FROM " + t)[0]["c"]
    if actual != exp:
        mismatches.append((t, actual, exp))
    print(t + ": " + str(actual), flush=True)
if mismatches:
    print("BASELINE MISMATCH: " + json.dumps([{"table": t, "actual": a, "expected": e} for t, a, e in mismatches]), flush=True)
else:
    print("BASELINE: OK", flush=True)

print("== DUMP 1: PERSON ROW FOR 8382 ==", flush=True)
print_person_row(8382)

print("== DUMP 2: FINGERPRINT OF 8382 ==", flush=True)
print("fingerprint_8382: " + fingerprint(8382), flush=True)

print("== DUMP 3: FACTS, CITATIONS, AND QUALITY FLAGS ON 8382 ==", flush=True)
facts_8382 = q(
    "SELECT fact_id, fact_type, date_string, place_string, value_string, place_id "
    "FROM facts WHERE person_id=8382 ORDER BY fact_id"
)
print("FACTS_COUNT: " + str(len(facts_8382)), flush=True)
for f in facts_8382:
    print(
        "  fact "
        + str(f["fact_id"])
        + " | type: "
        + val(f["fact_type"])
        + " | date: "
        + val(f["date_string"])
        + " | place: "
        + val(f["place_string"])
        + " | value: "
        + val(f["value_string"])
        + " | place_id: "
        + val(f["place_id"]),
        flush=True,
    )
    cits = q(
        "SELECT c.citation_id, c.source_id, s.title AS source_title, c.evidence_text "
        "FROM citations c LEFT JOIN sources s ON s.source_id = c.source_id "
        "WHERE c.fact_id=? ORDER BY c.citation_id",
        (f["fact_id"],),
    )
    for c in cits:
        print(
            "    cit "
            + str(c["citation_id"])
            + " | source_id: "
            + val(c["source_id"])
            + " | source_title: "
            + val(c["source_title"])
            + " | evidence_text: "
            + val(c["evidence_text"]),
            flush=True,
        )
    flags = q(
        "SELECT fact_id, flag, note, applied_at "
        "FROM fact_quality_flags WHERE fact_id=? ORDER BY flag, note",
        (f["fact_id"],),
    )
    for fl in flags:
        print(
            "    quality_flag fact_id="
            + str(fl["fact_id"])
            + " | flag: "
            + val(fl["flag"])
            + " | note: "
            + val(fl["note"])
            + " | applied_at: "
            + val(fl["applied_at"]),
            flush=True,
        )

print("== DUMP 4: RELATIONSHIPS TOUCHING 8382 ==", flush=True)
print_rels_for(8382)

print("== DUMP 5: PERSON_PERSONA_LINKS FOR 8382 ==", flush=True)
links_8382 = q(
    "SELECT l.link_id, l.persona_id, l.status, p.source_id, p.name_as_recorded "
    "FROM person_persona_links l JOIN personas p ON p.persona_id = l.persona_id "
    "WHERE l.person_id=8382 ORDER BY l.link_id"
)
print("LINKS_COUNT: " + str(len(links_8382)), flush=True)
for lk in links_8382:
    print(
        "  link_id "
        + str(lk["link_id"])
        + " | persona_id: "
        + str(lk["persona_id"])
        + " | status: "
        + val(lk["status"])
        + " | source_id: "
        + val(lk["source_id"])
        + " | name_as_recorded: "
        + val(lk["name_as_recorded"]),
        flush=True,
    )

print("== DUMP 6: PERSON_PHOTOS AND UNIFIED_PHOTO_CATALOG FOR 8382 ==", flush=True)
photos_8382 = q(
    "SELECT pp.id, pp.photo_id, pp.is_primary, u.category, u.document_type, u.subtype, u.local_image_path "
    "FROM person_photos pp LEFT JOIN unified_photo_catalog u ON u.photo_id = pp.photo_id "
    "WHERE pp.person_id=8382 ORDER BY pp.id"
)
print("PHOTOS_COUNT: " + str(len(photos_8382)), flush=True)
for ph in photos_8382:
    print(
        "  row_id "
        + str(ph["id"])
        + " | photo_id: "
        + val(ph["photo_id"])
        + " | is_primary: "
        + val(ph["is_primary"])
        + " | category: "
        + val(ph["category"])
        + " | document_type: "
        + val(ph["document_type"])
        + " | subtype: "
        + val(ph["subtype"])
        + " | local_image_path: "
        + val(ph["local_image_path"]),
        flush=True,
    )

print("== DUMP 7: PERSON ROWS AND FINGERPRINTS FOR RELATED PROFILES ==", flush=True)
for pid in [8381, 8378, 8380, 8379, 10193, 8606, 9071]:
    print_person_row(pid)
    print("  fingerprint: " + fingerprint(pid), flush=True)

print("== DUMP 8: RELATIONSHIPS FOR CONAWAY CHILDREN (8378, 8380, 8379, 10193) ==", flush=True)
for pid in [8378, 8380, 8379, 10193]:
    print_rels_for(pid)

print("== DUMP 9: FACTS ON 8381 (fact_id, fact_type, date_string) ==", flush=True)
facts_8381 = q("SELECT fact_id, fact_type, date_string FROM facts WHERE person_id=8381 ORDER BY fact_id")
print("FACTS_8381_COUNT: " + str(len(facts_8381)), flush=True)
for f in facts_8381:
    print(
        "  fact "
        + str(f["fact_id"])
        + " | fact_type: "
        + val(f["fact_type"])
        + " | date_string: "
        + val(f["date_string"]),
        flush=True,
    )

print("== DUMP 10: CONAWAY AND LIZZIE SEARCH ==", flush=True)
conaways = q(
    "SELECT person_id, name, birth_info, death_info "
    "FROM persons WHERE name LIKE '%Conaway%' ORDER BY person_id"
)
print("CONAWAY_MATCHES (" + str(len(conaways)) + "):", flush=True)
for r in conaways:
    print(
        "  "
        + str(r["person_id"])
        + " | "
        + val(r["name"])
        + " | birth_info: "
        + val(r["birth_info"])
        + " | death_info: "
        + val(r["death_info"]),
        flush=True,
    )

lizzies = q(
    "SELECT person_id, name, birth_info, death_info "
    "FROM persons WHERE name LIKE '%Lizzie%' ORDER BY person_id"
)
print("LIZZIE_MATCHES (" + str(len(lizzies)) + "):", flush=True)
for r in lizzies:
    print(
        "  "
        + str(r["person_id"])
        + " | "
        + val(r["name"])
        + " | birth_info: "
        + val(r["birth_info"])
        + " | death_info: "
        + val(r["death_info"]),
        flush=True,
    )

print("== DUMP 11: SOURCES 2737 AND 2738 ==", flush=True)
for sid in [2737, 2738]:
    srows = q("SELECT source_id, title, url, dataset FROM sources WHERE source_id=?", (sid,))
    if not srows:
        print("source " + str(sid) + ": NOT FOUND", flush=True)
    else:
        s = srows[0]
        print(
            "source "
            + str(s["source_id"])
            + " | title: "
            + val(s["title"])
            + " | url: "
            + val(s["url"])
            + " | dataset: "
            + val(s["dataset"]),
            flush=True,
        )

print("== DUMP 12: RELATIONSHIPS FOR PARENTS 8606 AND 9071 ==", flush=True)
for pid in [8606, 9071]:
    print_rels_for(pid)

print("== DUMP 13: LIVE NULL COUNTS ON JOIN/KEY COLUMNS ==", flush=True)
print("citations.source_id IS NULL: " + str(q("SELECT COUNT(*) c FROM citations WHERE source_id IS NULL")[0]["c"]), flush=True)
print("facts.place_id IS NULL: " + str(q("SELECT COUNT(*) c FROM facts WHERE place_id IS NULL")[0]["c"]), flush=True)
print("person_photos.photo_id IS NULL: " + str(q("SELECT COUNT(*) c FROM person_photos WHERE photo_id IS NULL")[0]["c"]), flush=True)

print("AUDIT COMPLETE", flush=True)
