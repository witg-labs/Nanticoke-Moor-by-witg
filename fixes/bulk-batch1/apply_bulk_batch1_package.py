#!/usr/bin/env python3
"""Apply the Bulk Phase 2 Batch 1 split package to the live
preservation DB.

Implements the Bulk Accuracy Ruling Sheet Section 1 lines for
profiles 135, 2470, 4906, 7356 and 14, plus the Section 3 combined
ruling for the 'Burt Schroeder' marriage artifact on 135 (Jequan
Davis approved the whole sheet as recommended on 2026-11-28,
including the TENTATIVE 4906 line). Each profile is split into
its two lives:

- 135 Donald Coker keeps the 1924-2015 man (m. Harriett Morgan);
  the 1950-2021 man becomes 'Donald Coker (1950-2021)'.
- 2470 Mary C. Simmons Wright keeps the 1792-1888 woman; the
  1950-2000 woman becomes 'Mary Wright'. Photo 3171 (a 1943
  Philadelphia death certificate fitting neither) is detached.
- 4906 Donald Marvin Durham keeps the 1933-2006 man; the
  1914-1987 set becomes 'Donald Marvin Durham (1914-1987)'.
- 7356 keeps Frederick H. Seeney, husband of Hester Dean; the
  1972-2006 man becomes 'Frederick Seeney (1972-2006)', and the
  duplicated 1880/1889 child fact pairs go to the register.
- 14 Obediah Cott keeps the 1845-1915 man; the boy who died
  25 Jul 1848 becomes 'Obediah Cott (1831-1848)' and takes the
  child_of link to John Wesley Cott (12) with him.

Facts whose citations quote the other life move with that life.
The 1967 'Burt Schroeder' marriage fact and spouse rows, the
1922 'Elmira' marriage fact and Sarah V. Durham spouse rows, and
the 1880/1889 Seeney pairs are detached to the package's
unassigned-evidence register (recorded in full, never silently
dropped). The Bible citations on 14's Birth/Death facts, which
quote the 1848 boy, are marked SUPERSEDED in place. Nothing else
is deleted outright.

Safety: schema-discovering, backup first, single transaction,
hard pre-state gates (global counts, name collisions, each
profile's exact person row, fact set, relationship rows and
photo rows, every detach/repoint/supersede target), idempotent
on the package marker in the new profiles' created notes, stop
on any surprise. Every armed id is read from the package JSON;
the script hard-codes none of them.
Run from the repo root:
  .venv/bin/python fixes/bulk-batch1/apply_bulk_batch1_package.py
Then the pipeline export runs automatically at the end; commit
the package files plus the regenerated frontend/public/api/**
exports.
"""
import glob
import json
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC = json.loads((HERE / "bulk_batch1_package.json").read_text())
MARKER = SPEC["marker"]
DB = Path("preservation_output/genealogy_preservation.db")
TABLES = ("persons", "facts", "citations", "relationships",
          "sources", "person_photos")


def fail(msg):
    print("ABORT:", msg)
    sys.exit(1)


def counts(cur):
    return {t: cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            for t in TABLES}


def fact_set(cur, pid):
    return sorted(r[0] for r in cur.execute(
        "SELECT fact_id FROM facts WHERE person_id=?", (pid,)))


def rel_rows(cur, pid):
    return sorted((r[0], r[1], r[2], r[3]) for r in cur.execute(
        "SELECT id, person_a_id, person_b_id, relationship_type "
        "FROM relationships WHERE person_a_id=? OR person_b_id=?",
        (pid, pid)))


