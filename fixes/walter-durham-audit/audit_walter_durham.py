import hashlib, json, sqlite3, sys

DB = "preservation_output/genealogy_preservation.db"
con = sqlite3.connect("file:" + DB + "?mode=ro", uri=True)
con.row_factory = sqlite3.Row
cur = con.cursor()

US = "\x1f"
SUBJECTS = [963, 2588, 2590, 5032, 5101]
HARVEY_SET = {963, 2588, 2590}
ELIAS_SET = {5032, 5101}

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

print("== DUMP 1: SUBJECT PROFILES (963, 2588, 2590, 5032, 5101) ==", flush=True)
for pid in SUBJECTS:
    print("== PROFILE " + str(pid) + " ==", flush=True)
    rows = q(
        "SELECT person_id, name, source_page, birth_info, death_info, notes, dataset_source, "
        "first_name, middle_name, maiden_name, married_last_name, evidence_level, suffix "
        "FROM persons WHERE person_id=?",
        (pid,),
    )
    if not rows:
        print("PERSON " + str(pid) + ": NOT FOUND", flush=True)
        continue
    p = rows[0]
    for col in [
        "person_id", "name", "first_name", "middle_name", "maiden_name",
        "married_last_name", "suffix", "birth_info", "death_info", "notes",
        "dataset_source", "source_page", "evidence_level",
    ]:
        print("  " + col + ": " + val(p[col]), flush=True)
    fp = fingerprint(pid)
    print("  fingerprint: " + fp, flush=True)

    facts = q(
        "SELECT fact_id, fact_type, date_string, place_string, value_string "
        "FROM facts WHERE person_id=? ORDER BY fact_id",
        (pid,),
    )
    print("  FACTS (" + str(len(facts)) + "):", flush=True)
    if not facts:
        print("    <NONE>", flush=True)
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
    if not rels:
        print("    <NONE>", flush=True)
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
        "SELECT link_id, persona_id, status FROM person_persona_links WHERE person_id=? ORDER BY link_id",
        (pid,),
    )
    print("  PERSONA_LINKS (" + str(len(links)) + "):", flush=True)
    if not links:
        print("    <NONE>", flush=True)
    for lk in links:
        print(
            "    link "
            + str(lk["link_id"])
            + " | persona_id: "
            + str(lk["persona_id"])
            + " | status: "
            + val(lk["status"]),
            flush=True,
        )

    photos = q(
        "SELECT id, photo_id, is_primary FROM person_photos WHERE person_id=? ORDER BY id",
        (pid,),
    )
    print("  PERSON_PHOTOS (" + str(len(photos)) + "):", flush=True)
    if not photos:
        print("    <NONE>", flush=True)
    for ph in photos:
        print(
            "    row_id "
            + str(ph["id"])
            + " | photo_id: "
            + val(ph["photo_id"])
            + " | is_primary: "
            + val(ph["is_primary"]),
            flush=True,
        )

    print(
        "  SUMMARY_LINE: pid="
        + str(pid)
        + " | facts="
        + str(len(facts))
        + " | relationships="
        + str(len(rels))
        + " | photos="
        + str(len(photos))
        + " | fingerprint="
        + fp,
        flush=True,
    )

print("== DUMP 2: SHARED COUNTERPARTS (2+ SUBJECTS) ==", flush=True)
counterpart_map = {}
for pid in SUBJECTS:
    rels = q(
        "SELECT id, person_a_id, person_b_id, relationship_type FROM relationships "
        "WHERE person_a_id=? OR person_b_id=? ORDER BY id",
        (pid, pid),
    )
    for r in rels:
        other = r["person_b_id"] if r["person_a_id"] == pid else r["person_a_id"]
        counterpart_map.setdefault(other, {}).setdefault(pid, []).append(
            (r["id"], r["relationship_type"])
        )

shared_counterparts = sorted(
    other for other, by_subj in counterpart_map.items() if len(by_subj) >= 2
)
print("SHARED_COUNTERPARTS_COUNT: " + str(len(shared_counterparts)), flush=True)
cross_divide = []
for other in shared_counterparts:
    orows = q("SELECT name FROM persons WHERE person_id=?", (other,))
    oname = val(orows[0]["name"]) if orows else "NOT FOUND"
    subjs = sorted(counterpart_map[other].keys())
    in_harvey = any(s in HARVEY_SET for s in subjs)
    in_elias = any(s in ELIAS_SET for s in subjs)
    cross_tag = " [CROSS_HARVEY_ELIAS]" if (in_harvey and in_elias) else ""
    if in_harvey and in_elias:
        cross_divide.append(other)
    rel_details = {str(s): counterpart_map[other][s] for s in subjs}
    print(
        "  counterpart "
        + str(other)
        + " ("
        + oname
        + ") | subjects="
        + json.dumps(subjs)
        + " | rels="
        + json.dumps(rel_details)
        + cross_tag,
        flush=True,
    )
