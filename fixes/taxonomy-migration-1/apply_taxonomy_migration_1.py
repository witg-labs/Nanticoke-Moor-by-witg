"""Apply package taxonomy-migration-1: recategorization ONLY.

Implements the canonical taxonomy of TAXONOMY_DRAFT_2026-12-03.md as
completed by the 2026-12-04 mapping (mapping_completed.csv +
FINAL_POOL_READS.md) and rulings M1-M5. For each of 2,877 records it sets,
in unified_photo_catalog: document_type = subtype = the record's
canonical category, and category = the canonical category's BROAD BUCKET
('people' | 'documents' | 'family_trees' | 'tombstones', per the spec's
bucket_table); in photo_catalog: document_type = subtype = the canonical
category. The subtype field is retired as an independent classification
and survives only as a mirror of document_type so legacy consumers keep
working until they migrate.

FIX ROUND (2026-12-04): the first live apply aborted because live
unified_photo_catalog.category carries CHECK(category IN ('people',
'documents', 'family_trees', 'tombstones')) — the first build's mirror
semantics for category were illegal under that constraint, and its
harness mock omitted the CHECK. Category therefore carries the broad
bucket (the constraint's own vocabulary), and this apply runs a
CONSTRAINT PRE-FLIGHT before any write: it reads sqlite_master for both
catalog tables, extracts every CHECK constraint of the form
column IN (...) on the columns it writes, validates EVERY armed post
value against them, and aborts NAMING the column, the constraint, and
the first offending photo_id on a violation. A CHECK constraint in any
other form that touches a written column aborts the run as
unrecognized rather than proceeding blind.

EXCLUDED: the 9 RULED9 screen captures (295, 296, 1000, 1001, 1002, 2014,
2609, 2610, 3069) are verified at their armed pre values and left
byte-identical; their removal is migration-2's work. Duplicate-merge
pairs are recategorized normally on both members; merges are
migration-2's work (2903/2905 are exempt from merging entirely, ruling
M3). Nothing is deleted by this package; no transcription, subject_names,
or filename is touched. The only title writes are the 72 armed title
fixes below (photo_catalog.title_or_caption only).

TITLE FIXES: the 72 RECORD rows of title_fixes.csv are ARMED with post
titles derived from the records themselves (ruling M4 ships them in this
migration): the 7 census sheets take the sweep verdicts' identifications
(BATCH2a/2c/2d), and the 65 no-image stubs take their own JSON metadata
(collection_title / citation / fields, cross-checked against the sweep
batch sections and the GIBBERISH_SCREEN corrected cards). The apply
classifies each armed title as pre (to write) or post (already applied),
writes the post titles to photo_catalog.title_or_caption inside the same
transaction, and verifies them at post state before committing. The
spec's title_fixes_deferred list (empty in this build) would be verified
at pre titles and never written. The 178 COMPOSED rows stay parked.

Backup-first, single transaction, idempotent, stop-on-surprise. Every
spec entry carries an entry_digest (sha256 over its armed pre+post
values); the apply verifies all digests before opening the DB for
writing, so a tampered spec aborts NAMING the tampered photo_id.
Usage:
  python3 apply_taxonomy_migration_1.py [--db PATH] [--spec PATH]
"""
import argparse, hashlib, json, os, re, shutil, sqlite3, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))

COUNT_TABLES = ["persons", "facts", "citations", "relationships", "sources",
                "person_photos", "person_obituaries", "personas",
                "person_persona_links", "unified_photo_catalog", "photo_catalog"]

UPC_FIELDS = ("document_type", "subtype", "category")
PC_FIELDS = ("document_type", "subtype")

def counts(cur):
    out = {}
    for t in COUNT_TABLES:  # one query per table; no nested cursor use
        out[t] = cur.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0]
    out["upc_transcription_nonempty"] = cur.execute(
        "SELECT COUNT(*) FROM unified_photo_catalog "
        "WHERE transcription IS NOT NULL AND transcription <> ''").fetchone()[0]
    return out

def transcription_fingerprint(cur):
    """Whole-catalog transcription fingerprint (this package must not move
    any transcription). Outer query materialized with fetchall BEFORE any
    further query runs (shared-cursor rule)."""
    rows = cur.execute(
        "SELECT photo_id, transcription FROM unified_photo_catalog "
        "ORDER BY photo_id").fetchall()
    h = hashlib.md5()
    for pid, tr in rows:
        tag = "NONE" if (tr is None or tr == "") else \
            hashlib.md5(tr.encode("utf-8")).hexdigest()
        h.update(("%d:%s\n" % (pid, tag)).encode("utf-8"))
    return h.hexdigest()

