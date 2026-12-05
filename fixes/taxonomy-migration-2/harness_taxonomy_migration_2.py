"""Harness for taxonomy-migration-2 (removals + duplicate merges).

Builds a MOCK database mirroring the live schemas and every known live
constraint (unified_photo_catalog.category CHECK IN
('people','documents','family_trees','tombstones') — the constraint
that aborted migration-1's first live run; photo_surnames PRIMARY KEY
(photo_id, surname); document_records UNIQUE(photo_id);
tombstone_cemetery_links photo_id PRIMARY KEY with cemetery_id NOT
NULL; person_photos.is_primary NOT NULL), seeded with the armed rows
for all 29 involved records plus filler rows reaching the exact live
baseline counts (2886 catalog rows per table, 3165 person_photos,
891 non-empty transcriptions, all other baseline tables at their armed
counts), including the live NULL shapes (primary_person_id NULL on
most rows). The apply is then run from a PRISTINE branch-only tree
(only the files this branch carries, at the paths the branch carries)
exactly as a bare runner in a checkout would invoke it, and the
results are checked end to end: deletions, link moves by row id, the
duplicate-link deletion, auxiliary handling, the 3396 text carry
byte-exact in both catalogs, survivor rows otherwise byte-identical,
idempotent re-run, tamper cases that must abort NAMING the tamper
(spec digest, unarmed extra link, live value drift, surviving-row
canonical reference), a variant-constraint pre-flight proof, and a
synthetic pair exercising the tombstone re-point + tombstone
duplicate-delete + person-link duplicate paths (no live pair carries a
tombstone link, so those code paths are proven here and the live
waiver is stated in SPEC.md).

Negative control: run with HARNESS_OMIT_FILE=<name> to drop a required
file from the pristine tree; the harness must then FAIL.

Final line: HARNESS COMPLETE: N/N checks passed. Exit 0 iff all pass.
"""
import hashlib, json, os, shutil, sqlite3, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
APPLY = os.path.join(HERE, "apply_taxonomy_migration_2.py")
SPEC = os.path.join(HERE, "taxonomy_migration_2_spec.json")
REGISTER = os.path.join(HERE, "RETIRED_RECORDS.md")
SPEC_DATA = json.load(open(SPEC, encoding="utf-8"))
OMIT = os.environ.get("HARNESS_OMIT_FILE", "")

RESULTS = []
def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print("%s: %s%s" % ("PASS" if ok else "FAIL", name,
                        (" -- " + detail) if detail and not ok else ""))

UPC_COLS = list(SPEC_DATA["removals"][0]["upc_pre"].keys())
PC_COLS = list(SPEC_DATA["removals"][0]["pc_pre"].keys())

def col_type(sample):
    if isinstance(sample, bool):
        return "INTEGER"
    if isinstance(sample, int):
        return "INTEGER"
    if isinstance(sample, float):
        return "REAL"
    return "TEXT"

