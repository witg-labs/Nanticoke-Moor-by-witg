"""Apply package transcription-fix-1: transcription CORRECTIONS from the
2026-12-04 transcription audit (the widened gibberish screen over all 902
live transcriptions, plus the newspaper audit).

33 REPLACEMENTS: sets unified_photo_catalog.transcription AND
photo_catalog.transcript to the audit registers' corrected text
(GIBBERISH_SCREEN.md: 23 ERRORS + 8 NONSENSE; NEWSPAPER_AUDIT.md: ERRORS
2273, 2905). Headline: photo 1124, whose live text was an entirely
different Hansor record than its image.
11 CLEARINGS: watermark-only fragment texts the screen verdicted
NO TEXT NEEDED (18, 22, 24, 32, 34, 1312, 1379, 2648, 2806, 2916, 3152)
are set to EMPTY in both tables. The 8 FILE_MISSING records are NOT in
this package. No title fixes. Non-empty transcriptions: 902 -> 891.
The 5 PDFs belonging to cleared records (1379, 2648, 2806, 2916, 3152)
are removed from the branch by a separate run-block step; this apply
never touches files.

Backup-first, single transaction, idempotent, stop-on-surprise.
Usage:
  python3 apply_transcription_fix_1.py [--db PATH] [--spec PATH] [--pdf-dir PATH]
--pdf-dir defaults to the in-repo asset path
frontend/public/assets/archive_media/transcriptions, resolved relative to the
repository root (this script lives at fixes/transcription-fix-1/, two levels
below the root). Every PDF in pdf_manifest.json (the 33 replacements) is
verified present with a matching md5 BEFORE the DB is touched. --pdf-dir
remains as an override.
"""
import argparse, hashlib, json, os, shutil, sqlite3, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))

def md5_text(v):
    """State/md5 of a stored transcription value, matching the audit's rule:
    NULL or empty -> ('NONE', 'NONE'); otherwise ('PRESENT', md5 hex)."""
    if v is None or v == "":
        return ("NONE", "NONE")
    return ("PRESENT", hashlib.md5(v.encode("utf-8")).hexdigest())

def catalog_fingerprint(cur):
    """Whole-catalog transcription fingerprint. The outer query is materialized
    with fetchall BEFORE any further query runs on the cursor (shared-cursor rule)."""
    rows = cur.execute(
        "SELECT photo_id, transcription FROM unified_photo_catalog ORDER BY photo_id"
    ).fetchall()
    h = hashlib.md5()
    for pid, tr in rows:
        h.update(("%d:%s\n" % (pid, md5_text(tr)[1])).encode("utf-8"))
    return h.hexdigest()

COUNT_TABLES = ["persons", "facts", "citations", "relationships", "sources",
                "person_photos", "person_obituaries", "personas",
                "person_persona_links", "unified_photo_catalog", "photo_catalog"]

