#!/usr/bin/env python3
"""Harness for taxonomy-migration-1.

Builds a mock DB mirroring the live schema (column sets from the
chore/transcription-apply-audit schema dump; EVERY live constraint
mirrored: persons.name UNIQUE, relationships UNIQUE(person_a_id,
person_b_id, relationship_type), person_persona_links UNIQUE(persona_id,
person_id), document_records UNIQUE(photo_id), pages UNIQUE(filename),
photo_surnames PRIMARY KEY (photo_id, surname), person_photos.is_primary
NOT NULL, and — the constraint the first build's mock missed, whose
absence let a green harness ship an apply that aborted live —
unified_photo_catalog.category CHECK(category IN ('people', 'documents',
'family_trees', 'tombstones'))). The two catalogs are built at full size
(2,886 rows each) from the SHIPPED spec's armed pre values, so the mock
carries the live NULL shapes exactly as they occur in the register (photo
3708's NULL photo_catalog document_type/subtype; upc transcription
NULL/empty split; 132 empty sha256_hash values). A second mock variant
carries an ADDITIONAL unexpected CHECK on unified_photo_catalog.subtype
to prove the apply's constraint pre-flight aborts naming it. A TEMP COPY of the spec is then re-armed
from the mock's own rows and its entry digests recomputed; the re-armed
values must equal the shipped ones (the shipped JSON is never modified
and stays byte-identical with the live-armed values).

PRISTINE-TREE RULE: the apply under test is never the build-dir copy. The
harness assembles a working tree from the branch contents alone
(fixes/taxonomy-migration-1/ package files) and runs THAT copy, once with
the re-armed temp spec and once bare (no --spec: the apply's default spec
is the one beside it in the tree), exactly as a bare runner in a checkout
would. Negative control: set HARNESS_OMIT_FILE=<filename> (e.g.
apply_taxonomy_migration_1.py) to leave one required package file out of
the pristine tree; the harness must then FAIL.
"""
import hashlib, json, os, shutil, sqlite3, subprocess, sys, tempfile
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC_PATH = os.path.join(HERE, "taxonomy_migration_1_spec.json")
PACKAGE_FILES = ("apply_taxonomy_migration_1.py",
                 "taxonomy_migration_1_spec.json",
                 "harness_taxonomy_migration_1.py", "SPEC.md")

def assemble_pristine(root):
    pkg_dst = os.path.join(root, "fixes", "taxonomy-migration-1")
    os.makedirs(pkg_dst)
    omit = os.environ.get("HARNESS_OMIT_FILE")
    for f in PACKAGE_FILES:
        if omit and f == omit:
            print("NEGATIVE CONTROL: omitting %s from the pristine tree" % f)
            continue
        shutil.copy2(os.path.join(HERE, f), os.path.join(pkg_dst, f))
    return os.path.join(pkg_dst, "apply_taxonomy_migration_1.py")

CHECKS = []
def check(name, ok, detail=""):
    CHECKS.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + ((" — " + detail) if detail else ""))