def entry_digest(e):
    slim = {k: v for k, v in e.items() if k != "entry_digest"}
    payload = json.dumps(slim, sort_keys=True, ensure_ascii=False,
                         separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()

def verify_spec_digests(spec):
    for section in ("records", "already_at_post_state",
                    "title_fixes", "title_fixes_deferred"):
        for e in spec[section]:
            if entry_digest(e) != e["entry_digest"]:
                raise SystemExit(
                    "ABORT: spec entry for photo %d fails its armed "
                    "entry_digest (spec tampered: armed pre/post values do "
                    "not match the digest armed at build time)" % e["photo_id"])

def check_schema(cur):
    upc_cols = [r[1] for r in cur.execute(
        "PRAGMA table_info(unified_photo_catalog)").fetchall()]
    pc_cols = [r[1] for r in cur.execute(
        "PRAGMA table_info(photo_catalog)").fetchall()]
    for c in UPC_FIELDS:
        if c not in upc_cols:
            raise SystemExit("ABORT: unified_photo_catalog lacks column %s" % c)
    for c in PC_FIELDS + ("title_or_caption",):
        if c not in pc_cols:
            raise SystemExit("ABORT: photo_catalog lacks column %s" % c)
    if "category" in pc_cols:
        raise SystemExit("ABORT: photo_catalog unexpectedly HAS a category "
                         "column; spec arms it as absent")

def _check_bodies(sql):
    """Yield the parenthesized body of every CHECK(...) in a CREATE TABLE
    statement (string-literal aware)."""
    bodies, low, i, n = [], sql.lower(), 0, len(sql)
    while True:
        j = low.find("check", i)
        if j < 0:
            return bodies
        if j > 0 and (low[j - 1].isalnum() or low[j - 1] == "_"):
            i = j + 5
            continue
        k = j + 5
        while k < n and sql[k] in " \t\r\n":
            k += 1
        if k >= n or sql[k] != "(":
            i = j + 5
            continue
        depth, in_str, m = 0, False, k
        while m < n:
            ch = sql[m]
            if in_str:
                if ch == "'":
                    if m + 1 < n and sql[m + 1] == "'":
                        m += 2
                        continue
                    in_str = False
            elif ch == "'":
                in_str = True
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    break
            m += 1
        bodies.append(sql[k + 1:m])
        i = m + 1

def _parse_in_list(text):
    """Parse the inside of an IN (...) list into string values, or return
    None if any element is not a single-quoted string literal."""
    tokens, cur, in_str, i, n = [], "", False, 0, len(text)
    while i < n:
        ch = text[i]
        if in_str:
            cur += ch
            if ch == "'":
                if i + 1 < n and text[i + 1] == "'":
                    cur += "'"
                    i += 2
                    continue
                in_str = False
            i += 1
            continue
        if ch == "'":
            in_str = True
            cur += ch
        elif ch == ",":
            tokens.append(cur)
            cur = ""
        else:
            cur += ch
        i += 1
    if in_str:
        return None
    tokens.append(cur)
    vals = []
    for tok in tokens:
        tok = tok.strip()
        if len(tok) >= 2 and tok[0] == "'" and tok[-1] == "'":
            vals.append(tok[1:-1].replace("''", "'"))
        else:
            return None
    return vals

def constraint_preflight(cur, entries):
    """Validate EVERY armed post value against the live CHECK constraints
    of the form column IN (...) on the columns this apply writes, read
    from sqlite_master. Aborts naming the column, the constraint, and the
    first offending photo_id on a violation; aborts naming any CHECK in
    another form that touches a written column (never proceed blind)."""
    plan = (("unified_photo_catalog", UPC_FIELDS, "upc_post"),
            ("photo_catalog", PC_FIELDS, "pc_post"))
    ordered = sorted(entries, key=lambda e: e["photo_id"])
    for table, fields, post_key in plan:
        row = cur.execute("SELECT sql FROM sqlite_master WHERE type='table' "
                          "AND name=?", (table,)).fetchone()
        if row is None or not row[0]:
            raise SystemExit("ABORT: pre-flight: no CREATE TABLE sql found "
                             "for %s in sqlite_master" % table)
        allowed = {}
        for body in _check_bodies(row[0]):
            norm = re.sub(r'["`\[]([A-Za-z_][A-Za-z0-9_]*)["`\]]', r"\1", body)
            idents = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", norm))
            touched = [c for c in fields if c in idents]
            m = re.fullmatch(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s+IN\s*\((.*)\)\s*",
                             norm, re.S | re.I)
            if m and m.group(1) in fields:
                vals = _parse_in_list(m.group(2))
                if vals is None:
                    raise SystemExit(
                        "ABORT: pre-flight: unrecognized CHECK constraint on "
                        "%s.%s: CHECK(%s) — its IN list is not plain string "
                        "literals; refusing to proceed blind"
                        % (table, m.group(1), body.strip()))
                col = m.group(1)
                allowed[col] = set(vals) if col not in allowed \
                    else allowed[col] & set(vals)
            elif touched:
                raise SystemExit(
                    "ABORT: pre-flight: unrecognized CHECK constraint on %s "
                    "(touches written column %s): CHECK(%s) — not of the form "
                    "column IN (...); refusing to proceed blind"
                    % (table, ", ".join(touched), body.strip()))
        for col in fields:
            if col not in allowed:
                continue
            vals = allowed[col]
            for e in ordered:
                v = e[post_key][col]
                if v is not None and v not in vals:
                    raise SystemExit(
                        "ABORT: pre-flight CHECK constraint violation: "
                        "%s.%s is constrained by CHECK(%s IN (%s)) but the "
                        "armed post value for photo %d is %r"
                        % (table, col, col,
                           ", ".join("'%s'" % v for v in sorted(vals)),
                           e["photo_id"], v))
        if allowed:
            print("Pre-flight: %s armed post values validated against the "
                  "live CHECK constraint(s) on %s."
                  % (table, ", ".join(sorted(allowed))))

def fetch_state(cur, pid):
    u = cur.execute(
        "SELECT document_type, subtype, category FROM unified_photo_catalog "
        "WHERE photo_id=?", (pid,)).fetchone()
    if u is None:
        raise SystemExit("ABORT: photo %d missing from unified_photo_catalog" % pid)
    p = cur.execute(
        "SELECT document_type, subtype FROM photo_catalog WHERE photo_id=?",
        (pid,)).fetchone()
    if p is None:
        raise SystemExit("ABORT: photo %d missing from photo_catalog" % pid)
    return ({"document_type": u[0], "subtype": u[1], "category": u[2]},
            {"document_type": p[0], "subtype": p[1]})

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="preservation_output/genealogy_preservation.db")
    ap.add_argument("--spec", default=os.path.join(HERE, "taxonomy_migration_1_spec.json"))
    args = ap.parse_args()

    spec = json.load(open(args.spec, encoding="utf-8"))
    try:
        verify_spec_digests(spec)
    except SystemExit as e:
        print(str(e))
        return 2
    print("Spec digest check: %d entries verified."
          % (len(spec["records"]) + len(spec["already_at_post_state"])
             + len(spec["title_fixes"]) + len(spec["title_fixes_deferred"])))
    base, expect = spec["baseline_counts"], spec["expected_post_counts"]
    todo_entries = list(spec["records"])
    done_entries = list(spec["already_at_post_state"])
    all_entries = todo_entries + done_entries

    if not os.path.exists(args.db):
        print("ABORT: DB not found: %s" % args.db); return 2
    backup = "%s.bak-taxonomy-migration-1-%s" % (args.db, time.strftime("%Y%m%d%H%M%S"))
    shutil.copy2(args.db, backup)
    print("Backup: %s" % backup)

    con = sqlite3.connect(args.db)
    cur = con.cursor()
    try:
        cur.execute("BEGIN IMMEDIATE")
        check_schema(cur)
        pre_counts = counts(cur)
        for k, v in base.items():
            if pre_counts[k] != v:
                raise SystemExit("ABORT: baseline count %s = %d, spec arms %d"
                                 % (k, pre_counts[k], v))
        print("Baseline counts match spec.")
        constraint_preflight(cur, all_entries)
        fp_pre = transcription_fingerprint(cur)

        # Classify every armed record: 'pre' (to write), 'post' (already
        # migrated), or surprise. EVERY record whose live values are
        # byte-identical to its armed post values counts as already at
        # post state.
        todo, done = [], 0
        for e in all_entries:
            u, p = fetch_state(cur, e["photo_id"])
            if u == e["upc_post"] and p == e["pc_post"]:
                done += 1
            elif u == e["upc_pre"] and p == e["pc_pre"]:
                todo.append(e)
            else:
                raise SystemExit(
                    "ABORT: photo %d classification in unexpected state "
                    "(upc=%r pc=%r)" % (e["photo_id"], u, p))
        # Excluded RULED9 records must sit exactly at their armed pre state.
        for x in spec["excluded_ruled9"]:
            u, p = fetch_state(cur, x["photo_id"])
            if u != x["upc_pre"] or p != x["pc_pre"]:
                raise SystemExit(
                    "ABORT: excluded photo %d not at armed pre state "
                    "(upc=%r pc=%r)" % (x["photo_id"], u, p))
        # Armed title fixes: classify each as 'pre' (to write) or 'post'
        # (already applied); anything else aborts naming the record.
        # Deferred title fixes (none in this build) must sit exactly at
        # their armed pre titles and are never written.
        title_todo, title_done = [], 0
        for tf in spec["title_fixes"]:
            row = cur.execute(
                "SELECT title_or_caption FROM photo_catalog WHERE photo_id=?",
                (tf["photo_id"],)).fetchone()
            if row is None:
                raise SystemExit("ABORT: title-fix photo %d missing" % tf["photo_id"])
            if row[0] == tf["post_title"]:
                title_done += 1
            elif row[0] == tf["pre_title"]:
                title_todo.append(tf)
            else:
                raise SystemExit(
                    "ABORT: title-fix photo %d in unexpected state (live=%r, "
                    "armed pre=%r, armed post=%r)"
                    % (tf["photo_id"], row[0], tf["pre_title"], tf["post_title"]))
        for tf in spec["title_fixes_deferred"]:
            row = cur.execute(
                "SELECT title_or_caption FROM photo_catalog WHERE photo_id=?",
                (tf["photo_id"],)).fetchone()
            if row is None:
                raise SystemExit("ABORT: title-fix photo %d missing" % tf["photo_id"])
            if row[0] != tf["pre_title"]:
                raise SystemExit(
                    "ABORT: title-fix photo %d pre title mismatch (live=%r, "
                    "armed=%r)" % (tf["photo_id"], row[0], tf["pre_title"]))

        if not todo and not title_todo:
            post = counts(cur)
            for k, v in expect.items():
                if post[k] != v:
                    raise SystemExit("ABORT: marked done but post count %s = %d, "
                                     "expected %d" % (k, post[k], v))
            con.rollback()
            print("ALREADY APPLIED. %d/%d records at post state; counts match. "
                  "No changes made." % (done, len(all_entries)))
            return 0

        for e in todo:
            up, pp = e["upc_post"], e["pc_post"]
            n1 = cur.execute(
                "UPDATE unified_photo_catalog SET document_type=?, subtype=?, "
                "category=? WHERE photo_id=?",
                (up["document_type"], up["subtype"], up["category"],
                 e["photo_id"])).rowcount
            n2 = cur.execute(
                "UPDATE photo_catalog SET document_type=?, subtype=? "
                "WHERE photo_id=?",
                (pp["document_type"], pp["subtype"], e["photo_id"])).rowcount
            if n1 != 1 or n2 != 1:
                raise SystemExit("ABORT: update rowcount for photo %d: upc=%d pc=%d"
                                 % (e["photo_id"], n1, n2))

        for tf in title_todo:
            n = cur.execute(
                "UPDATE photo_catalog SET title_or_caption=? WHERE photo_id=?",
                (tf["post_title"], tf["photo_id"])).rowcount
            if n != 1:
                raise SystemExit("ABORT: title update rowcount for photo %d: %d"
                                 % (tf["photo_id"], n))

        # Post-state verification inside the transaction.
        for e in all_entries:
            u, p = fetch_state(cur, e["photo_id"])
            if u != e["upc_post"] or p != e["pc_post"]:
                raise SystemExit("ABORT: post check failed, photo %d (upc=%r pc=%r)"
                                 % (e["photo_id"], u, p))
        for x in spec["excluded_ruled9"]:
            u, p = fetch_state(cur, x["photo_id"])
            if u != x["upc_pre"] or p != x["pc_pre"]:
                raise SystemExit("ABORT: excluded photo %d changed during apply"
                                 % x["photo_id"])
        for tf in spec["title_fixes"]:
            row = cur.execute(
                "SELECT title_or_caption FROM photo_catalog WHERE photo_id=?",
                (tf["photo_id"],)).fetchone()
            if row[0] != tf["post_title"]:
                raise SystemExit("ABORT: post title check failed, photo %d "
                                 "(live=%r)" % (tf["photo_id"], row[0]))
        for tf in spec["title_fixes_deferred"]:
            row = cur.execute(
                "SELECT title_or_caption FROM photo_catalog WHERE photo_id=?",
                (tf["photo_id"],)).fetchone()
            if row[0] != tf["pre_title"]:
                raise SystemExit("ABORT: deferred title changed during apply, "
                                 "photo %d" % tf["photo_id"])
        if transcription_fingerprint(cur) != fp_pre:
            raise SystemExit("ABORT: a transcription changed during apply")
        post = counts(cur)
        for k, v in expect.items():
            if post[k] != v:
                raise SystemExit("ABORT: post count %s = %d, expected %d"
                                 % (k, post[k], v))

        con.commit()
        print("APPLIED. %d records updated (%d already at post state), "
              "%d titles corrected, %d title fixes deferred. Post counts: %s"
              % (len(todo), done, len(title_todo),
                 len(spec["title_fixes_deferred"]), json.dumps(post)))
        return 0
    except SystemExit as e:
        con.rollback()
        print(str(e))
        return 2
    finally:
        con.close()

if __name__ == "__main__":
    sys.exit(main())