def create_schema(db, category_check=True, upc_table_check=None):
    if os.path.exists(db):
        os.remove(db)
    con = sqlite3.connect(db)
    cur = con.cursor()
    # Column types inferred from the first non-None value across ALL
    # armed rows (a None in one row must not give the column TEXT
    # affinity, which would stringify integers on insert).
    upc_sample, pc_sample = {}, {}
    all_upc = [e["upc_pre"] for e in SPEC_DATA["removals"]] + \
        [r for m in SPEC_DATA["merges"]
         for r in (m["retired_upc_pre"], m["survivor_upc_pre"])]
    all_pc = [e["pc_pre"] for e in SPEC_DATA["removals"]] + \
        [r for m in SPEC_DATA["merges"]
         for r in (m["retired_pc_pre"], m["survivor_pc_pre"])]
    for c in UPC_COLS:
        upc_sample[c] = next((r.get(c) for r in all_upc
                              if r.get(c) is not None), None)
    for c in PC_COLS:
        pc_sample[c] = next((r.get(c) for r in all_pc
                             if r.get(c) is not None), None)
    defs = []
    for c in UPC_COLS:
        d = "%s %s" % (c, col_type(upc_sample.get(c)))
        if c == "photo_id":
            d += " PRIMARY KEY"
        if c == "normalized_filename":
            d += " NOT NULL"
        if c == "category" and category_check:
            d += " CHECK(category IN ('people','documents'," \
                 "'family_trees','tombstones'))"
        defs.append(d)
    if upc_table_check:
        defs.append(upc_table_check)
    cur.execute("CREATE TABLE unified_photo_catalog (%s)" % ", ".join(defs))
    defs = []
    for c in PC_COLS:
        d = "%s %s" % (c, col_type(pc_sample.get(c)))
        if c == "photo_id":
            d += " PRIMARY KEY"
        defs.append(d)
    cur.execute("CREATE TABLE photo_catalog (%s)" % ", ".join(defs))
    cur.execute("CREATE TABLE person_photos (id INTEGER PRIMARY KEY, "
                "person_id INTEGER, photo_id INTEGER, "
                "confidence_score REAL, is_primary INTEGER NOT NULL "
                "DEFAULT 0)")
    cur.execute("CREATE TABLE photo_surnames (photo_id INTEGER, "
                "surname TEXT, is_primary INTEGER, "
                "PRIMARY KEY (photo_id, surname))")
    cur.execute("CREATE TABLE face_embeddings (id INTEGER PRIMARY KEY, "
                "photo_id INTEGER, person_id INTEGER, person_name TEXT, "
                "face_index INTEGER, engine TEXT)")
    cur.execute("CREATE TABLE document_records (doc_id INTEGER PRIMARY "
                "KEY, photo_id INTEGER UNIQUE, doc_typology TEXT, "
                "title TEXT, record_date TEXT, notes TEXT)")
    cur.execute("CREATE TABLE tombstone_cemetery_links (photo_id INTEGER "
                "PRIMARY KEY, cemetery_id INTEGER NOT NULL)")
    for t in ("persons", "facts", "citations", "relationships", "sources",
              "person_obituaries", "personas", "person_persona_links",
              "fact_quality_flags", "cemeteries"):
        cur.execute("CREATE TABLE %s (id INTEGER)" % t)
    return con, cur

def insert_row(cur, table, row):
    cols = list(row.keys())
    cur.execute("INSERT INTO %s (%s) VALUES (%s)"
                % (table, ", ".join(cols), ", ".join("?" * len(cols))),
                [row[c] for c in cols])

def insert_aux(cur, aux):
    for t in ("document_records", "photo_surnames", "face_embeddings"):
        for row in aux.get(t, []):
            insert_row(cur, t, row)

def insert_pp(cur, rows, photo_id):
    for r in rows:
        cur.execute("INSERT INTO person_photos (id, person_id, photo_id, "
                    "confidence_score, is_primary) VALUES (?,?,?,?,?)",
                    (r["row_id"], r["person_id"], photo_id,
                     r["confidence_score"], r["is_primary"]))

