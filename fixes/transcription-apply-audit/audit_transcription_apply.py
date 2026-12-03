import hashlib, json, os, sqlite3
from collections import Counter, defaultdict

DB = "preservation_output/genealogy_preservation.db"
PHOTOS_JSON = "frontend/public/api/photos.json"
PLAIN_PHOTO_TYPES = {"portrait", "group_photo", "photograph_other"}
TARGET_CATEGORIES = {"documents", "tombstones", "family_trees"}

con = sqlite3.connect("file:" + DB + "?mode=ro", uri=True)
con.row_factory = sqlite3.Row
cur = con.cursor()


def q(sql, args=()):
    return cur.execute(sql, args).fetchall()


def val(s):
    return "NULL" if s is None else str(s)


def one_line(s, limit=None):
    if s is None:
        return "NULL"
    t = str(s).replace("\r", " ").replace("\n", " ")
    if limit is not None and len(t) > limit:
        return t[:limit]
    return t


print("== SECTION 2B: SCHEMA DISCOVERY ==", flush=True)
photo_doc_tables = [
    "unified_photo_catalog",
    "photo_catalog",
    "document_records",
    "pages",
    "media_assets",
    "person_photos",
    "photo_surnames",
    "tombstone_cemetery_links",
    "asset_proposals",
]
existing_tables = set(
    r["name"] for r in q("SELECT name FROM sqlite_master WHERE type='table'")
)