def main():
    if not DB.exists():
        fail(f"DB not found at {DB}")
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = DB.with_suffix(f".db.backup-{ts}")
    shutil.copy2(DB, backup)
    print("backup:", backup)

    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    ec = SPEC["expected_counts"]
    splits = SPEC["splits"]

    # Idempotency: if every new profile already exists carrying
    # the created-by marker, the package has run.
    present = 0
    for s in splits:
        hit = cur.execute(
            "SELECT COUNT(*) FROM persons WHERE name=? AND "
            "notes LIKE ?", (s["new_person"]["name"],
                             "%[Created by split package 2026-11-29%")
            ).fetchone()[0]
        present += hit
    if present == len(splits):
        print("ALREADY APPLIED (marker present); nothing to do.")
        return
    if present:
        fail(f"partial application suspected: {present} of "
             f"{len(splits)} new profiles already exist")

    # ---------- PRE-STATE GATES ----------
    pre = counts(cur)
    for t in TABLES:
        if pre[t] != ec[f"{t}_before"]:
            fail(f"pre-state {t}={pre[t]} != expected "
                 f"{ec[f'{t}_before']}")
    print("pre-state counts OK:", pre)

    for s in splits:
        hit = cur.execute("SELECT person_id FROM persons WHERE "
                          "name=?", (s["new_person"]["name"],)
                          ).fetchone()
        if hit:
            fail(f"name collision: {s['new_person']['name']!r} "
                 f"already exists as person {hit[0]}; package "
                 "must be re-armed")
    print("name collision check OK")

    for s in splits:
        pid = s["from_person_id"]
        prow = cur.execute(
            "SELECT name, birth_info, death_info FROM persons "
            "WHERE person_id=?", (pid,)).fetchone()
        if not prow or tuple(prow) != (s["from_name"],
                                       s["from_birth_info"],
                                       s["from_death_info"]):
            fail(f"person gate failed for {pid}: {prow}")
        fs = fact_set(cur, pid)
        if fs != sorted(s["facts_expected"]):
            fail(f"fact set gate failed for {pid}: {fs} != "
                 f"{sorted(s['facts_expected'])}")
        rr = rel_rows(cur, pid)
        armed = sorted((r["id"], r["a"], r["b"], r["type"])
                       for r in s["relationship_rows_expected"])
        if rr != armed:
            fail(f"relationship gate failed for {pid}: {rr} != "
                 f"{armed}")
        prs = sorted((r[0], r[1], r[2]) for r in cur.execute(
            "SELECT id, photo_id, is_primary FROM person_photos "
            "WHERE person_id=?", (pid,)))
        armed_prs = sorted((r["row_id"], r["photo_id"],
                            r["is_primary"])
                           for r in s["photo_rows_expected"])
        if prs != armed_prs:
            fail(f"photo gate failed for {pid}: {prs} != "
                 f"{armed_prs}")
    print("per-profile gates OK (person row, facts, "
          "relationships, photos)")

    for d in SPEC["detach_facts"]:
        row = cur.execute("SELECT person_id FROM facts WHERE "
                          "fact_id=?", (d["fact_id"],)).fetchone()
        if not row or row[0] != d["person_id"]:
            fail(f"detach fact gate failed for fact "
                 f"{d['fact_id']}: {row}")
    for d in SPEC["detach_relationships"]:
        row = cur.execute(
            "SELECT person_a_id, person_b_id, relationship_type "
            "FROM relationships WHERE id=?",
            (d["row_id"],)).fetchone()
        if not row or tuple(row) != (d["a"], d["b"], d["type"]):
            fail(f"detach relationship gate failed for row "
                 f"{d['row_id']}: {row}")
    for rp in SPEC["repoint_relationships"]:
        row = cur.execute(
            "SELECT person_a_id, person_b_id FROM relationships "
            "WHERE id=?", (rp["row_id"],)).fetchone()
        if not row or row[rp["field"]] != rp["from_person_id"]:
            fail(f"repoint gate failed for row {rp['row_id']}: "
                 f"{row}")
    for cs in SPEC["citation_supersede"]:
        row = cur.execute(
            "SELECT fact_id, evidence_text FROM citations WHERE "
            "citation_id=?", (cs["citation_id"],)).fetchone()
        if not row or row[0] != cs["fact_id"]:
            fail(f"supersede gate failed for citation "
                 f"{cs['citation_id']}: {row}")
    for dp in SPEC["detach_photos"]:
        row = cur.execute(
            "SELECT person_id, photo_id FROM person_photos "
            "WHERE id=?", (dp["person_photo_row_id"],)).fetchone()
        if not row or tuple(row) != (dp["person_id"],
                                     dp["photo_id"]):
            fail(f"detach photo gate failed for row "
                 f"{dp['person_photo_row_id']}: {row}")
        # If the catalog primary for this photo points at the
        # profile, the apply clears it; that needs the column to
        # be nullable. Check before changing anything.
        upc = cur.execute(
            "SELECT * FROM unified_photo_catalog WHERE "
            "photo_id=?", (dp["photo_id"],)).fetchone()
        if upc is not None and "primary_person_id" in upc.keys() \
                and upc["primary_person_id"] == dp["person_id"]:
            info = {r[1]: r for r in cur.execute(
                "PRAGMA table_info(unified_photo_catalog)")}
            col = info.get("primary_person_id")
            if col is not None and col[3] and col[4] is None:
                fail("unified_photo_catalog.primary_person_id "
                     "is NOT NULL with no default and photo "
                     f"{dp['photo_id']} points at person "
                     f"{dp['person_id']}; cannot clear the "
                     "catalog primary. Re-arm the package.")
    print("detach/repoint/supersede/photo-detach gates OK")

    # ---------- APPLY ----------
    register = {"package": SPEC["package"], "date": SPEC["date"],
                "detached_facts": [],
                "detached_relationships": [],
                "detached_photos": []}
    ids = {}
    for s in splits:
        p = s["new_person"]
        cur.execute(
            "INSERT INTO persons (name, source_page, birth_info,"
            " death_info, notes, dataset_source, first_name,"
            " middle_name, maiden_name, married_last_name,"
            " evidence_level) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (p["name"], p["source_page"], p["birth_info"],
             p["death_info"], p["notes"], p["dataset_source"],
             p["first_name"], p["middle_name"], p["maiden_name"],
             p["married_last_name"], p["evidence_level"]))
        ids[s["key"]] = cur.lastrowid
    print("new persons:", ids)

    for s in splits:
        for fid in s["facts_move"]:
            cur.execute(
                "UPDATE facts SET person_id=? WHERE fact_id=? "
                "AND person_id=?",
                (ids[s["key"]], fid, s["from_person_id"]))
            if cur.rowcount != 1:
                con.rollback()
                fail(f"fact {fid} was not on "
                     f"{s['from_person_id']} to move; "
                     "rolled back")
    print("facts moved")

    for rp in SPEC["repoint_relationships"]:
        cur.execute(
            f"UPDATE relationships SET {rp['field']}=? WHERE "
            "id=?", (ids[rp["to_split_key"]], rp["row_id"]))
        if cur.rowcount != 1:
            con.rollback()
            fail(f"repoint of row {rp['row_id']} failed; "
                 "rolled back")
    print("relationships re-pointed")

    for d in SPEC["detach_facts"]:
        f = cur.execute("SELECT * FROM facts WHERE fact_id=?",
                        (d["fact_id"],)).fetchone()
        cits = cur.execute(
            "SELECT * FROM citations WHERE fact_id=?",
            (d["fact_id"],)).fetchall()
        register["detached_facts"].append(
            {"fact": dict(f),
             "citations": [dict(c) for c in cits],
             "reason": d["reason"]})
        cur.execute("DELETE FROM citations WHERE fact_id=?",
                    (d["fact_id"],))
        cur.execute("DELETE FROM facts WHERE fact_id=?",
                    (d["fact_id"],))
    for d in SPEC["detach_relationships"]:
        r = cur.execute("SELECT * FROM relationships WHERE "
                        "id=?", (d["row_id"],)).fetchone()
        register["detached_relationships"].append(
            {"relationship": dict(r), "reason": d["reason"]})
        cur.execute("DELETE FROM relationships WHERE id=?",
                    (d["row_id"],))
    print("detached to register:",
          [d["fact_id"] for d in SPEC["detach_facts"]],
          [d["row_id"] for d in SPEC["detach_relationships"]])

    for dp in SPEC["detach_photos"]:
        prow = cur.execute(
            "SELECT * FROM person_photos WHERE id=?",
            (dp["person_photo_row_id"],)).fetchone()
        upc = cur.execute(
            "SELECT * FROM unified_photo_catalog WHERE "
            "photo_id=?", (dp["photo_id"],)).fetchone()
        pcat = cur.execute(
            "SELECT * FROM photo_catalog WHERE photo_id=?",
            (dp["photo_id"],)).fetchone()
        entry = {"person_photo_row": dict(prow),
                 "unified_photo_catalog_row":
                     dict(upc) if upc else None,
                 "photo_catalog_row": dict(pcat) if pcat else None,
                 "reason": dp["reason"],
                 "catalog_primary_cleared": False}
        cur.execute("DELETE FROM person_photos WHERE id=?",
                    (dp["person_photo_row_id"],))
        if dp.get("clear_catalog_primary") and upc is not None \
                and "primary_person_id" in upc.keys() \
                and upc["primary_person_id"] == dp["person_id"]:
            cur.execute(
                "UPDATE unified_photo_catalog SET "
                "primary_person_id=NULL WHERE photo_id=?",
                (dp["photo_id"],))
            entry["catalog_primary_cleared"] = True
        register["detached_photos"].append(entry)
    print("photo detached to register:",
          [dp["photo_id"] for dp in SPEC["detach_photos"]])

    for cs in SPEC["citation_supersede"]:
        row = cur.execute(
            "SELECT evidence_text FROM citations WHERE "
            "citation_id=?", (cs["citation_id"],)).fetchone()
        text = row[0] or ""
        if "Marked SUPERSEDED by bulk-batch1 package" not in text:
            cur.execute(
                "UPDATE citations SET evidence_text=? WHERE "
                "citation_id=?",
                (text + cs["append"], cs["citation_id"]))
    print("citations marked SUPERSEDED:",
          [cs["citation_id"] for cs in SPEC["citation_supersede"]])

    for u in SPEC["person_row_updates"]:
        for col, val in u["set"].items():
            cur.execute(f"UPDATE persons SET {col}=? WHERE "
                        "person_id=?", (val, u["person_id"]))

    for n in SPEC["notes_appends"]:
        row = cur.execute("SELECT notes FROM persons WHERE "
                          "person_id=?", (n["person_id"],)
                          ).fetchone()
        if row is None:
            con.rollback()
            fail(f"notes append target {n['person_id']} not "
                 "found; rolled back")
        notes = row[0] or ""
        if MARKER not in notes:
            notes = (notes + f"\n{MARKER} " + n["text"]).strip()
            cur.execute("UPDATE persons SET notes=? WHERE "
                        "person_id=?", (notes, n["person_id"]))
    print("person rows updated; notes appended")

    # ---------- POST-STATE GATES ----------
    def bad(msg):
        con.rollback()
        fail(msg + "; rolled back")

    after = counts(cur)
    for t in TABLES:
        if after[t] != ec[f"{t}_after"]:
            bad(f"post-state {t}={after[t]} != expected "
                f"{ec[f'{t}_after']}")
    for s in splits:
        pid = s["from_person_id"]
        if fact_set(cur, pid) != sorted(s["facts_keep"]):
            bad(f"post fact set wrong for {pid}: "
                f"{fact_set(cur, pid)}")
        nid = ids[s["key"]]
        if fact_set(cur, nid) != sorted(s["facts_move"]):
            bad(f"post fact set wrong for new profile {nid}")
        hit = cur.execute("SELECT person_id FROM persons WHERE "
                          "name=?", (s["new_person"]["name"],)
                          ).fetchone()
        if not hit or hit[0] != nid:
            bad(f"post read-back of new person "
                f"{s['new_person']['name']!r} failed")
    if rel_rows(cur, 14):
        bad(f"profile 14 still has relationship rows: "
            f"{rel_rows(cur, 14)}")
    cott = ids["cott1831"]
    cott_rels = rel_rows(cur, cott)
    if sorted((r[1], r[2], r[3]) for r in cott_rels) != \
            sorted([(cott, 12, "child_of"),
                    (12, cott, "parent_of")]):
        bad(f"new Cott profile relationships wrong: {cott_rels}")
    for pid, want in ((135, 1), (2470, 2), (4906, 0), (7356, 3)):
        got = len(rel_rows(cur, pid))
        if got != want:
            bad(f"post relationship count for {pid}: {got} "
                f"!= {want}")
    for cs in SPEC["citation_supersede"]:
        text = cur.execute(
            "SELECT evidence_text FROM citations WHERE "
            "citation_id=?", (cs["citation_id"],)).fetchone()[0]
        if "Marked SUPERSEDED by bulk-batch1 package" not in \
                (text or ""):
            bad(f"SUPERSEDED marker missing on citation "
                f"{cs['citation_id']}")
    prow = cur.execute(
        "SELECT name, birth_info, death_info FROM persons "
        "WHERE person_id=7356").fetchone()
    if tuple(prow) != ("Frederick Seeney", "unknown", "unknown"):
        bad(f"post read-back of 7356 failed: {prow}")
    if cur.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        bad("PRAGMA integrity_check failed")
    print("post-state counts OK:", after)

    con.commit()
    con.close()
    (HERE / "unassigned_evidence_register.json").write_text(
        json.dumps(register, indent=1, default=str))
    print("register written:",
          len(register["detached_facts"]), "facts,",
          len(register["detached_relationships"]),
          "relationships,", len(register["detached_photos"]),
          "photos")
    print("COMMITTED. New person ids:", ids)

    # ---------- EXPORT ----------
    candidates = [p for pat in (
        "export_static_build_for_vercel.py",
        "pipeline/export/export_static_build_for_vercel.py",
        "export_data.py", "pipeline/export*.py",
        "scripts/export*.py", "*/export_data.py")
        for p in glob.glob(pat)]
    if candidates:
        print("running export:", candidates[0])
        subprocess.run([sys.executable, candidates[0]], check=True)
    else:
        print("WARNING: no export script found; run the pipeline "
              "export before committing.")


if __name__ == "__main__":
    main()