def counts(cur):
    out = {}
    rows = [(t,) for t in COUNT_TABLES]
    for (t,) in rows:  # materialized list; one query per table, no nesting on one cursor
        out[t] = cur.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0]
    out["upc_transcription_nonempty"] = cur.execute(
        "SELECT COUNT(*) FROM unified_photo_catalog "
        "WHERE transcription IS NOT NULL AND transcription <> ''").fetchone()[0]
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="preservation_output/genealogy_preservation.db")
    ap.add_argument("--spec", default=os.path.join(HERE, "transcription_fix_1_spec.json"))
    default_pdf_dir = os.path.normpath(os.path.join(
        HERE, "..", "..", "frontend", "public", "assets",
        "archive_media", "transcriptions"))
    ap.add_argument("--pdf-dir", default=default_pdf_dir)
    args = ap.parse_args()

    spec = json.load(open(args.spec, encoding="utf-8"))
    base, expect = spec["baseline_counts"], spec["expected_post_counts"]
    all_records = list(spec["records"]) + list(spec["cleared"])

    manifest = json.load(open(os.path.join(HERE, "pdf_manifest.json")))
    for pid_s, info in sorted(manifest.items(), key=lambda kv: int(kv[0])):
        p = os.path.join(args.pdf_dir, "%s.pdf" % pid_s)
        if not os.path.exists(p):
            print("ABORT: PDF missing: %s" % p); return 2
        if hashlib.md5(open(p, "rb").read()).hexdigest() != info["md5"]:
            print("ABORT: PDF md5 mismatch: %s" % p); return 2
    print("PDF check: %d/%d present, md5s match manifest." % (len(manifest), len(manifest)))

    if not os.path.exists(args.db):
        print("ABORT: DB not found: %s" % args.db); return 2
    backup = "%s.bak-transcription-fix-1-%s" % (args.db, time.strftime("%Y%m%d%H%M%S"))
    shutil.copy2(args.db, backup)
    print("Backup: %s" % backup)

    con = sqlite3.connect(args.db)
    cur = con.cursor()
    try:
        cur.execute("BEGIN IMMEDIATE")
        pre_counts = counts(cur)
        for k, v in base.items():
            # upc_transcription_nonempty legitimately sits at the post value on an
            # idempotent re-run; per-record gates below pin every record to exactly
            # its pre or post state, so either global value is safe to accept here.
            allowed = {v, expect[k]} if k == "upc_transcription_nonempty" else {v}
            if pre_counts[k] not in allowed:
                raise SystemExit("ABORT: baseline count %s = %d, spec arms %d" % (k, pre_counts[k], v))
        print("Baseline counts match spec.")

        # Per-record state classification: 'pre', 'post', or surprise.
        def rec_state(pid):
            row = cur.execute("SELECT transcription FROM unified_photo_catalog WHERE photo_id=?",
                              (pid,)).fetchone()
            if row is None:
                raise SystemExit("ABORT: photo_id %d missing from unified_photo_catalog" % pid)
            return md5_text(row[0])

        todo, done = [], 0
        for r in all_records:
            st, m = rec_state(r["photo_id"])
            if m == r["new_md5"]:
                done += 1
            elif st == r["pre_state"] and m == r["pre_md5"]:
                todo.append(r)
            else:
                raise SystemExit("ABORT: photo %d transcription in unexpected state "
                                 "(state=%s md5=%s)" % (r["photo_id"], st, m))
        for u in spec["untouched"]:
            st, m = rec_state(u["photo_id"])
            if not (st == u["pre_state"] and m == u["pre_md5"]):
                raise SystemExit("ABORT: untouched photo %d changed (state=%s md5=%s)"
                                 % (u["photo_id"], st, m))

        if not todo:
            post = counts(cur)
            for k, v in expect.items():
                if post[k] != v:
                    raise SystemExit("ABORT: marked done but post count %s = %d, expected %d"
                                     % (k, post[k], v))
            con.rollback()
            print("ALREADY APPLIED. %d/%d records at post state; counts match. No changes made." % (len(all_records), len(all_records)))
            return 0

        for r in todo:
            n1 = cur.execute("UPDATE unified_photo_catalog SET transcription=? WHERE photo_id=?",
                             (r["new_text"], r["photo_id"])).rowcount
            n2 = cur.execute("UPDATE photo_catalog SET transcript=? WHERE photo_id=?",
                             (r["new_text"], r["photo_id"])).rowcount
            if n1 != 1 or n2 != 1:
                raise SystemExit("ABORT: update rowcount for photo %d: upc=%d pc=%d"
                                 % (r["photo_id"], n1, n2))

        for tf in spec["title_fixes"]:
            pid, new_title = tf["photo_id"], tf["new_title"]
            row = cur.execute(
                "SELECT pc.title_or_caption, upc.subject_names FROM photo_catalog pc "
                "JOIN unified_photo_catalog upc ON upc.photo_id = pc.photo_id "
                "WHERE pc.photo_id=?", (pid,)).fetchone()
            if row is None:
                raise SystemExit("ABORT: title-fix photo %d missing" % pid)
            cur_titles = [v for v in row if v]
            if not all(v in (tf["pre_title_display"], new_title) for v in cur_titles):
                raise SystemExit("ABORT: title-fix photo %d has unexpected current titles: %r"
                                 % (pid, row))
            cur.execute("UPDATE photo_catalog SET title_or_caption=? WHERE photo_id=?",
                        (new_title, pid))
            cur.execute("UPDATE unified_photo_catalog SET subject_names=? WHERE photo_id=?",
                        (new_title, pid))

        # Post-state verification inside the transaction.
        for r in all_records:
            for tbl, col in (("unified_photo_catalog", "transcription"),
                             ("photo_catalog", "transcript")):
                v = cur.execute("SELECT %s FROM %s WHERE photo_id=?" % (col, tbl),
                                (r["photo_id"],)).fetchone()[0]
                if md5_text(v)[1] != r["new_md5"]:
                    raise SystemExit("ABORT: post check failed, photo %d %s.%s"
                                     % (r["photo_id"], tbl, col))
        for tf in spec["title_fixes"]:
            row = cur.execute(
                "SELECT pc.title_or_caption, upc.subject_names FROM photo_catalog pc "
                "JOIN unified_photo_catalog upc ON upc.photo_id = pc.photo_id "
                "WHERE pc.photo_id=?", (tf["photo_id"],)).fetchone()
            if row != (tf["new_title"], tf["new_title"]):
                raise SystemExit("ABORT: post title check failed, photo %d: %r"
                                 % (tf["photo_id"], row))
        for u in spec["untouched"]:
            st, m = rec_state(u["photo_id"])
            if not (st == u["pre_state"] and m == u["pre_md5"]):
                raise SystemExit("ABORT: untouched photo %d changed during apply" % u["photo_id"])
        post = counts(cur)
        for k, v in expect.items():
            if post[k] != v:
                raise SystemExit("ABORT: post count %s = %d, expected %d" % (k, post[k], v))

        print("Catalog fingerprint (post): %s" % catalog_fingerprint(cur))
        con.commit()
        print("APPLIED. %d records updated (%d already at post state), %d titles corrected. "
              "Post counts: %s" % (len(todo), done, len(spec["title_fixes"]),
                                   json.dumps(post)))
        return 0
    except SystemExit as e:
        con.rollback()
        print(str(e))
        return 2
    finally:
        con.close()

if __name__ == "__main__":
    sys.exit(main())
