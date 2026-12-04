#!/usr/bin/env python3
"""Harness for transcription-fix-1.

Builds a mock DB mirroring the live schema (column sets from the
chore/transcription-apply-audit schema dump; EVERY live unique constraint
mirrored: persons.name UNIQUE, relationships UNIQUE(person_a_id, person_b_id,
relationship_type), person_persona_links UNIQUE(persona_id, person_id),
document_records UNIQUE(photo_id), pages UNIQUE(filename),
photo_surnames PRIMARY KEY (photo_id, surname), person_photos.is_primary
NOT NULL). Re-arms a TEMP COPY of the spec from the mock's own pre-state
(the shipped JSON is never modified and stays byte-identical with the
live-armed values), runs the apply against the mock, and gates the result.
Also gates: idempotent re-run, and two stop-on-surprise aborts.

PRISTINE-TREE RULE: the apply under test is never the build-dir copy. The
harness assembles a working tree from the branch contents alone
(fixes/transcription-fix-1/ scripts + spec + manifest, and the PDFs at
frontend/public/assets/archive_media/transcriptions/) and runs THAT copy with
no --pdf-dir argument, exactly as a bare runner in a repo checkout would. The
PDFs copied into the pristine tree are sourced from the repo asset path
resolved relative to this script (HERE/../../frontend/public/assets/
archive_media/transcriptions); the build dir's pdfs/ staging folder serves
only as a fallback copy SOURCE when that asset path does not exist, and never
appears inside the tree. The harness prints which source it used.
Negative control: set HARNESS_OMIT_PDF=<filename> (e.g. 1124.pdf) to leave one
PDF out of the pristine tree; the harness must then FAIL.
"""
import hashlib, json, os, shutil, sqlite3, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC_PATH = os.path.join(HERE, "transcription_fix_1_spec.json")

def resolve_pdf_src():
    """Where the harness copies the PDFs from when assembling the pristine
    tree. PRIMARY: the in-repo asset path, resolved from this script's own
    location (fixes/transcription-fix-1/ sits two levels below the repo
    root); this is the only source that exists in a real repo checkout.
    FALLBACK: the build machine's staging folder HERE/pdfs, used only when
    the asset path does not exist (the build dir is not a repo checkout)."""
    asset = os.path.normpath(os.path.join(
        HERE, "..", "..", "frontend", "public", "assets",
        "archive_media", "transcriptions"))
    if os.path.isdir(asset):
        return asset, "repo asset path"
    staging = os.path.join(HERE, "pdfs")
    if os.path.isdir(staging):
        return staging, "build-dir staging fallback (repo asset path not found)"
    raise SystemExit("ABORT: no PDF source found (looked in %s and %s)"
                     % (asset, staging))

PDF_SRC, PDF_SRC_KIND = resolve_pdf_src()
print("Harness PDF source: %s (%s)" % (PDF_SRC, PDF_SRC_KIND))

def assemble_pristine(root):
    """Build a branch-only working tree under root and return the path of the
    apply script inside it. Carries exactly what the branch carries: the
    package files under fixes/transcription-fix-1/ and the PDFs under
    frontend/public/assets/archive_media/transcriptions/. No pdfs/ staging
    folder exists anywhere in the tree."""
    pkg_dst = os.path.join(root, "fixes", "transcription-fix-1")
    os.makedirs(pkg_dst)
    for f in ("apply_transcription_fix_1.py",
              "transcription_fix_1_spec.json", "pdf_manifest.json"):
        shutil.copy2(os.path.join(HERE, f), os.path.join(pkg_dst, f))
    asset_dst = os.path.join(root, "frontend", "public", "assets",
                             "archive_media", "transcriptions")
    os.makedirs(asset_dst)
    omit = os.environ.get("HARNESS_OMIT_PDF")
    for name in sorted(os.listdir(PDF_SRC)):
        if omit and name == omit:
            continue
        shutil.copy2(os.path.join(PDF_SRC, name), os.path.join(asset_dst, name))
    return os.path.join(pkg_dst, "apply_transcription_fix_1.py")

CHECKS = []
def check(name, ok, detail=""):
    CHECKS.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + ((" — " + detail) if detail else ""))

