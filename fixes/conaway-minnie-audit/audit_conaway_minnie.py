import hashlib, json, sqlite3, sys

DB = "preservation_output/genealogy_preservation.db"
con = sqlite3.connect("file:" + DB + "?mode=ro", uri=True)
con.row_factory = sqlite3.Row
cur = con.cursor()

US = "\x1f"

EXPECTED = {
    "persons": 3845,
    "facts": 25907,
    "citations": 35490,
    "relationships": 3913,
    "sources": 2719,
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


def dump_full_profile(pid):
    print("== PROFILE " + str(pid) + " ==", flush=True)
    if not print_person_row(pid):
        return
    print("  fingerprint: " + fingerprint(pid), flush=True)

    facts = q(
        "SELECT fact_id, fact_type, date_string, place_string, value_string "
        "FROM facts WHERE person_id=? ORDER BY fact_id",
        (pid,),
    )
    print("  FACTS (" + str(len(facts)) + "):", flush=True)
    for f in facts:
        print(
            "    fact "
            + str(f["fact_id"])
            + " | fact_type: "
            + val(f["fact_type"])
            + " | date_string: "
            + val(f["date_string"])
            + " | place_string: "
            + val(f["place_string"])
            + " | value_string: "
            + val(f["value_string"]),
            flush=True,
        )
        cits = q(
            "SELECT citation_id, source_id, evidence_text "
            "FROM citations WHERE fact_id=? ORDER BY citation_id",
            (f["fact_id"],),
        )
        for c in cits:
            print(
                "      cit "
                + str(c["citation_id"])
                + " | source_id: "
                + val(c["source_id"])
                + " | evidence_text: "
                + val(c["evidence_text"]),
                flush=True,
            )

    rels = q(
        "SELECT id, person_a_id, person_b_id, relationship_type, evidence_text, certainty "
        "FROM relationships WHERE person_a_id=? OR person_b_id=? ORDER BY id",
        (pid, pid),
    )
    print("  RELATIONSHIPS (" + str(len(rels)) + "):", flush=True)
    for r in rels:
        other = r["person_b_id"] if r["person_a_id"] == pid else r["person_a_id"]
        orows = q("SELECT name FROM persons WHERE person_id=?", (other,))
        oname = val(orows[0]["name"]) if orows else "NOT FOUND"
        print(
            "    rel "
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

    photos = q(
        "SELECT pp.id, pp.photo_id, pp.confidence_score, pp.is_primary, "
        "u.category, u.document_type, u.subtype, u.local_image_path "
        "FROM person_photos pp LEFT JOIN unified_photo_catalog u ON u.photo_id = pp.photo_id "
        "WHERE pp.person_id=? ORDER BY pp.id",
        (pid,),
    )
    print("  PERSON_PHOTOS (" + str(len(photos)) + "): " + json.dumps([dict(x) for x in photos]), flush=True)


print("== BASELINE ==", flush=True)
mismatches = []
for t, exp in EXPECTED.items():
    actual = q("SELECT COUNT(*) c FROM " + t)[0]["c"]
    if actual != exp:
        mismatches.append((t, actual, exp))
    print(t + ": " + str(actual), flush=True)
if mismatches:
    print("BASELINE MISMATCH: " + json.dumps([{"table": t, "actual": a, "expected": e} for t, a, e in mismatches]), flush=True)
    sys.exit(1)
print("BASELINE OK", flush=True)

print("== DUMP 1: CONAWAY FAMILY ROWS (8378, 8380, 8379, 10193) ==", flush=True)
for pid in [8378, 8380, 8379, 10193]:
    dump_full_profile(pid)

print("== DUMP 2: CONAWAY BYSTANDERS AND NAME SEARCH ==", flush=True)
for pid in [6674, 9394, 10009, 10203]:
    print_person_row(pid)
    print("  fingerprint: " + fingerprint(pid), flush=True)

name_hits = q(
    "SELECT person_id, name, birth_info, death_info, dataset_source "
    "FROM persons "
    "WHERE name LIKE '%Conaway%' OR name LIKE '%Conoway%' OR name LIKE '%Lizzie%' "
    "ORDER BY person_id"
)
print("NAME_SEARCH_MATCHES (" + str(len(name_hits)) + "):", flush=True)
for r in name_hits:
    print(
        "  "
        + str(r["person_id"])
        + " | "
        + val(r["name"])
        + " | birth_info: "
        + val(r["birth_info"])
        + " | death_info: "
        + val(r["death_info"])
        + " | dataset_source: "
        + val(r["dataset_source"]),
        flush=True,
    )

print("== DUMP 3: STORED EVIDENCE NAMING MOTHER FOR CONAWAY FAMILY (8378, 8380, 8379, 10193) ==", flush=True)
target_ids = [8378, 8380, 8379, 10193]
ph = ",".join("?" for _ in target_ids)
fact_hits = q(
    "SELECT fact_id, person_id, fact_type, date_string, value_string "
    "FROM facts "
    "WHERE person_id IN (" + ph + ") "
    "AND (LOWER(COALESCE(value_string, '')) LIKE '%lizzie%' OR LOWER(COALESCE(value_string, '')) LIKE '%mary%') "
    "ORDER BY person_id, fact_id",
    tuple(target_ids),
)
print("FACT_VALUE_HITS (" + str(len(fact_hits)) + "):", flush=True)
for fh in fact_hits:
    print(
        "  person "
        + str(fh["person_id"])
        + " | fact_id "
        + str(fh["fact_id"])
        + " | "
        + val(fh["fact_type"])
        + " | date: "
        + val(fh["date_string"])
        + " | value_string: "
        + val(fh["value_string"]),
        flush=True,
    )

cit_hits = q(
    "SELECT c.citation_id, c.fact_id, f.person_id, c.source_id, c.evidence_text "
    "FROM citations c JOIN facts f ON f.fact_id = c.fact_id "
    "WHERE f.person_id IN (" + ph + ") "
    "AND (LOWER(COALESCE(c.evidence_text, '')) LIKE '%lizzie%' OR LOWER(COALESCE(c.evidence_text, '')) LIKE '%mary%') "
    "ORDER BY f.person_id, c.citation_id",
    tuple(target_ids),
)
print("CITATION_EVIDENCE_HITS (" + str(len(cit_hits)) + "):", flush=True)
for ch in cit_hits:
    print(
        "  person "
        + str(ch["person_id"])
        + " | fact_id "
        + str(ch["fact_id"])
        + " | citation_id "
        + str(ch["citation_id"])
        + " | source_id: "
        + val(ch["source_id"])
        + " | evidence_text: "
        + val(ch["evidence_text"]),
        flush=True,
    )

cited_sources = q(
    "SELECT DISTINCT s.source_id, s.title, s.url, s.dataset "
    "FROM citations c "
    "JOIN facts f ON f.fact_id = c.fact_id "
    "JOIN sources s ON s.source_id = c.source_id "
    "WHERE f.person_id IN (" + ph + ") "
    "ORDER BY s.source_id",
    tuple(target_ids),
)
print("CITED_SOURCES_FOR_CONAWAY_FAMILY (" + str(len(cited_sources)) + "):", flush=True)
for s in cited_sources:
    print(
        "  source_id "
        + str(s["source_id"])
        + " | title: "
        + val(s["title"])
        + " | url: "
        + val(s["url"])
        + " | dataset: "
        + val(s["dataset"]),
        flush=True,
    )

print("== DUMP 4: MINNIE DICKERSON (9071) AND RELATED PROFILES (8606, 8382) ==", flush=True)
dump_full_profile(9071)
for pid in [8606, 8382]:
    print("== RELATED PERSON " + str(pid) + " ==", flush=True)
    print_person_row(pid)
    print("  fingerprint: " + fingerprint(pid), flush=True)

print("== DUMP 5: SCHEMA AND NULL COUNTS ==", flush=True)
for t in ["persons", "facts", "citations", "relationships", "sources"]:
    cols = q("PRAGMA table_info(" + t + ")")
    print("TABLE " + t + " (" + str(len(cols)) + " columns):", flush=True)
    for col in cols:
        print(
            "  cid="
            + str(col["cid"])
            + " | name="
            + str(col["name"])
            + " | type="
            + val(col["type"])
            + " | notnull="
            + str(col["notnull"])
            + " | default="
            + val(col["dflt_value"])
            + " | pk="
            + str(col["pk"]),
            flush=True,
        )

print("NULL_COUNTS:", flush=True)
null_checks = [
    ("citations", "source_id"),
    ("facts", "place_id"),
    ("person_photos", "photo_id"),
    ("relationships", "person_a_id"),
    ("relationships", "person_b_id"),
    ("personas", "source_id"),
]
for tbl, col in null_checks:
    cnt = q("SELECT COUNT(*) c FROM " + tbl + " WHERE " + col + " IS NULL")[0]["c"]
    print("  " + tbl + "." + col + " IS NULL: " + str(cnt), flush=True)

print("AUDIT COMPLETE", flush=True)