print("CROSS_HARVEY_ELIAS_COUNT: " + str(len(cross_divide)) + " " + json.dumps(cross_divide), flush=True)

print("== DUMP 3: NAME AND SOURCE FIELDS AS STORED ==", flush=True)
for pid in SUBJECTS:
    r = q(
        "SELECT first_name, middle_name, maiden_name, married_last_name, suffix, "
        "dataset_source, source_page, evidence_level "
        "FROM persons WHERE person_id=?",
        (pid,),
    )[0]
    print(
        "  "
        + str(pid)
        + " | first_name="
        + repr(r["first_name"])
        + " | middle_name="
        + repr(r["middle_name"])
        + " | maiden_name="
        + repr(r["maiden_name"])
        + " | married_last_name="
        + repr(r["married_last_name"])
        + " | suffix="
        + repr(r["suffix"])
        + " | dataset_source="
        + repr(r["dataset_source"])
        + " | source_page="
        + repr(r["source_page"])
        + " | evidence_level="
        + repr(r["evidence_level"]),
        flush=True,
    )

print("== DUMP 4: NAME SEARCH ==", flush=True)
q1 = q(
    "SELECT person_id, name, birth_info, death_info, dataset_source FROM persons "
    "WHERE name LIKE '%Walter%' AND (name LIKE '%Durham%' OR name LIKE '%Harvey%' OR name LIKE '%Elias%') "
    "ORDER BY person_id"
)
print("SEARCH_1_WALTER_WITH_DURHAM_HARVEY_ELIAS (" + str(len(q1)) + "):", flush=True)
for r in q1:
    print(
        "  " + str(r["person_id"]) + " | " + val(r["name"]) + " | birth_info: " + val(r["birth_info"])
        + " | death_info: " + val(r["death_info"]) + " | dataset_source: " + val(r["dataset_source"]),
        flush=True,
    )

q2 = q(
    "SELECT person_id, name, birth_info, death_info, dataset_source FROM persons "
    "WHERE name = 'Walter Harvey Jr' "
    "OR (name LIKE '%Walter%' AND (TRIM(COALESCE(married_last_name, '')) = '' AND TRIM(COALESCE(maiden_name, '')) = '')) "
    "ORDER BY person_id"
)
print("SEARCH_2_WALTER_HARVEY_JR_OR_MISSING_SURNAME (" + str(len(q2)) + "):", flush=True)
for r in q2:
    print(
        "  " + str(r["person_id"]) + " | " + val(r["name"]) + " | birth_info: " + val(r["birth_info"])
        + " | death_info: " + val(r["death_info"]) + " | dataset_source: " + val(r["dataset_source"]),
        flush=True,
    )

q3 = q(
    "SELECT person_id, name, birth_info, death_info, dataset_source FROM persons "
    "WHERE first_name = 'Walter' AND ("
    "name LIKE '%Durham%' OR COALESCE(maiden_name, '') LIKE '%Durham%' OR COALESCE(married_last_name, '') LIKE '%Durham%'"
    ") ORDER BY person_id"
)
print("SEARCH_3_FIRST_NAME_WALTER_SURNAME_DURHAM (" + str(len(q3)) + "):", flush=True)
for r in q3:
    print(
        "  " + str(r["person_id"]) + " | " + val(r["name"]) + " | birth_info: " + val(r["birth_info"])
        + " | death_info: " + val(r["death_info"]) + " | dataset_source: " + val(r["dataset_source"]),
        flush=True,
    )

print("== DUMP 5: DISTINCT SOURCES CITED BY SUBJECTS ==", flush=True)
ph = ",".join("?" for _ in SUBJECTS)
srcs = q(
    "SELECT DISTINCT s.source_id, s.title, s.url, s.dataset "
    "FROM citations c "
    "JOIN facts f ON f.fact_id = c.fact_id "
    "JOIN sources s ON s.source_id = c.source_id "
    "WHERE f.person_id IN (" + ph + ") "
    "ORDER BY s.source_id",
    tuple(SUBJECTS),
)
print("SOURCES_COUNT: " + str(len(srcs)), flush=True)
for s in srcs:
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

print("== DUMP 6: SCHEMA AND NULL COUNTS ==", flush=True)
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
for tbl, col in [
    ("citations", "source_id"),
    ("facts", "place_id"),
    ("person_photos", "photo_id"),
    ("relationships", "person_a_id"),
    ("relationships", "person_b_id"),
    ("personas", "source_id"),
]:
    cnt = q("SELECT COUNT(*) c FROM " + tbl + " WHERE " + col + " IS NULL")[0]["c"]
    print("  " + tbl + "." + col + " IS NULL: " + str(cnt), flush=True)

print("AUDIT COMPLETE", flush=True)