def build_mock(db, **kw):
    con, cur = create_schema(db, **kw)
    base = SPEC_DATA["baseline_counts"]
    armed_ids = set()
    for e in SPEC_DATA["removals"]:
        insert_row(cur, "unified_photo_catalog", e["upc_pre"])
        insert_row(cur, "photo_catalog", e["pc_pre"])
        insert_pp(cur, e["person_photos"], e["photo_id"])
        insert_aux(cur, e["aux"])
        armed_ids.add(e["photo_id"])
    for m in SPEC_DATA["merges"]:
        insert_row(cur, "unified_photo_catalog", m["retired_upc_pre"])
        insert_row(cur, "photo_catalog", m["retired_pc_pre"])
        insert_row(cur, "unified_photo_catalog", m["survivor_upc_pre"])
        insert_row(cur, "photo_catalog", m["survivor_pc_pre"])
        insert_pp(cur, m["retired_person_photos"], m["retired_id"])
        insert_pp(cur, m["survivor_person_photos"], m["survivor_id"])
        insert_aux(cur, m["retired_aux"])
        insert_aux(cur, m["survivor_aux"])
        armed_ids.update((m["retired_id"], m["survivor_id"]))
    # Fillers to the exact baseline counts. Template: an armed row with
    # a fresh id, so every column carries a live-shaped value (NULL
    # primary pointers included).
    tpl_u = dict(SPEC_DATA["removals"][0]["upc_pre"])
    tpl_p = dict(SPEC_DATA["removals"][0]["pc_pre"])
    n_fill = base["unified_photo_catalog"] - len(armed_ids)
    need_text = base["upc_transcription_nonempty"] - 29
    filler_ids = []
    for i in range(n_fill):
        fid = 900001 + i
        filler_ids.append(fid)
        u = dict(tpl_u)
        u["photo_id"] = fid
        u["normalized_filename"] = "filler_%d.jpg" % fid
        u["original_filename"] = "filler_%d.jpg" % fid
        u["local_image_path"] = "assets/archive_media/filler_%d.jpg" % fid
        u["sha256_hash"] = "fillerhash%d" % fid
        u["canonical_photo_id"] = None
        u["duplicate_cluster_id"] = None
        txt = "filler transcription text" if i < need_text else ""
        u["transcription"] = txt
        insert_row(cur, "unified_photo_catalog", u)
        p = dict(tpl_p)
        p["photo_id"] = fid
        p["transcript"] = txt
        insert_row(cur, "photo_catalog", p)
    n_pp_fill = base["person_photos"] - 7
    for i in range(n_pp_fill):
        cur.execute("INSERT INTO person_photos (id, person_id, photo_id, "
                    "confidence_score, is_primary) VALUES (?,?,?,?,?)",
                    (900000 + i, 1, filler_ids[i % len(filler_ids)], 0.5, 0))
    for t in ("persons", "facts", "citations", "relationships", "sources",
              "person_obituaries", "personas", "person_persona_links",
              "fact_quality_flags", "cemeteries"):
        for i in range(base[t]):
            cur.execute("INSERT INTO %s (id) VALUES (?)" % t, (i + 1,))
    con.commit()
    con.close()

def setup_tree(tmp, db_src):
    tree = os.path.join(tmp, "tree")
    pkg = os.path.join(tree, "fixes", "taxonomy-migration-2")
    os.makedirs(pkg)
    os.makedirs(os.path.join(tree, "preservation_output"))
    for src, name in ((APPLY, "apply_taxonomy_migration_2.py"),
                      (SPEC, "taxonomy_migration_2_spec.json"),
                      (REGISTER, "RETIRED_RECORDS.md")):
        if name == OMIT:
            continue
        shutil.copy2(src, os.path.join(pkg, name))
    db = os.path.join(tree, "preservation_output",
                      "genealogy_preservation.db")
    shutil.copy2(db_src, db)
    return tree, db

def run_apply(tree):
    return subprocess.run(
        [sys.executable,
         os.path.join("fixes", "taxonomy-migration-2",
                      "apply_taxonomy_migration_2.py")],
        cwd=tree, capture_output=True, text=True)

def q(db, sql, args=()):
    con = sqlite3.connect(db)
    rows = con.execute(sql, args).fetchall()
    con.close()
    return rows

def expected_applied_line():
    post = json.dumps(SPEC_DATA["expected_post_counts"])
    return ("APPLIED. 19 records deleted (9 removals, 10 merge "
            "retirements), 0 already at post state, 2 person_photos "
            "rows re-pointed, 1 duplicate person_photos rows deleted, "
            "0 tombstone links re-pointed, 0 duplicate tombstone links "
            "deleted, 1 transcriptions carried. Post counts: %s" % post)