for t in photo_doc_tables:
    if t not in existing_tables:
        print("TABLE " + t + ": MISSING", flush=True)
        continue
    cnt = q("SELECT COUNT(*) c FROM " + t)[0]["c"]
    print("TABLE " + t + " (" + str(cnt) + " rows):", flush=True)
    for col in q("PRAGMA table_info(" + t + ")"):
        print(
            "  col cid="
            + str(col["cid"])
            + " | name="
            + col["name"]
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
    idxs = q("PRAGMA index_list(" + t + ")")
    if idxs:
        for ix in idxs:
            icols = [ic["name"] for ic in q("PRAGMA index_info(" + ix["name"] + ")")]
            sql_row = q("SELECT sql FROM sqlite_master WHERE type='index' AND name=?", (ix["name"],))
            ix_sql = sql_row[0]["sql"] if sql_row else None
            print(
                "  index "
                + ix["name"]
                + " | unique="
                + str(ix["unique"])
                + " | origin="
                + val(ix["origin"])
                + " | cols="
                + json.dumps(icols)
                + " | sql="
                + val(ix_sql),
                flush=True,
            )
    else:
        print("  indexes: NONE", flush=True)

print("TEXT_POPULATION_SUMMARY:", flush=True)
for tbl, col in [
    ("unified_photo_catalog", "transcription"),
    ("photo_catalog", "transcript"),
    ("photo_catalog", "title_or_caption"),
    ("pages", "text_content"),
    ("document_records", "notes"),
]:
    total = q("SELECT COUNT(*) c FROM " + tbl)[0]["c"]
    non_null = q("SELECT COUNT(*) c FROM " + tbl + " WHERE " + col + " IS NOT NULL")[0]["c"]
    non_empty = q(
        "SELECT COUNT(*) c FROM " + tbl + " WHERE " + col + " IS NOT NULL AND TRIM(" + col + ") != ''"
    )[0]["c"]
    print(
        "  "
        + tbl
        + "."
        + col
        + ": total="
        + str(total)
        + " | non_null="
        + str(non_null)
        + " | non_empty="
        + str(non_empty),
        flush=True,
    )

print("LIVE_EXPORTER_MAPPING (pipeline/export/export_static_build_for_vercel.py):", flush=True)
print(
    "  transcription_text: unified_photo_catalog.transcription "
    "(lines 192, 269, 554, 569); if falsy in transcriptions/{pid}.json, falls back via source_url/slug "
    "to pages.text_content and pages.clean_html (lines 572-583), else synthetic template (lines 590-610). "
    "photo_catalog.transcript is NOT read by the exporter.",
    flush=True,
)
print(
    "  title_or_caption: COALESCE(photo_catalog.title_or_caption, unified_photo_catalog.subject_names, "
    "unified_photo_catalog.normalized_filename) in photos.json (line 265), surnames/{s}.json (line 190), "
    "and person/{id}.json (line 317); unified_photo_catalog.subject_names or normalized_filename "
    "(with pages.title override when non-'Mitsawokett*') in transcriptions/{pid}.json (lines 560, 579-580, 585); "
    "unified_photo_catalog.normalized_filename in cemeteries.json (line 807); pages.title and media_assets.caption "
    "in records/{fn}.json (lines 497, 502).",
    flush=True,
)
print(
    "  document_type: unified_photo_catalog.document_type "
    "(lines 191, 267, 319, 552, 561; fallback to category/'document' in transcriptions/{pid}.json line 561).",
    flush=True,
)
print(
    "  subtype: unified_photo_catalog.subtype (lines 268, 320, 327).",
    flush=True,
)
print(
    "  category: unified_photo_catalog.category (lines 164, 189, 264, 316, 550, 561).",
    flush=True,
)
print(
    "  subject_names: unified_photo_catalog.subject_names (lines 191, 266, 318, 551, 560, 807).",
    flush=True,
)

print("== SECTION 2C: MEDIA ATTACHMENT PATH & EXISTING PDF CHECK ==", flush=True)
print(
    "MEDIA_ASSETS_ATTACHMENT: media_assets (id, original_filename, local_path, caption, associated_page, wayback_url) "
    "has NO photo_id and NO person_id column. The exporter links media_assets exclusively to pages via "
    "media_assets.associated_page = pages.filename (lines 502, 650). "
    "Photo catalog records store their file path directly in unified_photo_catalog.local_image_path "
    "(and mirrored in photo_catalog.local_image_path), and attach to persons via person_photos(person_id, photo_id, "
    "confidence_score, is_primary) plus unified_photo_catalog.primary_person_id / photo_catalog.primary_person_id (lines 316, 321-324).",
    flush=True,
)
ma_pdfs = q(
    "SELECT * FROM media_assets WHERE LOWER(COALESCE(local_path, '')) LIKE '%pdf%' "
    "OR LOWER(COALESCE(original_filename, '')) LIKE '%pdf%'"
)
print("MEDIA_ASSETS_PDF_COUNT: " + str(len(ma_pdfs)), flush=True)
upc_pdfs = q(
    "SELECT * FROM unified_photo_catalog WHERE LOWER(COALESCE(local_image_path, '')) LIKE '%pdf%' "
    "OR LOWER(COALESCE(original_filename, '')) LIKE '%pdf%' "
    "OR LOWER(COALESCE(mime_type, '')) LIKE '%pdf%'"
)
print("UNIFIED_PHOTO_CATALOG_PDF_COUNT: " + str(len(upc_pdfs)), flush=True)
for r in upc_pdfs:
    d = dict(r)
    disk_path = os.path.join("frontend", "public", d["local_image_path"]) if d.get("local_image_path") else None
    exists = os.path.exists(disk_path) if disk_path else False
    pp = [dict(x) for x in q("SELECT * FROM person_photos WHERE photo_id=?", (d["photo_id"],))]
    pc = q("SELECT photo_id, title_or_caption, local_image_path, media_type, document_type, asset_type, subtype FROM photo_catalog WHERE photo_id=?", (d["photo_id"],))
    print("  UPC_PDF_ROW: " + json.dumps(d), flush=True)
    print("  UPC_PDF_PC_ROW: " + json.dumps([dict(x) for x in pc]), flush=True)
    print("  UPC_PDF_PERSON_PHOTOS: " + json.dumps(pp), flush=True)
    print("  UPC_PDF_ON_DISK: " + str(exists) + " (" + val(disk_path) + ")", flush=True)

print("== SECTION 2D: TARGET STATE ==", flush=True)
print(
    "TARGET_SELECTION_RULE: Read from frontend/public/api/photos.json where "
    "category IN ('documents', 'tombstones', 'family_trees') OR "
    "document_type NOT IN ('portrait', 'group_photo', 'photograph_other').",
    flush=True,
)
with open(PHOTOS_JSON, "r", encoding="utf-8") as fh:
    photos_json = json.load(fh)

target_ids = sorted(
    p["photo_id"]
    for p in photos_json
    if p.get("category") in TARGET_CATEGORIES or p.get("document_type") not in PLAIN_PHOTO_TYPES
)
print("TOTAL_PHOTOS_JSON: " + str(len(photos_json)), flush=True)
print("TARGET_IDS_COUNT: " + str(len(target_ids)), flush=True)

cat_counts = Counter()
state_counts = Counter()
missing_in_db = []

ph = ",".join("?" for _ in target_ids)
rows_by_id = {}
if target_ids:
    db_rows = q(
        "SELECT upc.photo_id, upc.document_type, upc.subtype, upc.category, "
        "upc.local_image_path, upc.sha256_hash, upc.transcription, "
        "COALESCE(pc.title_or_caption, upc.subject_names, upc.normalized_filename) AS title_or_caption "
        "FROM unified_photo_catalog upc "
        "LEFT JOIN photo_catalog pc ON pc.photo_id = upc.photo_id "
        "WHERE upc.photo_id IN (" + ph + ") ORDER BY upc.photo_id",
        tuple(target_ids),
    )
    rows_by_id = {r["photo_id"]: r for r in db_rows}

for pid in target_ids:
    r = rows_by_id.get(pid)
    if r is None:
        missing_in_db.append(pid)
        print(str(pid) + " | MISSING IN unified_photo_catalog", flush=True)
        continue
    cat_counts[r["category"]] += 1
    tr = r["transcription"]
    if tr is None:
        tstate = "NONE (len=0, md5=NONE)"
        state_counts["NONE"] += 1
    elif tr.strip() == "":
        md5_val = hashlib.md5(tr.encode("utf-8")).hexdigest()
        tstate = "EMPTY (len=" + str(len(tr)) + ", md5=" + md5_val + ")"
        state_counts["EMPTY"] += 1
    else:
        md5_val = hashlib.md5(tr.encode("utf-8")).hexdigest()
        tstate = "PRESENT (len=" + str(len(tr)) + ", md5=" + md5_val + ")"
        state_counts["PRESENT"] += 1
    print(
        str(r["photo_id"])
        + " | "
        + val(r["document_type"])
        + " | "
        + val(r["subtype"])
        + " | "
        + val(r["category"])
        + " | "
        + one_line(r["title_or_caption"], 60)
        + " | transcription: "
        + tstate,
        flush=True,
    )

print("TARGET_CATEGORY_BREAKDOWN: " + json.dumps(dict(sorted(cat_counts.items()))), flush=True)
print("TARGET_TRANSCRIPTION_STATE_BREAKDOWN: " + json.dumps(dict(sorted(state_counts.items()))), flush=True)
print("TARGET_MISSING_IN_DB: " + json.dumps(missing_in_db), flush=True)

print("== SECTION 2E: DUPLICATE-IMAGE CHECK AMONG TARGETS ==", flush=True)
by_path = defaultdict(list)
by_sha = defaultdict(list)
for pid in target_ids:
    r = rows_by_id.get(pid)
    if not r:
        continue
    if r["local_image_path"]:
        by_path[r["local_image_path"]].append(r)
    if r["sha256_hash"]:
        by_sha[r["sha256_hash"]].append(r)

dup_paths = {k: v for k, v in by_path.items() if len(v) > 1}
dup_shas = {k: v for k, v in by_sha.items() if len(v) > 1}
print("SHARED_LOCAL_IMAGE_PATH_GROUPS (" + str(len(dup_paths)) + "):", flush=True)
for path in sorted(dup_paths.keys()):
    grp = dup_paths[path]
    pids = [x["photo_id"] for x in grp]
    print("  path=" + path + " | count=" + str(len(grp)) + " | photo_ids=" + json.dumps(pids), flush=True)

print("SHARED_SHA256_GROUPS (" + str(len(dup_shas)) + "):", flush=True)
for sha in sorted(dup_shas.keys()):
    grp = dup_shas[sha]
    details = [
        {"photo_id": x["photo_id"], "category": x["category"], "local_image_path": x["local_image_path"]}
        for x in grp
    ]
    print("  sha256=" + sha + " | count=" + str(len(grp)) + " | members=" + json.dumps(details), flush=True)

print("== SECTION 2F: NULL/KEY COUNTS IN PHOTO/MEDIA TABLES ==", flush=True)
null_checks = [
    ("unified_photo_catalog", "photo_id"),
    ("unified_photo_catalog", "category"),
    ("unified_photo_catalog", "document_type"),
    ("unified_photo_catalog", "subtype"),
    ("unified_photo_catalog", "local_image_path"),
    ("unified_photo_catalog", "sha256_hash"),
    ("unified_photo_catalog", "canonical_photo_id"),
    ("unified_photo_catalog", "primary_person_id"),
    ("unified_photo_catalog", "source_url"),
    ("photo_catalog", "photo_id"),
    ("photo_catalog", "local_image_path"),
    ("photo_catalog", "primary_person_id"),
    ("photo_catalog", "title_or_caption"),
    ("person_photos", "person_id"),
    ("person_photos", "photo_id"),
    ("photo_surnames", "photo_id"),
    ("photo_surnames", "surname"),
    ("document_records", "doc_id"),
    ("document_records", "photo_id"),
    ("tombstone_cemetery_links", "photo_id"),
    ("tombstone_cemetery_links", "cemetery_id"),
    ("media_assets", "id"),
    ("media_assets", "local_path"),
    ("media_assets", "associated_page"),
    ("pages", "id"),
    ("pages", "filename"),
]
for tbl, col in null_checks:
    cnt = q("SELECT COUNT(*) c FROM " + tbl + " WHERE " + col + " IS NULL")[0]["c"]
    print("  " + tbl + "." + col + " IS NULL: " + str(cnt), flush=True)

print("== SECTION 2G: GLOBAL COUNTS ==", flush=True)
for t in [
    "persons",
    "facts",
    "citations",
    "relationships",
    "sources",
    "person_photos",
    "person_obituaries",
    "personas",
    "person_persona_links",
    "fact_quality_flags",
    "unified_photo_catalog",
    "photo_catalog",
    "media_assets",
    "document_records",
    "pages",
]:
    cnt = q("SELECT COUNT(*) c FROM " + t)[0]["c"]
    print(t + ": " + str(cnt), flush=True)

print("AUDIT COMPLETE", flush=True)