SCHEMA = """
CREATE TABLE persons (person_id INTEGER PRIMARY KEY, name TEXT UNIQUE, source_page TEXT,
  birth_info TEXT, death_info TEXT, notes TEXT, dataset_source TEXT DEFAULT 'lynncjackson',
  first_name TEXT, middle_name TEXT, maiden_name TEXT, married_last_name TEXT,
  evidence_level INTEGER DEFAULT 1, suffix TEXT);
CREATE TABLE facts (fact_id INTEGER PRIMARY KEY, person_id INTEGER, fact_type TEXT NOT NULL,
  date_string TEXT, place_string TEXT, value_string TEXT, place_id INTEGER);
CREATE TABLE citations (citation_id INTEGER PRIMARY KEY, fact_id INTEGER, source_id INTEGER,
  evidence_text TEXT);
CREATE TABLE relationships (id INTEGER PRIMARY KEY, person_a_id INTEGER, person_b_id INTEGER,
  relationship_type TEXT, evidence_text TEXT, certainty TEXT DEFAULT 'confirmed',
  UNIQUE(person_a_id, person_b_id, relationship_type));
CREATE TABLE sources (source_id INTEGER PRIMARY KEY, title TEXT, url TEXT, dataset TEXT);
CREATE TABLE person_photos (id INTEGER PRIMARY KEY, person_id INTEGER, photo_id INTEGER,
  confidence_score REAL DEFAULT 1.0, is_primary INTEGER NOT NULL DEFAULT 0);
CREATE TABLE person_obituaries (id INTEGER PRIMARY KEY, person_id INTEGER, photo_id INTEGER);
CREATE TABLE personas (persona_id INTEGER PRIMARY KEY, source_id INTEGER, citation_id INTEGER,
  name_as_recorded TEXT, recorded_text TEXT, created_by TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE person_persona_links (link_id INTEGER PRIMARY KEY, persona_id INTEGER NOT NULL,
  person_id INTEGER NOT NULL, status TEXT NOT NULL, rationale TEXT, decided_in TEXT,
  decided_at TEXT, UNIQUE(persona_id, person_id));
CREATE TABLE unified_photo_catalog (photo_id INTEGER PRIMARY KEY,
  category TEXT CHECK(category IN ('people', 'documents', 'family_trees', 'tombstones')),
  normalized_filename TEXT NOT NULL, original_filename TEXT NOT NULL,
  local_image_path TEXT NOT NULL, sha256_hash TEXT NOT NULL, file_size_bytes INTEGER,
  mime_type TEXT, subject_names TEXT, surname TEXT, given_names TEXT, approximate_year TEXT,
  document_type TEXT, dataset_source TEXT, source_url TEXT, duplicate_cluster_id TEXT,
  is_primary_copy INTEGER DEFAULT 1, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  canonical_photo_id INTEGER, dedup_type TEXT DEFAULT 'canonical', asset_type TEXT,
  subtype TEXT, confidence_score REAL DEFAULT 1.0, contains_face INTEGER DEFAULT 0,
  face_context TEXT DEFAULT 'none', routing_target TEXT, transcription TEXT,
  dates_mentioned TEXT, flag_for_human_review INTEGER DEFAULT 0, primary_person_id INTEGER,
  primary_person_name TEXT);
CREATE TABLE photo_catalog (photo_id INTEGER PRIMARY KEY, title_or_caption TEXT,
  subject_names TEXT, maiden_name TEXT, married_surname TEXT, location TEXT,
  approximate_year TEXT, local_image_path TEXT, source_url TEXT, dataset_source TEXT,
  media_type TEXT, transcript TEXT, document_type TEXT, extracted_entities TEXT,
  transcription_confidence REAL, asset_type TEXT, subtype TEXT,
  confidence_score REAL DEFAULT 1.0, contains_face INTEGER DEFAULT 0,
  face_context TEXT DEFAULT 'none', routing_target TEXT, dates_mentioned TEXT,
  flag_for_human_review INTEGER DEFAULT 0, primary_person_id INTEGER,
  primary_person_name TEXT);
CREATE TABLE document_records (doc_id INTEGER PRIMARY KEY, photo_id INTEGER NOT NULL UNIQUE,
  doc_typology TEXT NOT NULL, title TEXT, record_date TEXT, notes TEXT);
CREATE TABLE pages (id INTEGER PRIMARY KEY, filename TEXT UNIQUE, title TEXT,
  clean_html TEXT, text_content TEXT, wayback_url TEXT, timestamp TEXT);
CREATE TABLE media_assets (id INTEGER PRIMARY KEY, original_filename TEXT, local_path TEXT,
  caption TEXT, associated_page TEXT, wayback_url TEXT);
CREATE TABLE photo_surnames (photo_id INTEGER NOT NULL, surname TEXT NOT NULL,
  is_primary BOOLEAN DEFAULT 0, PRIMARY KEY (photo_id, surname));
CREATE TABLE tombstone_cemetery_links (photo_id INTEGER PRIMARY KEY, cemetery_id INTEGER NOT NULL);
"""

# Variant schema for the pre-flight proof: the SAME mock, plus an
# additional unexpected CHECK on unified_photo_catalog.subtype that no
# armed post value satisfies. The apply must abort in pre-flight naming
# that constraint. (The anchor string is unique to the upc definition:
# photo_catalog breaks the line after "subtype TEXT," instead.)
SCHEMA_VARIANT_SUBTYPE_CHECK = SCHEMA.replace(
    "asset_type TEXT,\n  subtype TEXT, confidence_score REAL DEFAULT 1.0, "
    "contains_face INTEGER DEFAULT 0,\n  face_context TEXT DEFAULT 'none', "
    "routing_target TEXT, transcription TEXT,",
    "asset_type TEXT,\n  subtype TEXT CHECK(subtype IN ('a','b')), "
    "confidence_score REAL DEFAULT 1.0, contains_face INTEGER DEFAULT 0,\n"
    "  face_context TEXT DEFAULT 'none', routing_target TEXT, "
    "transcription TEXT,")