def md5_text(v):
    if v is None or v == "":
        return ("NONE", "NONE")
    return ("PRESENT", hashlib.md5(v.encode("utf-8")).hexdigest())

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
CREATE TABLE unified_photo_catalog (photo_id INTEGER PRIMARY KEY, category TEXT,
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

def build_mock(db_path, spec):
    if os.path.exists(db_path):
        os.remove(db_path)
    con = sqlite3.connect(db_path)
    cur = con.cursor()
    cur.executescript(SCHEMA)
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
                    "VALUES (?, 'harness', '2026-12-03')",
                    [(i,) for i in range(1, base["personas"] + 1)])
    cur.executemany("INSERT INTO person_persona_links (link_id, persona_id, person_id, status) "
                    "VALUES (?, ?, ?, 'accepted')",
                    [(i, i, i) for i in range(1, base["person_persona_links"] + 1)])

    batch_ids = ([r["photo_id"] for r in spec["records"]]
                 + [c["photo_id"] for c in spec["cleared"]]
                 + [u["photo_id"] for u in spec["untouched"]])
    cleared_ids = {c["photo_id"] for c in spec["cleared"]}
    fillers = [i for i in range(1, 4000) if i not in batch_ids][:base["unified_photo_catalog"] - len(batch_ids)]
    title_pre = {tf["photo_id"]: tf["pre_title_display"] for tf in spec["title_fixes"]}
    present_batch = {r["photo_id"] for r in spec["records"] if r["pre_state"] == "PRESENT"}
    present_batch |= {c["photo_id"] for c in spec["cleared"] if c["pre_state"] == "PRESENT"}
    present_batch |= {u["photo_id"] for u in spec["untouched"] if u["pre_state"] == "PRESENT"}
    n_filler_present = base["upc_transcription_nonempty"] - len(present_batch)
    upc_rows, pc_rows = [], []
    for n, pid in enumerate(batch_ids + fillers):
        if pid in cleared_ids:
            pre_text = "www.Mitsawokett.com (mock watermark fragment %d)" % pid
        elif pid in present_batch:
            pre_text = "MOCK PRE TEXT %d (stored OCR garbage)" % pid
        elif pid in batch_ids:
            pre_text = None  # batch records armed NONE live
        else:
            pre_text = "MOCK FILLER TEXT %d" % pid if n - len(batch_ids) < n_filler_present else None
        title = title_pre.get(pid, "Mock title %d" % pid)
        upc_rows.append((pid, "documents", "mock_%d.jpg" % pid, "mock_%d.jpg" % pid,
                         "assets/mock/%d.jpg" % pid, "x" * 64, "death_certificate",
                         title, pre_text))
        pc_rows.append((pid, title, pre_text))
    cur.executemany("INSERT INTO unified_photo_catalog (photo_id, category, normalized_filename, "
                    "original_filename, local_image_path, sha256_hash, document_type, "
                    "subject_names, transcription) VALUES (?,?,?,?,?,?,?,?,?)", upc_rows)
    cur.executemany("INSERT INTO photo_catalog (photo_id, title_or_caption, transcript) "
                    "VALUES (?,?,?)", pc_rows)
    con.commit()
    # Re-arm values from the mock itself
    rearmed = {}
    for pid in batch_ids:
        v = cur.execute("SELECT transcription FROM unified_photo_catalog WHERE photo_id=?",
                        (pid,)).fetchone()[0]
        rearmed[pid] = md5_text(v)
    con.close()
    return rearmed

def fingerprint(db_path):
    con = sqlite3.connect(db_path)
    rows = con.execute("SELECT photo_id, transcription FROM unified_photo_catalog "
                       "ORDER BY photo_id").fetchall()  # fetchall before anything else
    con.close()
    h = hashlib.md5()
    for pid, tr in rows:
        h.update(("%d:%s\n" % (pid, md5_text(tr)[1])).encode("utf-8"))
    return h.hexdigest()

def run_apply(apply_path, db, spec_path):
    # Bare-runner invocation: no --pdf-dir; the apply's fixed default (the
    # in-repo asset path, resolved from the pristine copy's own location)
    # is what finds the PDFs.
    return subprocess.run([sys.executable, apply_path, "--db", db,
                           "--spec", spec_path],
                          capture_output=True, text=True)