def main():
    tmp = tempfile.mkdtemp(prefix="tm2-harness-")
    mock = os.path.join(tmp, "mock.db")
    build_mock(mock)

    # --- main run from the pristine tree --------------------------------
    tree, db = setup_tree(tmp, mock)
    r = run_apply(tree)
    check("apply exits 0 on the mock", r.returncode == 0,
          r.stdout + r.stderr)
    check("APPLIED line matches the SPEC prediction exactly",
          expected_applied_line() in r.stdout,
          r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "")
    deleted = [e["photo_id"] for e in SPEC_DATA["removals"]] + \
        [m["retired_id"] for m in SPEC_DATA["merges"]]
    gone_u = q(db, "SELECT COUNT(*) FROM unified_photo_catalog "
                   "WHERE photo_id IN (%s)" % ",".join(map(str, deleted)))
    gone_p = q(db, "SELECT COUNT(*) FROM photo_catalog "
                   "WHERE photo_id IN (%s)" % ",".join(map(str, deleted)))
    check("all 19 deleted records gone from unified_photo_catalog",
          gone_u[0][0] == 0)
    check("all 19 deleted records gone from photo_catalog",
          gone_p[0][0] == 0)
    check("catalog counts at 2867",
          q(db, "SELECT COUNT(*) FROM unified_photo_catalog")[0][0] == 2867
          and q(db, "SELECT COUNT(*) FROM photo_catalog")[0][0] == 2867)
    reg = open(REGISTER, encoding="utf-8").read()
    check("register preserves all 19 deleted records",
          all(("## Photo %d " % pid) in reg for pid in deleted))
    carry = next(m["text_carry"] for m in SPEC_DATA["merges"]
                 if m.get("text_carry"))
    tu = q(db, "SELECT transcription FROM unified_photo_catalog "
               "WHERE photo_id=3396")[0][0]
    tp = q(db, "SELECT transcript FROM photo_catalog WHERE photo_id=3396"
             )[0][0]
    check("3396 text carry byte-exact in unified_photo_catalog",
          tu == carry["upc_transcription"] and len(tu) == 2223)
    check("3396 text carry byte-exact in photo_catalog",
          tp == carry["pc_transcript"])
    check("register prints the carried text and the replaced 288-char text",
          carry["upc_transcription"][:80] in reg
          and "Survivor's replaced 288-char text" in reg)
    check("link row 208167 re-pointed to survivor 3704",
          q(db, "SELECT photo_id, person_id FROM person_photos "
                "WHERE id=208167") == [(3704, 8158)])
    check("link row 208304 re-pointed to survivor 3442",
          q(db, "SELECT photo_id, person_id FROM person_photos "
                "WHERE id=208304") == [(3442, 8192)])
    check("duplicate link row 208288 deleted (person 8575 already on 3640)",
          q(db, "SELECT COUNT(*) FROM person_photos WHERE id=208288"
              )[0][0] == 0
          and q(db, "SELECT id FROM person_photos WHERE photo_id=3640 "
                    "AND person_id=8575") == [(208286,)])
    check("untouched link rows unchanged (208132, 208448, 208175, 208286)",
          q(db, "SELECT photo_id FROM person_photos WHERE id=208132"
              ) == [(3396,)]
          and q(db, "SELECT photo_id FROM person_photos WHERE id=208448"
                  ) == [(3704,)]
          and q(db, "SELECT photo_id FROM person_photos WHERE id=208175"
                  ) == [(3442,)]
          and q(db, "SELECT photo_id FROM person_photos WHERE id=208286"
                  ) == [(3640,)])
    check("person_photos count 3164 (exactly -1)",
          q(db, "SELECT COUNT(*) FROM person_photos")[0][0] == 3164)
    aux_left = sum(q(db, "SELECT COUNT(*) FROM %s WHERE photo_id IN (%s)"
                       % (t, ",".join(map(str, deleted))))[0][0]
                   for t in ("document_records", "photo_surnames",
                             "face_embeddings",
                             "tombstone_cemetery_links"))
    check("no auxiliary rows remain on any deleted record", aux_left == 0)
    surv_aux_ok = True
    for m in SPEC_DATA["merges"]:
        for t, rows_ in m["survivor_aux"].items():
            live = q(db, "SELECT COUNT(*) FROM %s WHERE photo_id=?"
                        % t, (m["survivor_id"],))[0][0]
            if live != len(rows_):
                surv_aux_ok = False
    check("survivors' auxiliary rows untouched", surv_aux_ok)
    ok_surv = True
    for m in SPEC_DATA["merges"]:
        row = q(db, "SELECT * FROM unified_photo_catalog WHERE photo_id=?",
                (m["survivor_id"],))
        if not row:
            ok_surv = False
            break
        live = dict(zip(UPC_COLS, row[0]))
        want = dict(m["survivor_upc_pre"])
        if m.get("text_carry"):
            want["transcription"] = m["text_carry"]["upc_transcription"]
        if live != want:
            ok_surv = False
    check("survivor catalog rows byte-identical except the 3396 carry",
          ok_surv)
    check("non-empty transcriptions at 872",
          q(db, "SELECT COUNT(*) FROM unified_photo_catalog WHERE "
                "transcription IS NOT NULL AND transcription <> ''"
              )[0][0] == 872)

    # --- idempotent re-run ----------------------------------------------
    r2 = run_apply(tree)
    check("re-run reports ALREADY APPLIED and exits 0",
          r2.returncode == 0 and "ALREADY APPLIED. 19/19 records at post "
          "state (9 removals, 10 merges); counts match." in r2.stdout,
          r2.stdout + r2.stderr)

    # --- tamper: spec value edited (digest must name it) -----------------
    tmp2 = tempfile.mkdtemp(prefix="tm2-tamper-")
    tree2, _ = setup_tree(tmp2, mock)
    sp = os.path.join(tree2, "fixes", "taxonomy-migration-2",
                      "taxonomy_migration_2_spec.json")
    if os.path.exists(sp):
        data = json.load(open(sp, encoding="utf-8"))
        data["removals"][0]["upc_pre"]["title_or_caption"] = "TAMPERED"
        json.dump(data, open(sp, "w", encoding="utf-8"))
        r3 = run_apply(tree2)
        check("tampered spec aborts naming the digest failure",
              r3.returncode != 0
              and "fails its armed entry_digest" in r3.stdout
              and "photo 295" in r3.stdout, r3.stdout + r3.stderr)
    else:
        check("tampered spec aborts naming the digest failure", False,
              "spec missing from the pristine tree (negative control)")

    # --- tamper: unarmed extra link on a retired record ------------------
    tmp3 = tempfile.mkdtemp(prefix="tm2-extralink-")
    mock3 = os.path.join(tmp3, "mock.db")
    build_mock(mock3)
    con = sqlite3.connect(mock3)
    con.execute("INSERT INTO person_photos (id, person_id, photo_id, "
                "confidence_score, is_primary) VALUES (999999, 42, 3434, "
                "0.5, 0)")
    con.commit(); con.close()
    # the extra row breaks the baseline count gate too; adjust by
    # removing one filler link so counts still arm, isolating the
    # reference-set abort
    con = sqlite3.connect(mock3)
    con.execute("DELETE FROM person_photos WHERE id=900000")
    con.commit(); con.close()
    tree3, _ = setup_tree(tmp3, mock3)
    r4 = run_apply(tree3)
    check("unarmed extra person_photos row aborts naming pair P04",
          r4.returncode != 0 and "pair P04" in r4.stdout
          and "unexpected state" in r4.stdout, r4.stdout + r4.stderr)

    # --- tamper: live value drift on a survivor --------------------------
    tmp4 = tempfile.mkdtemp(prefix="tm2-drift-")
    mock4 = os.path.join(tmp4, "mock.db")
    build_mock(mock4)
    con = sqlite3.connect(mock4)
    con.execute("UPDATE photo_catalog SET title_or_caption='DRIFT' "
                "WHERE photo_id=2997")
    con.commit(); con.close()
    tree4, _ = setup_tree(tmp4, mock4)
    r5 = run_apply(tree4)
    check("live drift on survivor 2997 aborts naming pair P02",
          r5.returncode != 0 and "pair P02" in r5.stdout,
          r5.stdout + r5.stderr)

    # --- tamper: surviving row references a record slated for deletion ---
    tmp5 = tempfile.mkdtemp(prefix="tm2-ref-")
    mock5 = os.path.join(tmp5, "mock.db")
    build_mock(mock5)
    con = sqlite3.connect(mock5)
    con.execute("UPDATE unified_photo_catalog SET canonical_photo_id=2638 "
                "WHERE photo_id=900001")
    con.commit(); con.close()
    tree5, _ = setup_tree(tmp5, mock5)
    r6 = run_apply(tree5)
    check("surviving-row canonical reference aborts naming photo 2638",
          r6.returncode != 0 and "photo 2638" in r6.stdout
          and "referenced by surviving" in r6.stdout,
          r6.stdout + r6.stderr)

    # --- variant constraint: extra CHECK on a written column -------------
    # A CHECK in a form the pre-flight does not recognize, touching the
    # written column transcription (seed data satisfies it: every text
    # is far below the length bound). The run must abort in pre-flight
    # NAMING it rather than proceeding blind.
    tmp6 = tempfile.mkdtemp(prefix="tm2-variant-")
    mock6 = os.path.join(tmp6, "mock.db")
    build_mock(mock6,
               upc_table_check="CHECK(length(transcription) < 100000)")
    tree6, _ = setup_tree(tmp6, mock6)
    r7 = run_apply(tree6)
    check("variant unrecognized CHECK on written column transcription "
          "aborts in pre-flight naming it",
          r7.returncode != 0
          and "unrecognized CHECK constraint on unified_photo_catalog"
          in r7.stdout and "transcription" in r7.stdout,
          r7.stdout + r7.stderr)

    # --- variant constraint: IN-list violation on an armed write ---------
    ok_inv, detail = synthetic_in_violation(tmp)
    check("synthetic IN-list CHECK on transcription aborts the armed "
          "text carry in pre-flight naming the value", ok_inv, detail)

    # --- synthetic tombstone + duplicate-link exercise -------------------
    ok_tomb, detail = synthetic_tombstone(tmp)
    check("synthetic pair: tombstone re-point, tombstone duplicate "
          "delete, person-link duplicate delete all land", ok_tomb, detail)

    n_pass = sum(1 for _, ok, _ in RESULTS if ok)
    print("HARNESS COMPLETE: %d/%d checks passed" % (n_pass, len(RESULTS)))
    return 0 if n_pass == len(RESULTS) else 1