assert SCHEMA_VARIANT_SUBTYPE_CHECK != SCHEMA

def build_mock(db_path, spec, schema=SCHEMA, upc_subtype_fill=None):
    if os.path.exists(db_path):
        os.remove(db_path)
    con = sqlite3.connect(db_path)
    cur = con.cursor()
    cur.executescript(schema)
    base = spec["baseline_counts"]
    cur.executemany("INSERT INTO persons (person_id, name) VALUES (?, ?)",
                    [(i, "Mock Person %d" % i) for i in range(1, base["persons"] + 1)])
    cur.executemany("INSERT INTO facts (fact_id, person_id, fact_type) VALUES (?, 1, 'Name')",
                    [(i,) for i in range(1, base["facts"] + 1)])
    cur.executemany("INSERT INTO citations (citation_id, fact_id, source_id) VALUES (?, 1, 1)",
                    [(i,) for i in range(1, base["citations"] + 1)])
    cur.executemany("INSERT INTO relationships (id, person_a_id, person_b_id, relationship_type) "
                    "VALUES (?, ?, ?, 'child_of')",
                    [(i, i, i + 1000000) for i in range(1, base["relationships"] + 1)])
    cur.executemany("INSERT INTO sources (source_id, title) VALUES (?, 'Mock Source')",
                    [(i,) for i in range(1, base["sources"] + 1)])
    cur.executemany("INSERT INTO person_photos (id, person_id, photo_id, is_primary) "
                    "VALUES (?, 1, 1, 0)",
                    [(i,) for i in range(1, base["person_photos"] + 1)])
    cur.executemany("INSERT INTO person_obituaries (id, person_id) VALUES (?, 1)",
                    [(i,) for i in range(1, base["person_obituaries"] + 1)])
    cur.executemany("INSERT INTO personas (persona_id, created_by, created_at) "
                    "VALUES (?, 'harness', '2026-12-04')",
                    [(i,) for i in range(1, base["personas"] + 1)])
    cur.executemany("INSERT INTO person_persona_links (link_id, persona_id, person_id, status) "
                    "VALUES (?, ?, ?, 'accepted')",
                    [(i, i, i) for i in range(1, base["person_persona_links"] + 1)])

    entries = {e["photo_id"]: e for e in
               spec["records"] + spec["already_at_post_state"]}
    for x in spec["excluded_ruled9"]:
        entries[x["photo_id"]] = {"upc_pre": x["upc_pre"], "pc_pre": x["pc_pre"]}
    titles = {tf["photo_id"]: tf["pre_title"]
              for tf in spec["title_fixes"] + spec["title_fixes_deferred"]}
    assert len(entries) == base["unified_photo_catalog"] == 2886
    pids = sorted(entries)
    # Live transcription shapes: 891 non-empty, 11 empty, the rest NULL.
    text_pids = set(pids[:891])
    empty_pids = set(pids[891:902])
    upc_rows, pc_rows = [], []
    for n, pid in enumerate(pids):
        e = entries[pid]
        tr = ("MOCK TRANSCRIPTION %d" % pid) if pid in text_pids else \
             ("" if pid in empty_pids else None)
        sha = "" if n < 132 else "x" * 64  # live shape: 132 empty hashes
        title = titles.get(pid, "Mock title %d" % pid)
        upc_rows.append((pid, e["upc_pre"]["category"], "mock_%d.jpg" % pid,
                         "mock_%d.jpg" % pid, "assets/mock/%d.jpg" % pid, sha,
                         e["upc_pre"]["document_type"],
                         e["upc_pre"]["subtype"] if upc_subtype_fill is None
                         else upc_subtype_fill,
                         title, tr))
        pc_rows.append((pid, title, e["pc_pre"]["document_type"],
                        e["pc_pre"]["subtype"], tr))
    cur.executemany("INSERT INTO unified_photo_catalog (photo_id, category, "
                    "normalized_filename, original_filename, local_image_path, "
                    "sha256_hash, document_type, subtype, subject_names, "
                    "transcription) VALUES (?,?,?,?,?,?,?,?,?,?)", upc_rows)
    cur.executemany("INSERT INTO photo_catalog (photo_id, title_or_caption, "
                    "document_type, subtype, transcript) VALUES (?,?,?,?,?)", pc_rows)
    con.commit()
    con.close()