def main():
    spec = json.load(open(SPEC_PATH, encoding="utf-8"))
    shipped_md5 = hashlib.md5(open(SPEC_PATH, "rb").read()).hexdigest()
    tmp = tempfile.mkdtemp(prefix="harness_fix1_")
    pristine_apply = assemble_pristine(os.path.join(tmp, "pristine"))
    db = os.path.join(tmp, "mock.db")
    rearmed = build_mock(db, spec)

    # Re-arm a temp spec copy from the mock; shipped JSON untouched.
    mspec = json.loads(json.dumps(spec))
    for r in mspec["records"]:
        r["pre_state"], r["pre_md5"] = rearmed[r["photo_id"]]
    for c in mspec["cleared"]:
        c["pre_state"], c["pre_md5"] = rearmed[c["photo_id"]]
    for u in mspec["untouched"]:
        u["pre_state"], u["pre_md5"] = rearmed[u["photo_id"]]
    mspec_path = os.path.join(tmp, "spec_mock.json")
    json.dump(mspec, open(mspec_path, "w"), ensure_ascii=False)
    check("shipped spec JSON unmodified by re-arm",
          hashlib.md5(open(SPEC_PATH, "rb").read()).hexdigest() == shipped_md5)

    con = sqlite3.connect(db)
    n_nonempty = con.execute("SELECT COUNT(*) FROM unified_photo_catalog WHERE transcription "
                             "IS NOT NULL AND transcription <> ''").fetchone()[0]
    check("mock baseline non-empty transcriptions = 902",
          n_nonempty == spec["baseline_counts"]["upc_transcription_nonempty"], str(n_nonempty))
    con.close()
    fp_pre = fingerprint(db)

    res = run_apply(pristine_apply, db, mspec_path)
    check("apply exits 0", res.returncode == 0, res.stdout.strip().splitlines()[-1] if res.stdout else res.stderr[-300:])
    check("apply reports APPLIED", "APPLIED." in res.stdout)

    con = sqlite3.connect(db)
    bad = [r["photo_id"] for r in spec["records"]
           if con.execute("SELECT transcription FROM unified_photo_catalog WHERE photo_id=?",
                          (r["photo_id"],)).fetchone()[0] != r["new_text"]]
    check("all 33 replacements upc.transcription = corrected text", not bad, str(bad))
    bad = [r["photo_id"] for r in spec["records"]
           if con.execute("SELECT transcript FROM photo_catalog WHERE photo_id=?",
                          (r["photo_id"],)).fetchone()[0] != r["new_text"]]
    check("all 33 replacements pc.transcript in sync", not bad, str(bad))
    bad = [c["photo_id"] for c in spec["cleared"]
           if md5_text(con.execute("SELECT transcription FROM unified_photo_catalog "
                                   "WHERE photo_id=?", (c["photo_id"],)).fetchone()[0])[0] != "NONE"
           or md5_text(con.execute("SELECT transcript FROM photo_catalog "
                                   "WHERE photo_id=?", (c["photo_id"],)).fetchone()[0])[0] != "NONE"]
    check("all 11 cleared records EMPTY in both tables", not bad, str(bad))
    bad = [tf["photo_id"] for tf in spec["title_fixes"]
           if con.execute("SELECT title_or_caption FROM photo_catalog WHERE photo_id=?",
                          (tf["photo_id"],)).fetchone()[0] != tf["new_title"]
           or con.execute("SELECT subject_names FROM unified_photo_catalog WHERE photo_id=?",
                          (tf["photo_id"],)).fetchone()[0] != tf["new_title"]]
    check("all title fixes corrected in both tables (0 in fix-1)", not bad, str(bad))
    post_nonempty = con.execute("SELECT COUNT(*) FROM unified_photo_catalog WHERE transcription "
                                "IS NOT NULL AND transcription <> ''").fetchone()[0]
    check("non-empty transcriptions 902 -> 891",
          post_nonempty == spec["expected_post_counts"]["upc_transcription_nonempty"],
          str(post_nonempty))
    for tbl, want in (("persons", 3846), ("facts", 25906), ("citations", 35489),
                      ("relationships", 3920), ("unified_photo_catalog", 2886),
                      ("photo_catalog", 2886)):
        got = con.execute("SELECT COUNT(*) FROM %s" % tbl).fetchone()[0]
        check("count unchanged: %s = %d" % (tbl, want), got == want, str(got))
    con.close()
    fp_post = fingerprint(db)
    check("catalog fingerprint changed by apply", fp_post != fp_pre)

    res2 = run_apply(pristine_apply, db, mspec_path)
    check("re-run exits 0 (idempotent)", res2.returncode == 0, res2.stdout.strip()[-120:])
    check("re-run reports ALREADY APPLIED", "ALREADY APPLIED" in res2.stdout)
    check("re-run changed nothing", fingerprint(db) == fp_post)

    # Stop-on-surprise: tampered pre-md5 must abort and write nothing.
    db2 = os.path.join(tmp, "mock2.db")
    build_mock(db2, spec)
    badspec = json.loads(json.dumps(mspec))
    badspec["records"][0]["pre_md5"] = "0" * 32
    badspec["records"][0]["pre_state"] = "PRESENT"
    bs_path = os.path.join(tmp, "spec_bad.json")
    json.dump(badspec, open(bs_path, "w"))
    fp2_pre = fingerprint(db2)
    res3 = run_apply(pristine_apply, db2, bs_path)
    tamper_pid = badspec["records"][0]["photo_id"]
    check("tampered pre-state aborts (exit 2)",
          res3.returncode == 2
          and ("photo %d transcription in unexpected state" % tamper_pid) in res3.stdout
          and "PDF missing" not in res3.stdout
          and "PDF md5 mismatch" not in res3.stdout,
          res3.stdout.strip()[-160:])
    check("abort wrote nothing", fingerprint(db2) == fp2_pre)

    # Stop-on-surprise: tampered baseline count must abort.
    badspec2 = json.loads(json.dumps(mspec))
    badspec2["baseline_counts"]["persons"] = 9999
    bs2_path = os.path.join(tmp, "spec_bad2.json")
    json.dump(badspec2, open(bs2_path, "w"))
    res4 = run_apply(pristine_apply, db2, bs2_path)
    check("tampered baseline count aborts (exit 2)",
          res4.returncode == 2
          and "baseline count persons" in res4.stdout
          and "PDF missing" not in res4.stdout
          and "PDF md5 mismatch" not in res4.stdout,
          res4.stdout.strip()[-160:])

    shutil.rmtree(tmp, ignore_errors=True)
    passed = sum(1 for _, ok, _ in CHECKS if ok)
    print("HARNESS COMPLETE: %d/%d checks passed" % (passed, len(CHECKS)))
    return 0 if passed == len(CHECKS) else 1

if __name__ == "__main__":
    sys.exit(main())
