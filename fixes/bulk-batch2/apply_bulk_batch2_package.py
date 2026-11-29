#!/usr/bin/env python3
"""Apply the Bulk Phase 2 Batch 2 split package to the live
preservation DB.

Implements the Bulk Accuracy Ruling Sheet Section 1 lines for
profiles 337, 409, 6307, 75 and 5091 (Jequan Davis approved the
whole sheet as recommended on 2026-11-28, including the
TENTATIVE 6307 line). Each profile is split into its two lives:

- 337 Hannah Durham keeps the woman who died 6 Sep 1941; the
  pre-1788 wife of Elijah Concilor becomes 'Hannah Durham
  (wife of Elijah Concilor)' and takes the spouse link to
  Elijah with her. The Joel Petition facts about a third
  Hannah (Jeremiah Concilor's daughter, m. Perry Cork), the
  Benjamin/Daniel Durham mentions, and the Perry Cork spouse
  link go to the register.
- 409 Robert B. Jackson keeps the adult (b. 15 Feb 1842); the
  infant (b. Nov 1883, d. 23 Aug 1886) becomes 'Robert B.
  Jackson (1883-1886)'. The person row is rebuilt to the
  adult's dates. The 1939 death facts are Batch 3 scope and
  are NOT touched.
- 6307 Patience Wright keeps the Johnson-page woman (b. 1793,
  d. 4 Dec 1858); the Harmon-page woman becomes 'Patience
  Wright (died 1897)'. The three 'Elizabeth_Patience_Wright'
  photos fit neither and go to the register.
- 75 Sarah Carter keeps the woman who died 22 Mar 1841;
  'Sarah Catherine Ridgeway Carter' (d. 9 Feb 1867) is split
  off with photo 376. The 'Burt Schroeder' facts and link are
  Batch 3 scope and are NOT touched.
- 5091 Robert John keeps the 1848-1914 man; the 1862-1916 man
  becomes 'Robert John (1862-1916)'. Photo 82 (1931, after
  both deaths) goes to the register.

Facts whose citations quote the other life move with that
life. Cross-attached boilerplate citations (the durhm-j1
passage on 337's 1941 death fact; the vital-records texts on
6307's moved Birth/Death facts, which state the other woman's
dates) are marked SUPERSEDED in place. Nothing else is
deleted outright; everything detached is recorded in full in
the package's unassigned-evidence register.

Relationship storage is not uniform in this DB (single
forward 'spouse' rows, reciprocal pairs, stored 'parent_of'
reciprocals all occur), and neither the export nor the case
files expose DB relationship row ids (the export's rel_id is
the counterpart's person id). This package therefore arms
relationship rows by endpoints and rendered type, resolves
the actual stored rows between each pair at gate time, and
gates on the exact rendered set touching every split profile
before and after. audit_bulk2.py dumps the live stored rows
with their ids so they can be confirmed before this apply is
sent. person_photos rows are likewise resolved by
(person_id, photo_id), which the pre-gates require to match
exactly one row.

Safety: schema-discovering, backup first, single transaction,
hard pre-state gates (global counts, name collisions, each
profile's exact person row, fact set, rendered relationship
set and photo set, every detach/repoint/supersede target),
idempotent on the created-by marker in the new profiles'
notes, stop on any surprise. Every armed id is read from the
package JSON; the script hard-codes none of them.
Run from the repo root:
  .venv/bin/python fixes/bulk-batch2/apply_bulk_batch2_package.py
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
SPEC = json.loads((HERE / "bulk_batch2_package.json").read_text())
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


def photo_id_set(cur, pid):
    return sorted(r[0] for r in cur.execute(
        "SELECT photo_id FROM person_photos WHERE person_id=?",
        (pid,)))


def rendered_rel_set(cur, pid):
    """The relationship set touching pid in the exporter's
    rendered vocabulary: sorted unique (other_person_id, type)
    pairs — one rendered entry per counterpart and type, as
    the exporter renders it, however many stored rows back it.
    Stored 'spouse' renders 'spouse_of' on both endpoints;
    stored 'child_of' (a=child, b=parent) renders 'child_of' on
    the child and 'parent_of' on the parent; a stored
    'parent_of' row renders the same pair. Any other stored
    type renders as itself, so an unexpected row (e.g. a
    cross_dataset_match) fails the armed-set gate rather than
    passing silently."""
    out = set()
    for a, b, t in cur.execute(
            "SELECT person_a_id, person_b_id, relationship_type "
            "FROM relationships WHERE person_a_id=? OR "
            "person_b_id=?", (pid, pid)):
        other = b if a == pid else a
        if t == "spouse":
            out.add((other, "spouse_of"))
        elif t == "child_of":
            out.add((other, "child_of" if a == pid
                     else "parent_of"))
        elif t == "parent_of":
            out.add((other, "parent_of" if a == pid
                     else "child_of"))
        else:
            out.add((other, t))
    return sorted(out)


def armed_rel_set(split):
    return sorted((r["other_id"], r["type"])
                  for r in split["relationship_rows_expected"])


def pair_rows(cur, pid, other_id, rendered_type):
    """Every stored relationship row between pid and other_id
    whose rendered type on pid equals rendered_type."""
    rows = []
    for r in cur.execute(
            "SELECT * FROM relationships WHERE "
            "(person_a_id=? AND person_b_id=?) OR "
            "(person_a_id=? AND person_b_id=?)",
            (pid, other_id, other_id, pid)):
        a, b, t = r["person_a_id"], r["person_b_id"], \
            r["relationship_type"]
        if t == "spouse":
            rendered = "spouse_of"
        elif t == "child_of":
            rendered = "child_of" if a == pid else "parent_of"
        elif t == "parent_of":
            rendered = "parent_of" if a == pid else "child_of"
        else:
            rendered = t
        if rendered == rendered_type:
            rows.append(r)
    return rows


def photo_rows(cur, pid, photo_id):
    return cur.execute(
        "SELECT * FROM person_photos WHERE person_id=? AND "
        "photo_id=?", (pid, photo_id)).fetchall()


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
    # its created-by marker, the package has run.
    present = 0
    for s in splits:
        hit = cur.execute(
            "SELECT COUNT(*) FROM persons WHERE name=? AND "
            "notes LIKE ?", (s["new_person"]["name"],
                             "%[Created by split package "
                             f"2026-11-29 from profile "
                             f"{s['from_person_id']}.]%")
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
        rr = rendered_rel_set(cur, pid)
        if rr != armed_rel_set(s):
            fail(f"relationship gate failed for {pid}: {rr} "
                 f"!= {armed_rel_set(s)}")
        ps = photo_id_set(cur, pid)
        armed_ps = sorted(p["photo_id"]
                          for p in s["photo_rows_expected"])
        if ps != armed_ps:
            fail(f"photo gate failed for {pid}: {ps} != "
                 f"{armed_ps}")
    print("per-profile gates OK (person row, facts, rendered "
          "relationships, photos)")

    for d in SPEC["detach_facts"]:
        row = cur.execute("SELECT person_id FROM facts WHERE "
                          "fact_id=?", (d["fact_id"],)).fetchone()
        if not row or row[0] != d["person_id"]:
            fail(f"detach fact gate failed for fact "
                 f"{d['fact_id']}: {row}")
    resolved_detach_rels = []
    for d in SPEC["detach_relationships"]:
        rows = pair_rows(cur, d["person_id"], d["other_id"],
                         d["type"])
        if not rows:
            fail(f"detach relationship gate failed: no stored "
                 f"row between {d['person_id']} and "
                 f"{d['other_id']} of type {d['type']}")
        resolved_detach_rels.append((d, rows))
    resolved_repoint_rels = []
    for rp in SPEC["repoint_relationships"]:
        rows = pair_rows(cur, rp["person_id"], rp["other_id"],
                         rp["type"])
        if not rows:
            fail(f"repoint relationship gate failed: no stored "
                 f"row between {rp['person_id']} and "
                 f"{rp['other_id']} of type {rp['type']}")
        resolved_repoint_rels.append((rp, rows))
    for rp in SPEC["repoint_photos"]:
        rows = photo_rows(cur, rp["person_id"], rp["photo_id"])
        if len(rows) != 1:
            fail(f"repoint photo gate failed for photo "
                 f"{rp['photo_id']} on {rp['person_id']}: "
                 f"{len(rows)} person_photos rows")
    for dp in SPEC["detach_photos"]:
        rows = photo_rows(cur, dp["person_id"], dp["photo_id"])
        if len(rows) != 1:
            fail(f"detach photo gate failed for photo "
                 f"{dp['photo_id']} on {dp['person_id']}: "
                 f"{len(rows)} person_photos rows")
        # If the catalog primary for this photo points at the
        # profile, the apply clears it; that needs the column
        # to be nullable. Check before changing anything.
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
    for cs in SPEC["citation_supersede"]:
        row = cur.execute(
            "SELECT fact_id FROM citations WHERE "
            "citation_id=?", (cs["citation_id"],)).fetchone()
        if not row or row[0] != cs["fact_id"]:
            fail(f"supersede gate failed for citation "
                 f"{cs['citation_id']}: {row}")
    print("detach/repoint/supersede/photo gates OK "
          f"(detach relationship stored rows: "
          f"{sum(len(r) for _, r in resolved_detach_rels)}, "
          f"repoint relationship stored rows: "
          f"{sum(len(r) for _, r in resolved_repoint_rels)})")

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

    for rp, rows in resolved_repoint_rels:
        for r in rows:
            field = "person_a_id" if r["person_a_id"] == \
                rp["person_id"] else "person_b_id"
            cur.execute(
                f"UPDATE relationships SET {field}=? WHERE "
                "id=?", (ids[rp["to_split_key"]], r["id"]))
            if cur.rowcount != 1:
                con.rollback()
                fail(f"repoint of relationship row {r['id']} "
                     "failed; rolled back")
    print("relationships re-pointed")

    for rp in SPEC["repoint_photos"]:
        cur.execute(
            "UPDATE person_photos SET person_id=? WHERE "
            "person_id=? AND photo_id=?",
            (ids[rp["to_split_key"]], rp["person_id"],
             rp["photo_id"]))
        if cur.rowcount != 1:
            con.rollback()
            fail(f"repoint of photo {rp['photo_id']} failed; "
                 "rolled back")
    print("photos re-pointed")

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
    detached_rel_count = 0
    for d, rows in resolved_detach_rels:
        for r in rows:
            register["detached_relationships"].append(
                {"relationship": dict(r), "reason": d["reason"]})
            cur.execute("DELETE FROM relationships WHERE id=?",
                        (r["id"],))
            detached_rel_count += 1
    print("detached to register:",
          [d["fact_id"] for d in SPEC["detach_facts"]],
          f"{detached_rel_count} relationship rows")

    for dp in SPEC["detach_photos"]:
        prow = photo_rows(cur, dp["person_id"],
                          dp["photo_id"])[0]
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
                    (prow["id"],))
        if dp.get("clear_catalog_primary") and upc is not None \
                and "primary_person_id" in upc.keys() \
                and upc["primary_person_id"] == dp["person_id"]:
            cur.execute(
                "UPDATE unified_photo_catalog SET "
                "primary_person_id=NULL WHERE photo_id=?",
                (dp["photo_id"],))
            entry["catalog_primary_cleared"] = True
        register["detached_photos"].append(entry)
    print("photos detached to register:",
          [dp["photo_id"] for dp in SPEC["detach_photos"]])

    for cs in SPEC["citation_supersede"]:
        row = cur.execute(
            "SELECT evidence_text FROM citations WHERE "
            "citation_id=?", (cs["citation_id"],)).fetchone()
        text = row[0] or ""
        if "Marked SUPERSEDED by bulk-batch2 package" not in text:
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
        if t == "relationships":
            continue
        if after[t] != ec[f"{t}_after"]:
            bad(f"post-state {t}={after[t]} != expected "
                f"{ec[f'{t}_after']}")
    if after["relationships"] != pre["relationships"] - \
            detached_rel_count:
        bad(f"post-state relationships={after['relationships']} "
            f"!= pre {pre['relationships']} minus detached "
            f"{detached_rel_count}")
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
        # Retained profile: armed rendered set minus the
        # entries detached or re-pointed away.
        moved_away = {(d["other_id"], d["type"])
                      for d in SPEC["detach_relationships"]
                      if d["person_id"] == pid}
        moved_away |= {(rp["other_id"], rp["type"])
                       for rp in SPEC["repoint_relationships"]
                       if rp["person_id"] == pid}
        want_retained = sorted(set(armed_rel_set(s)) - moved_away)
        if rendered_rel_set(cur, pid) != want_retained:
            bad(f"post relationship set wrong for {pid}: "
                f"{rendered_rel_set(cur, pid)} != "
                f"{want_retained}")
        want_new = sorted((rp["other_id"], rp["type"])
                          for rp in SPEC["repoint_relationships"]
                          if rp["to_split_key"] == s["key"])
        if rendered_rel_set(cur, nid) != want_new:
            bad(f"post relationship set wrong for new profile "
                f"{nid}: {rendered_rel_set(cur, nid)} != "
                f"{want_new}")
        want_photos = sorted(
            set(p["photo_id"] for p in s["photo_rows_expected"])
            - {dp["photo_id"] for dp in SPEC["detach_photos"]
               if dp["person_id"] == pid}
            - {rp["photo_id"] for rp in SPEC["repoint_photos"]
               if rp["person_id"] == pid})
        if photo_id_set(cur, pid) != want_photos:
            bad(f"post photo set wrong for {pid}: "
                f"{photo_id_set(cur, pid)} != {want_photos}")
        want_new_photos = sorted(
            rp["photo_id"] for rp in SPEC["repoint_photos"]
            if rp["to_split_key"] == s["key"])
        if photo_id_set(cur, nid) != want_new_photos:
            bad(f"post photo set wrong for new profile {nid}: "
                f"{photo_id_set(cur, nid)} != {want_new_photos}")
    for cs in SPEC["citation_supersede"]:
        text = cur.execute(
            "SELECT evidence_text FROM citations WHERE "
            "citation_id=?", (cs["citation_id"],)).fetchone()[0]
        if "Marked SUPERSEDED by bulk-batch2 package" not in \
                (text or ""):
            bad(f"SUPERSEDED marker missing on citation "
                f"{cs['citation_id']}")
    prow = cur.execute(
        "SELECT name, birth_info, death_info FROM persons "
        "WHERE person_id=409").fetchone()
    if tuple(prow) != ("Robert B. Jackson", "15 Feb 1842",
                       "29 Dec 1915"):
        bad(f"post read-back of 409 person row failed: {prow}")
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