def rearm_from_mock(db_path, spec):
    """Re-arm a temp spec copy from the mock's own rows; recompute digests.
    Returns the temp spec dict. The shipped JSON is never touched."""
    con = sqlite3.connect(db_path)
    upc = {r[0]: r[1:] for r in con.execute(
        "SELECT photo_id, document_type, subtype, category "
        "FROM unified_photo_catalog").fetchall()}  # fetchall before reuse
    pc = {r[0]: r[1:] for r in con.execute(
        "SELECT photo_id, document_type, subtype FROM photo_catalog").fetchall()}
    titles = {r[0]: r[1] for r in con.execute(
        "SELECT photo_id, title_or_caption FROM photo_catalog").fetchall()}
    con.close()
    mspec = json.loads(json.dumps(spec))
    def fix(e):
        u, p = upc[e["photo_id"]], pc[e["photo_id"]]
        e["upc_pre"] = {"document_type": u[0], "subtype": u[1], "category": u[2]}
        e["pc_pre"] = {"document_type": p[0], "subtype": p[1]}
        slim = {k: v for k, v in e.items() if k != "entry_digest"}
        e["entry_digest"] = hashlib.sha256(json.dumps(
            slim, sort_keys=True, ensure_ascii=False,
            separators=(",", ":")).encode("utf-8")).hexdigest()
    for e in mspec["records"] + mspec["already_at_post_state"]:
        fix(e)
    for x in mspec["excluded_ruled9"]:
        u, p = upc[x["photo_id"]], pc[x["photo_id"]]
        x["upc_pre"] = {"document_type": u[0], "subtype": u[1], "category": u[2]}
        x["pc_pre"] = {"document_type": p[0], "subtype": p[1]}
    for tf in mspec["title_fixes"] + mspec["title_fixes_deferred"]:
        tf["pre_title"] = titles[tf["photo_id"]]
        slim = {k: v for k, v in tf.items() if k != "entry_digest"}
        tf["entry_digest"] = hashlib.sha256(json.dumps(
            slim, sort_keys=True, ensure_ascii=False,
            separators=(",", ":")).encode("utf-8")).hexdigest()
    return mspec

def classification_fingerprint(db_path):
    con = sqlite3.connect(db_path)
    urows = con.execute("SELECT photo_id, document_type, subtype, category "
                        "FROM unified_photo_catalog ORDER BY photo_id").fetchall()
    prows = con.execute("SELECT photo_id, document_type, subtype "
                        "FROM photo_catalog ORDER BY photo_id").fetchall()
    con.close()
    h = hashlib.sha256()
    for r in urows:
        h.update(("U%r\n" % (r,)).encode("utf-8"))
    for r in prows:
        h.update(("P%r\n" % (r,)).encode("utf-8"))
    return h.hexdigest()

def transcription_fingerprint(db_path):
    con = sqlite3.connect(db_path)
    rows = con.execute("SELECT photo_id, transcription FROM unified_photo_catalog "
                       "ORDER BY photo_id").fetchall()
    con.close()
    h = hashlib.md5()
    for pid, tr in rows:
        tag = "NONE" if (tr is None or tr == "") else \
            hashlib.md5(tr.encode("utf-8")).hexdigest()
        h.update(("%d:%s\n" % (pid, tag)).encode("utf-8"))
    return h.hexdigest()

def run_apply(apply_path, db, spec_path=None):
    cmd = [sys.executable, apply_path, "--db", db]
    if spec_path:
        cmd += ["--spec", spec_path]
    return subprocess.run(cmd, capture_output=True, text=True)