def entry_digest(e):
    slim = {k: v for k, v in e.items() if k != "entry_digest"}
    payload = json.dumps(slim, sort_keys=True, ensure_ascii=False,
                         separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()

def synthetic_tombstone(tmp):
    """Two synthetic merge pairs carrying the shapes no live pair
    carries. tombstone_cemetery_links.photo_id is the table's PRIMARY
    KEY, so one record holds at most one tombstone link: the move case
    and the duplicate case therefore need separate pairs.
    Pair SYN1 (700001 -> 700002): a tombstone link to move, plus a
    person who holds link rows on BOTH sides (person-link duplicate).
    Pair SYN2 (700003 -> 700004): a tombstone link whose survivor is
    already linked to the same cemetery (duplicate delete)."""
    try:
        work = os.path.join(tmp, "synth")
        os.makedirs(work)
        db = os.path.join(work, "mock.db")
        con, cur = create_schema(db)
        tpl_u = SPEC_DATA["removals"][0]["upc_pre"]
        tpl_p = SPEC_DATA["removals"][0]["pc_pre"]
        rows = {}
        for pid, txt in ((700001, "retired text"), (700002, ""),
                         (700003, ""), (700004, "")):
            u = dict(tpl_u)
            u.update({"photo_id": pid, "transcription": txt,
                      "canonical_photo_id": None,
                      "duplicate_cluster_id": None})
            p = dict(tpl_p)
            p.update({"photo_id": pid, "transcript": txt})
            rows[pid] = (u, p)
            insert_row(cur, "unified_photo_catalog", u)
            insert_row(cur, "photo_catalog", p)
        for row in ((1, 42, 700001, 0.5, 0),   # moves to survivor
                    (2, 43, 700001, 0.5, 0),   # duplicate: 43 on survivor
                    (3, 43, 700002, 0.5, 0)):  # survivor's own row
            cur.execute("INSERT INTO person_photos (id, person_id, "
                        "photo_id, confidence_score, is_primary) VALUES "
                        "(?,?,?,?,?)", row)
        cur.execute("INSERT INTO tombstone_cemetery_links VALUES "
                    "(700001, 5)")   # SYN1: moves to 700002
        cur.execute("INSERT INTO tombstone_cemetery_links VALUES "
                    "(700003, 6)")   # SYN2: duplicate, 700004 has it
        cur.execute("INSERT INTO tombstone_cemetery_links VALUES "
                    "(700004, 6)")
        base = {t: 0 for t in ("persons", "facts", "citations",
                               "relationships", "sources",
                               "person_obituaries", "personas",
                               "person_persona_links", "fact_quality_flags",
                               "cemeteries")}
        base.update({"person_photos": 3, "unified_photo_catalog": 4,
                     "photo_catalog": 4, "upc_transcription_nonempty": 1})
        post = dict(base)
        post.update({"person_photos": 2, "unified_photo_catalog": 2,
                     "photo_catalog": 2, "upc_transcription_nonempty": 0})
        empty_aux = {"document_records": [], "photo_surnames": [],
                     "face_embeddings": []}
        m1 = {
            "pair_id": "SYN1", "retired_id": 700001, "survivor_id": 700002,
            "retired_upc_pre": rows[700001][0],
            "retired_pc_pre": rows[700001][1],
            "survivor_upc_pre": rows[700002][0],
            "survivor_pc_pre": rows[700002][1],
            "retired_person_photos": [
                {"row_id": 1, "person_id": 42, "is_primary": 0,
                 "confidence_score": 0.5},
                {"row_id": 2, "person_id": 43, "is_primary": 0,
                 "confidence_score": 0.5}],
            "survivor_person_photos": [
                {"row_id": 3, "person_id": 43, "is_primary": 0,
                 "confidence_score": 0.5}],
            "link_actions": [
                {"row_id": 1, "person_id": 42, "person_name": None,
                 "action": "move"},
                {"row_id": 2, "person_id": 43, "person_name": None,
                 "action": "delete_duplicate", "survivor_row_id": 3}],
            "retired_tombstone_links": [{"photo_id": 700001,
                                         "cemetery_id": 5}],
            "survivor_tombstone_links": [],
            "tombstone_actions": [{"cemetery_id": 5, "action": "move"}],
            "retired_aux": dict(empty_aux),
            "survivor_aux": dict(empty_aux),
            "text_carry": None,
        }
        m2 = {
            "pair_id": "SYN2", "retired_id": 700003, "survivor_id": 700004,
            "retired_upc_pre": rows[700003][0],
            "retired_pc_pre": rows[700003][1],
            "survivor_upc_pre": rows[700004][0],
            "survivor_pc_pre": rows[700004][1],
            "retired_person_photos": [], "survivor_person_photos": [],
            "link_actions": [],
            "retired_tombstone_links": [{"photo_id": 700003,
                                         "cemetery_id": 6}],
            "survivor_tombstone_links": [{"photo_id": 700004,
                                          "cemetery_id": 6}],
            "tombstone_actions": [{"cemetery_id": 6,
                                   "action": "delete_duplicate"}],
            "retired_aux": dict(empty_aux),
            "survivor_aux": dict(empty_aux),
            "text_carry": None,
        }
        for m in (m1, m2):
            m["entry_digest"] = entry_digest(m)
        mini = {"package": "taxonomy-migration-2-synthetic",
                "baseline_counts": base, "expected_post_counts": post,
                "removals": [], "merges": [m1, m2]}
        spec_path = os.path.join(work, "mini_spec.json")
        json.dump(mini, open(spec_path, "w", encoding="utf-8"))
        con.commit(); con.close()
        r = subprocess.run([sys.executable, APPLY, "--db", db,
                            "--spec", spec_path],
                           capture_output=True, text=True)
        if r.returncode != 0:
            return False, r.stdout + r.stderr
        if "2 records deleted (0 removals, 2 merge retirements), 0 " \
                "already at post state, 1 person_photos rows " \
                "re-pointed, 1 duplicate person_photos rows deleted, 1 " \
                "tombstone links re-pointed, 1 duplicate tombstone " \
                "links deleted, 0 transcriptions carried" not in r.stdout:
            return False, r.stdout
        links = q(db, "SELECT photo_id, cemetery_id FROM "
                      "tombstone_cemetery_links ORDER BY cemetery_id")
        if links != [(700002, 5), (700004, 6)]:
            return False, "tombstone links: %r" % (links,)
        pp = q(db, "SELECT id, photo_id FROM person_photos ORDER BY id")
        if pp != [(1, 700002), (3, 700002)]:
            return False, "person_photos: %r" % (pp,)
        r2 = subprocess.run([sys.executable, APPLY, "--db", db,
                             "--spec", spec_path],
                            capture_output=True, text=True)
        if r2.returncode != 0 or "ALREADY APPLIED" not in r2.stdout:
            return False, "re-run: " + r2.stdout + r2.stderr
        return True, ""
    except Exception as e:  # surface as a failed check, not a crash
        return False, "%s: %s" % (type(e).__name__, e)

def synthetic_in_violation(tmp):
    """A mini spec arming a text carry whose text is outside the mock's
    CHECK(transcription IN ('seed text')) list: seeding succeeds (both
    rows carry 'seed text'), and the pre-flight must abort naming the
    constraint and the armed value before anything is written."""
    try:
        work = os.path.join(tmp, "synth-inv")
        os.makedirs(work)
        db = os.path.join(work, "mock.db")
        con, cur = create_schema(
            db, upc_table_check="CHECK(transcription IN ('seed text'))")
        upc_r = dict(SPEC_DATA["removals"][0]["upc_pre"])
        upc_r.update({"photo_id": 700001, "transcription": "seed text",
                      "canonical_photo_id": None,
                      "duplicate_cluster_id": None})
        upc_s = dict(upc_r)
        upc_s.update({"photo_id": 700002})
        pc_r = dict(SPEC_DATA["removals"][0]["pc_pre"])
        pc_r.update({"photo_id": 700001, "transcript": "seed text"})
        pc_s = dict(pc_r)
        pc_s.update({"photo_id": 700002})
        insert_row(cur, "unified_photo_catalog", upc_r)
        insert_row(cur, "unified_photo_catalog", upc_s)
        insert_row(cur, "photo_catalog", pc_r)
        insert_row(cur, "photo_catalog", pc_s)
        base = {t: 0 for t in ("persons", "facts", "citations",
                               "relationships", "sources", "person_photos",
                               "person_obituaries", "personas",
                               "person_persona_links", "fact_quality_flags",
                               "cemeteries")}
        base.update({"unified_photo_catalog": 2, "photo_catalog": 2,
                     "upc_transcription_nonempty": 2})
        post = dict(base)
        post.update({"unified_photo_catalog": 1, "photo_catalog": 1,
                     "upc_transcription_nonempty": 1})
        merge = {
            "pair_id": "SYN2", "retired_id": 700001, "survivor_id": 700002,
            "retired_upc_pre": upc_r, "retired_pc_pre": pc_r,
            "survivor_upc_pre": upc_s, "survivor_pc_pre": pc_s,
            "retired_person_photos": [], "survivor_person_photos": [],
            "link_actions": [],
            "retired_tombstone_links": [], "survivor_tombstone_links": [],
            "tombstone_actions": [],
            "retired_aux": {"document_records": [], "photo_surnames": [],
                            "face_embeddings": []},
            "survivor_aux": {"document_records": [], "photo_surnames": [],
                             "face_embeddings": []},
            "text_carry": {"from_id": 700001, "to_id": 700002,
                           "upc_transcription": "carried text",
                           "pc_transcript": "carried text",
                           "upc_chars": 12, "pc_chars": 12,
                           "upc_sha256": "x", "pc_sha256": "x"},
        }
        merge["entry_digest"] = entry_digest(merge)
        mini = {"package": "taxonomy-migration-2-synthetic-in",
                "baseline_counts": base, "expected_post_counts": post,
                "removals": [], "merges": [merge]}
        spec_path = os.path.join(work, "mini_spec.json")
        json.dump(mini, open(spec_path, "w", encoding="utf-8"))
        con.commit(); con.close()
        r = subprocess.run([sys.executable, APPLY, "--db", db,
                            "--spec", spec_path],
                           capture_output=True, text=True)
        if r.returncode == 0:
            return False, "expected abort, got success: " + r.stdout
        if "CHECK constraint violation" not in r.stdout \
                or "unified_photo_catalog.transcription" not in r.stdout \
                or "carried text" not in r.stdout:
            return False, r.stdout + r.stderr
        left = q(db, "SELECT COUNT(*) FROM unified_photo_catalog")[0][0]
        if left != 2:
            return False, "rows changed despite abort: %d" % left
        return True, ""
    except Exception as e:
        return False, "%s: %s" % (type(e).__name__, e)

if __name__ == "__main__":
    sys.exit(main())