def main():
    spec = json.load(open(SPEC_PATH, encoding="utf-8"))
    shipped_md5 = hashlib.md5(open(SPEC_PATH, "rb").read()).hexdigest()
    check("spec shape: 2877 migrated (records + already) / 9 excluded / 72 armed titles / 0 deferred",
          len(spec["records"]) + len(spec["already_at_post_state"]) == 2877
          and len(spec["excluded_ruled9"]) == 9 and len(spec["title_fixes"]) == 72
          and len(spec["title_fixes_deferred"]) == 0
          and all(tf.get("post_title") and tf.get("arming_status") == "ARMED"
                  for tf in spec["title_fixes"]),
          "%d/%d/%d/%d/%d" % (len(spec["records"]),
                              len(spec["already_at_post_state"]),
                              len(spec["excluded_ruled9"]),
                              len(spec["title_fixes"]),
                              len(spec["title_fixes_deferred"])))
    all_migrated = spec["records"] + spec["already_at_post_state"]
    check("every armed upc post category equals bucket_table[canonical category]",
          len(spec["bucket_table"]) == 77
          and all(e["upc_post"]["category"] == spec["bucket_table"][e["category"]]
                  and e["upc_post"]["document_type"] == e["category"]
                  and e["upc_post"]["subtype"] == e["category"]
                  and e["pc_post"] == {"document_type": e["category"],
                                       "subtype": e["category"]}
                  for e in all_migrated),
          "bucket_table=%d entries" % len(spec["bucket_table"]))
    moves = Counter((e["upc_pre"]["category"], e["upc_post"]["category"])
                    for e in all_migrated
                    if e["upc_pre"]["category"] != e["upc_post"]["category"])
    stored_moves = {"%s->%s" % k: v for k, v in moves.items()}
    check("bucket-move counts computed from the armed entries match the SPEC table",
          stored_moves == spec["bucket_moves"]["by_pair"]
          and sum(moves.values()) == spec["bucket_moves"]["total"],
          "total=%d" % sum(moves.values()))
    n_differ = sum(1 for e in spec["records"] + spec["already_at_post_state"]
                   + spec["excluded_ruled9"]
                   if (e["upc_pre"]["document_type"], e["upc_pre"]["subtype"])
                   != (e["pc_pre"]["document_type"], e["pc_pre"]["subtype"]))
    check("spec carries the live cross-catalog disagreement shape (783 rows differ)",
          n_differ == 783, str(n_differ))

    tmp = tempfile.mkdtemp(prefix="harness_tax1_")
    pristine_apply = assemble_pristine(os.path.join(tmp, "pristine"))
    check("pristine tree assembled with all package files",
          all(os.path.exists(os.path.join(tmp, "pristine", "fixes",
                                          "taxonomy-migration-1", f))
              for f in PACKAGE_FILES))

    db = os.path.join(tmp, "mock.db")
    build_mock(db, spec)
    con = sqlite3.connect(db)
    n_upc = con.execute("SELECT COUNT(*) FROM unified_photo_catalog").fetchone()[0]
    n_pc = con.execute("SELECT COUNT(*) FROM photo_catalog").fetchone()[0]
    n_ne = con.execute("SELECT COUNT(*) FROM unified_photo_catalog WHERE "
                       "transcription IS NOT NULL AND transcription <> ''").fetchone()[0]
    null3708 = con.execute("SELECT document_type, subtype FROM photo_catalog "
                           "WHERE photo_id=3708").fetchone()
    con.close()
    check("mock catalogs at full size (2886 / 2886)", n_upc == 2886 and n_pc == 2886,
          "%d/%d" % (n_upc, n_pc))
    check("mock non-empty transcriptions = 891 (live shape)", n_ne == 891, str(n_ne))
    check("mock carries photo 3708's live NULL pc values", null3708 == (None, None),
          repr(null3708))

    mspec = rearm_from_mock(db, spec)
    check("re-armed pre values + digests match the shipped spec exactly",
          mspec["records"] == spec["records"]
          and mspec["already_at_post_state"] == spec["already_at_post_state"]
          and mspec["excluded_ruled9"] == spec["excluded_ruled9"]
          and mspec["title_fixes"] == spec["title_fixes"]
          and mspec["title_fixes_deferred"] == spec["title_fixes_deferred"])
    check("shipped spec JSON unmodified by re-arm",
          hashlib.md5(open(SPEC_PATH, "rb").read()).hexdigest() == shipped_md5)
    mspec_path = os.path.join(tmp, "spec_mock.json")
    json.dump(mspec, open(mspec_path, "w"), ensure_ascii=False)

    fp_class_pre = classification_fingerprint(db)
    fp_tr_pre = transcription_fingerprint(db)
    expected_line = ("APPLIED. %d records updated (%d already at post state), "
                     "%d titles corrected, %d title fixes deferred"
                     % (len(spec["records"]), len(spec["already_at_post_state"]),
                        len(spec["title_fixes"]),
                        len(spec["title_fixes_deferred"])))
    res = run_apply(pristine_apply, db, mspec_path)
    check("apply exits 0", res.returncode == 0,
          (res.stdout.strip().splitlines() or [res.stderr[-300:]])[-1])
    check("APPLIED line matches the SPEC prediction exactly",
          expected_line in res.stdout, res.stdout.strip().splitlines()[-1]
          if res.stdout else "")
    check("apply pre-flight engaged the mock's live category CHECK",
          "Pre-flight: unified_photo_catalog armed post values validated "
          "against the live CHECK constraint(s) on category." in res.stdout,
          next((ln for ln in res.stdout.splitlines()
                if ln.startswith("Pre-flight")), "no pre-flight line"))

    con = sqlite3.connect(db)
    bad = [e["photo_id"] for e in all_migrated
           if tuple(con.execute("SELECT document_type, subtype, category "
                                "FROM unified_photo_catalog WHERE photo_id=?",
                                (e["photo_id"],)).fetchone())
           != (e["upc_post"]["document_type"], e["upc_post"]["subtype"],
               e["upc_post"]["category"])]
    check("all 2877 records at post values in unified_photo_catalog "
          "(incl. bucket categories)", not bad, str(bad[:5]))
    bad = [e["photo_id"] for e in all_migrated
           if tuple(con.execute("SELECT document_type, subtype FROM photo_catalog "
                                "WHERE photo_id=?", (e["photo_id"],)).fetchone())
           != (e["pc_post"]["document_type"], e["pc_post"]["subtype"])]
    check("all 2877 records at post values in photo_catalog", not bad, str(bad[:5]))
    dist_live = dict(con.execute("SELECT category, COUNT(*) FROM "
                                 "unified_photo_catalog GROUP BY category").fetchall())
    dist_want = Counter([e["upc_post"]["category"] for e in all_migrated]
                        + [x["upc_pre"]["category"]
                           for x in spec["excluded_ruled9"]])
    check("post-apply bucket distribution matches the SPEC (bucket moves landed)",
          dist_live == dict(dist_want), str(dist_live))
    bad = [x["photo_id"] for x in spec["excluded_ruled9"]
           if tuple(con.execute("SELECT document_type, subtype, category "
                                "FROM unified_photo_catalog WHERE photo_id=?",
                                (x["photo_id"],)).fetchone())
           != (x["upc_pre"]["document_type"], x["upc_pre"]["subtype"], x["upc_pre"]["category"])
           or tuple(con.execute("SELECT document_type, subtype FROM photo_catalog "
                                "WHERE photo_id=?", (x["photo_id"],)).fetchone())
           != (x["pc_pre"]["document_type"], x["pc_pre"]["subtype"])]
    check("all 9 RULED9 records byte-identical (excluded, untouched)", not bad, str(bad))
    bad = [tf["photo_id"] for tf in spec["title_fixes"]
           if con.execute("SELECT title_or_caption FROM photo_catalog WHERE photo_id=?",
                          (tf["photo_id"],)).fetchone()[0] != tf["post_title"]]
    check("all 72 armed title fixes at their post titles in photo_catalog",
          not bad, str(bad[:5]))
    bad = [tf["photo_id"] for tf in spec["title_fixes_deferred"]
           if con.execute("SELECT title_or_caption FROM photo_catalog WHERE photo_id=?",
                          (tf["photo_id"],)).fetchone()[0] != tf["pre_title"]]
    check("deferred title fixes (0 in this build) still at pre titles",
          not bad, str(bad[:5]))
    v3708 = con.execute("SELECT document_type, subtype FROM photo_catalog "
                        "WHERE photo_id=3708").fetchone()
    e3708 = next(e for e in all_migrated if e["photo_id"] == 3708)
    want3708 = (e3708["pc_post"]["document_type"], e3708["pc_post"]["subtype"])
    check("photo 3708 NULL pc values migrated to its category",
          v3708 == want3708, repr(v3708))
    post_ne = con.execute("SELECT COUNT(*) FROM unified_photo_catalog WHERE "
                          "transcription IS NOT NULL AND transcription <> ''").fetchone()[0]
    con.close()
    check("non-empty transcriptions unchanged (891)", post_ne == 891, str(post_ne))
    check("transcription fingerprint unchanged by apply",
          transcription_fingerprint(db) == fp_tr_pre)
    fp_class_post = classification_fingerprint(db)
    check("classification fingerprint changed by apply", fp_class_post != fp_class_pre)

    res2 = run_apply(pristine_apply, db, mspec_path)
    check("re-run exits 0 (idempotent)", res2.returncode == 0, res2.stdout.strip()[-120:])
    check("re-run reports ALREADY APPLIED", "ALREADY APPLIED" in res2.stdout)
    check("re-run changed nothing", classification_fingerprint(db) == fp_class_post)

    # Bare-runner run: pristine apply, NO --spec (default = spec beside the
    # script in the pristine tree), on a fresh copy of the pre-state mock.
    db_bare = os.path.join(tmp, "mock_bare.db")
    build_mock(db_bare, spec)
    resb = run_apply(pristine_apply, db_bare)
    check("bare run (no --spec) exits 0 and reports APPLIED",
          resb.returncode == 0 and expected_line in resb.stdout,
          (resb.stdout.strip().splitlines() or [resb.stderr[-200:]])[-1])
    check("bare run lands the identical post state",
          classification_fingerprint(db_bare) == fp_class_post)

    # Tamper 1: altered armed POST category must abort NAMING the record.
    db2 = os.path.join(tmp, "mock2.db")
    build_mock(db2, spec)
    fp2 = classification_fingerprint(db2)
    bad1 = json.loads(json.dumps(mspec))
    victim = bad1["records"][0]
    victim["upc_post"]["document_type"] = "tampered_category"
    b1_path = os.path.join(tmp, "spec_bad1.json")
    json.dump(bad1, open(b1_path, "w"))
    r = run_apply(pristine_apply, db2, b1_path)
    check("tampered post category aborts (exit 2) naming photo %d" % victim["photo_id"],
          r.returncode == 2 and ("photo %d" % victim["photo_id"]) in r.stdout
          and "entry_digest" in r.stdout, r.stdout.strip()[-160:])
    check("post-tamper abort wrote nothing", classification_fingerprint(db2) == fp2)

    # Tamper 2: altered armed PRE value must abort NAMING the record.
    bad2 = json.loads(json.dumps(mspec))
    victim2 = bad2["records"][1]
    victim2["pc_pre"]["subtype"] = "tampered_pre"
    b2_path = os.path.join(tmp, "spec_bad2.json")
    json.dump(bad2, open(b2_path, "w"))
    r = run_apply(pristine_apply, db2, b2_path)
    check("tampered pre value aborts (exit 2) naming photo %d" % victim2["photo_id"],
          r.returncode == 2 and ("photo %d" % victim2["photo_id"]) in r.stdout
          and "entry_digest" in r.stdout, r.stdout.strip()[-160:])

    # Tamper 3: altered baseline count must abort naming the count.
    bad3 = json.loads(json.dumps(mspec))
    bad3["baseline_counts"]["persons"] = 9999
    b3_path = os.path.join(tmp, "spec_bad3.json")
    json.dump(bad3, open(b3_path, "w"))
    r = run_apply(pristine_apply, db2, b3_path)
    check("tampered baseline count aborts (exit 2) naming the count",
          r.returncode == 2 and "baseline count persons" in r.stdout,
          r.stdout.strip()[-160:])
    check("all tamper aborts wrote nothing", classification_fingerprint(db2) == fp2)

    # Tamper 4: altered armed-title PRE title breaks the entry digest and
    # must abort NAMING the record.
    bad4 = json.loads(json.dumps(mspec))
    victim4 = bad4["title_fixes"][0]
    victim4["pre_title"] = "A TAMPERED TITLE"
    b4_path = os.path.join(tmp, "spec_bad4.json")
    json.dump(bad4, open(b4_path, "w"))
    r = run_apply(pristine_apply, db2, b4_path)
    check("tampered title pre value aborts (exit 2) naming photo %d" % victim4["photo_id"],
          r.returncode == 2 and ("photo %d" % victim4["photo_id"]) in r.stdout
          and "entry_digest" in r.stdout, r.stdout.strip()[-160:])

    # Tamper 5: altered armed-title POST title breaks the entry digest and
    # must abort NAMING the record (a tampered post title is never written).
    bad5 = json.loads(json.dumps(mspec))
    victim5 = bad5["title_fixes"][1]
    victim5["post_title"] = "A TAMPERED POST TITLE"
    b5_path = os.path.join(tmp, "spec_bad5.json")
    json.dump(bad5, open(b5_path, "w"))
    r = run_apply(pristine_apply, db2, b5_path)
    check("tampered title post value aborts (exit 2) naming photo %d" % victim5["photo_id"],
          r.returncode == 2 and ("photo %d" % victim5["photo_id"]) in r.stdout
          and "entry_digest" in r.stdout, r.stdout.strip()[-160:])
    con = sqlite3.connect(db2)
    live5 = con.execute("SELECT title_or_caption FROM photo_catalog "
                        "WHERE photo_id=?", (victim5["photo_id"],)).fetchone()[0]
    con.close()
    check("tampered post title was never written to the DB",
          live5 == victim5["pre_title"], repr(live5))

    # Tamper 6: altered armed-title PRE title with a RECOMPUTED digest
    # (an insider re-arm) must still abort at the live-state gate, naming
    # the record: the live title matches neither armed pre nor armed post.
    bad6 = json.loads(json.dumps(mspec))
    victim6 = bad6["title_fixes"][2]
    victim6["pre_title"] = "A RE-DIGESTED TAMPERED TITLE"
    slim6 = {k: v for k, v in victim6.items() if k != "entry_digest"}
    victim6["entry_digest"] = hashlib.sha256(json.dumps(
        slim6, sort_keys=True, ensure_ascii=False,
        separators=(",", ":")).encode("utf-8")).hexdigest()
    b6_path = os.path.join(tmp, "spec_bad6.json")
    json.dump(bad6, open(b6_path, "w"))
    r = run_apply(pristine_apply, db2, b6_path)
    check("re-digested tampered title pre value aborts (exit 2) naming photo %d"
          % victim6["photo_id"],
          r.returncode == 2 and ("title-fix photo %d" % victim6["photo_id"]) in r.stdout
          and "unexpected state" in r.stdout, r.stdout.strip()[-160:])
    con = sqlite3.connect(db2)
    title_bad = [v["photo_id"] for v in (victim4, victim5, victim6)
                 if con.execute("SELECT title_or_caption FROM photo_catalog "
                                "WHERE photo_id=?",
                                (v["photo_id"],)).fetchone()[0]
                 != next(tf["pre_title"] for tf in spec["title_fixes"]
                         if tf["photo_id"] == v["photo_id"])]
    con.close()
    check("all title tamper aborts wrote nothing (victims still at pre titles)",
          not title_bad and classification_fingerprint(db2) == fp2,
          str(title_bad))

    # Pre-flight proof: a mock variant carrying an ADDITIONAL unexpected
    # CHECK on unified_photo_catalog.subtype (subtype IN ('a','b')) must
    # make the apply abort in pre-flight NAMING that constraint, before
    # any write. The variant's rows are inserted with subtype 'a' so the
    # mock itself satisfies its own CHECK; the armed post subtypes
    # (canonical categories) do not, which is what pre-flight must catch.
    # This is the regression test for the first build's live failure,
    # whose mock omitted the real category CHECK entirely.
    db3 = os.path.join(tmp, "mock3.db")
    build_mock(db3, spec, schema=SCHEMA_VARIANT_SUBTYPE_CHECK,
               upc_subtype_fill="a")
    fp3 = classification_fingerprint(db3)
    r = run_apply(pristine_apply, db3, SPEC_PATH)
    check("unexpected CHECK on subtype aborts in pre-flight (exit 2) naming "
          "the constraint",
          r.returncode == 2 and "pre-flight" in r.stdout
          and "subtype" in r.stdout and "CHECK(subtype IN" in r.stdout,
          r.stdout.strip()[-200:])
    check("pre-flight abort wrote nothing",
          classification_fingerprint(db3) == fp3)

    shutil.rmtree(tmp, ignore_errors=True)
    passed = sum(1 for _, ok, _ in CHECKS if ok)
    print("HARNESS COMPLETE: %d/%d checks passed" % (passed, len(CHECKS)))
    return 0 if passed == len(CHECKS) else 1

if __name__ == "__main__":
    sys.exit(main())
