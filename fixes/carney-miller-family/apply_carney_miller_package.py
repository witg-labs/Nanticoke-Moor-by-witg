#!/usr/bin/env python3
"""Apply the Carney-Miller family package to the live preservation DB.

Creates the record-proven Carney and Miller profiles (Thomas Carney,
Debrix Miller the elder, Enoch D. Miller, Phoebe A. Carney Miller,
Delorix Miller, Thomas Miller, Ella Frances Miller), links the
existing probate-cluster profiles (2204, 2205, 2207, 2210, 2211, 2212)
and Elizabeth Miller Parrish (6459) into the family, splits the elder
Debrix off profile 175, and moves portrait photo 1527 from the two
wrong profiles (1693, 2208) to the new Enoch and Phoebe profiles.

Safety: schema-discovering, backup first, single transaction, hard
pre-state gates (including a name-collision check on every planned
new profile name), idempotent on its marker, stop on any surprise.
Run from the repo root:  .venv/bin/python fixes/carney-miller-family/apply_carney_miller_package.py
Then run the pipeline export and commit the package files plus the
regenerated frontend/public/api/** exports.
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
SPEC = json.loads((HERE / "carney_miller_package.json").read_text())
MARKER = SPEC["marker"]
DB = Path("preservation_output/genealogy_preservation.db")


def fail(msg):
    print("ABORT:", msg)
    sys.exit(1)


def dataset_from_source(cur, sid):
    row = cur.execute("SELECT dataset FROM sources WHERE source_id=?",
                      (sid,)).fetchone()
    if row is None:
        fail(f"dataset_from_source: source {sid} not found")
    return row[0]


def resolve_sources(cur, spec):
    """Idempotent: reuse a source row with the same title if present."""
    out = {}
    for s in spec["new_sources"]:
        row = cur.execute("SELECT source_id FROM sources WHERE title=?",
                          (s["title"],)).fetchone()
        if row:
            out[s["key"]] = row[0]
            continue
        ds = s.get("dataset_literal") or dataset_from_source(
            cur, s["dataset_from_source"])
        cur.execute("INSERT INTO sources (title, url, dataset) "
                    "VALUES (?,?,?)", (s["title"], s["url"], ds))
        out[s["key"]] = cur.lastrowid
    return out


def create_person(cur, p, srcmap):
    cur.execute(
        "INSERT INTO persons (name, source_page, birth_info, death_info,"
        " notes, dataset_source, first_name, middle_name, maiden_name,"
        " married_last_name, evidence_level) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (p["name"], p["source_page"], p["birth_info"], p["death_info"],
         p["notes"], p["dataset_source"], p["first_name"], p["middle_name"],
         p["maiden_name"], p["married_last_name"], p["evidence_level"]))
    pid = cur.lastrowid
    for f in p["facts"]:
        cur.execute(
            "INSERT INTO facts (person_id, fact_type, date_string,"
            " place_string, value_string) VALUES (?,?,?,?,?)",
            (pid, f["fact_type"], f["date_string"], f["place_string"],
             f["value_string"]))
        fid = cur.lastrowid
        for c in f["citations"]:
            sid = c["source_id"] if "source_id" in c else srcmap[c["source"]]
            cur.execute(
                "INSERT INTO citations (fact_id, source_id, evidence_text)"
                " VALUES (?,?,?)", (fid, sid, c["evidence_text"]))
    return pid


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

    # Idempotency: if Phoebe's new profile already carries the marker
    # via its created notes, the package has run.
    done = cur.execute(
        "SELECT COUNT(*) FROM persons WHERE name=? AND notes LIKE ?",
        ("Phoebe A. Carney Miller", "%Carney-Miller package%")).fetchone()[0]
    if done:
        print("ALREADY APPLIED (marker present); nothing to do.")
        return

    # ---------- PRE-STATE GATES ----------
    counts = {t: cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("persons", "facts", "relationships", "sources",
                        "person_photos")}
    for t, key in (("persons", "persons_before"), ("facts", None),
                   ("relationships", "relationships_before"),
                   ("sources", "sources_before"),
                   ("person_photos", "person_photos_before")):
        if key and counts[t] != ec[key]:
            fail(f"pre-state {t}={counts[t]} != expected {ec[key]}")
    print("pre-state counts OK:", counts)

    for p in SPEC["new_persons"]:
        hit = cur.execute("SELECT person_id FROM persons WHERE name=?",
                          (p["name"],)).fetchone()
        if hit:
            fail(f"name collision: {p['name']!r} already exists as "
                 f"person {hit[0]}; package must be re-armed")
    print("name collision check OK")

    for d in SPEC["detach_facts"]:
        row = cur.execute(
            "SELECT person_id, fact_type, date_string FROM facts "
            "WHERE fact_id=?", (d["fact_id"],)).fetchone()
        if not row or row[0] != d["person_id"] or row[1] != d["fact_type"] \
                or row[2] != d["date_string"]:
            fail(f"detach gate failed for fact {d['fact_id']}: {row}")
    for m in SPEC["move_facts"]:
        row = cur.execute("SELECT person_id FROM facts WHERE fact_id=?",
                          (m["fact_id"],)).fetchone()
        if not row or row[0] != m["from_person"]:
            fail(f"move gate failed for fact {m['fact_id']}: {row}")
    f175 = cur.execute("SELECT COUNT(*) FROM facts WHERE person_id=175"
                       ).fetchone()[0]
    f6459 = cur.execute("SELECT COUNT(*) FROM facts WHERE person_id=6459"
                        ).fetchone()[0]
    if f175 != ec["facts_175_before"] or f6459 != ec["facts_6459_before"]:
        fail(f"fact count gates: 175={f175}, 6459={f6459}")
    rp = SPEC["repoint_spouse_row"]
    row = cur.execute(
        "SELECT person_a_id, person_b_id, relationship_type FROM "
        "relationships WHERE id=?", (rp["row_id"],)).fetchone()
    if not row or (row[0], row[1], row[2]) != (rp["from"][0], rp["from"][1],
                                              "spouse"):
        fail(f"spouse row gate failed: {row}")
    for rid in SPEC["photo_ops"]["delete_person_photo_rows"]:
        row = cur.execute(
            "SELECT person_id, photo_id FROM person_photos WHERE id=?",
            (rid,)).fetchone()
        if not row or row[1] != SPEC["photo_ops"]["photo_id"]:
            fail(f"person_photos gate failed for row {rid}: {row}")
    print("armed row gates OK")

    # ---------- APPLY ----------
    srcmap = resolve_sources(cur, SPEC)
    print("sources:", srcmap)
    ids = {}
    for p in SPEC["new_persons"]:
        ids[p["key"]] = create_person(cur, p, srcmap)
    print("new persons:", ids)

    def pid(x):
        return ids[x] if isinstance(x, str) else x

    for r in SPEC["relationships_new"]:
        cur.execute(
            "INSERT INTO relationships (person_a_id, person_b_id,"
            " relationship_type, evidence_text, certainty)"
            " VALUES (?,?,?,?,?)",
            (pid(r["a"]), pid(r["b"]), r["type"], r["evidence_text"],
             r["certainty"]))
    cur.execute("UPDATE relationships SET person_b_id=? WHERE id=?",
                (ids[rp["to_b_key"]], rp["row_id"]))

    for m in SPEC["move_facts"]:
        cur.execute("UPDATE facts SET person_id=? WHERE fact_id=?",
                    (ids[m["to_key"]], m["fact_id"]))

    register = []
    for d in SPEC["detach_facts"]:
        f = cur.execute("SELECT * FROM facts WHERE fact_id=?",
                        (d["fact_id"],)).fetchone()
        cits = cur.execute("SELECT * FROM citations WHERE fact_id=?",
                           (d["fact_id"],)).fetchall()
        register.append({"fact": dict(f),
                         "citations": [dict(c) for c in cits],
                         "reason": "Enrichment boilerplate; citations quote "
                                   "no life matching the profile."})
        cur.execute("DELETE FROM citations WHERE fact_id=?",
                    (d["fact_id"],))
        cur.execute("DELETE FROM facts WHERE fact_id=?", (d["fact_id"],))
    (HERE / "unassigned_evidence_register.json").write_text(
        json.dumps(register, indent=1, default=str))
    print("detached to register:", [d["fact_id"] for d in SPEC["detach_facts"]])

    for a in SPEC["add_facts_existing"]:
        cur.execute(
            "INSERT INTO facts (person_id, fact_type, date_string,"
            " place_string, value_string) VALUES (?,?,?,?,?)",
            (a["person_id"], a["fact_type"], a["date_string"],
             a["place_string"], a["value_string"]))
        fid = cur.lastrowid
        for c in a["citations"]:
            cur.execute(
                "INSERT INTO citations (fact_id, source_id, evidence_text)"
                " VALUES (?,?,?)", (fid, c["source_id"], c["evidence_text"]))

    for u in SPEC["person_row_updates"]:
        for col, val in u["set"].items():
            cur.execute(f"UPDATE persons SET {col}=? WHERE person_id=?",
                        (val, u["person_id"]))

    for n in SPEC["notes_appends"]:
        row = cur.execute("SELECT notes FROM persons WHERE person_id=?",
                          (n["person_id"],)).fetchone()
        notes = row[0] or ""
        if MARKER not in notes:
            notes = (notes + f"\n{MARKER} " + n["text"]).strip()
            cur.execute("UPDATE persons SET notes=? WHERE person_id=?",
                        (notes, n["person_id"]))

    po = SPEC["photo_ops"]
    for rid in po["delete_person_photo_rows"]:
        cur.execute("DELETE FROM person_photos WHERE id=?", (rid,))
    for key in po["attach_to_keys"]:
        cur.execute(
            "INSERT INTO person_photos (person_id, photo_id,"
            " confidence_score, is_primary) VALUES (?,?,1.0,1)",
            (ids[key], po["photo_id"]))
    new_primary = ids[po["catalog_primary_key"]]
    for tbl in ("unified_photo_catalog", "photo_catalog"):
        cur.execute(
            f"UPDATE {tbl} SET primary_person_id=?, primary_person_name=?"
            " WHERE photo_id=?",
            (new_primary, po["catalog_primary_name"], po["photo_id"]))

    # ---------- POST-STATE GATES ----------
    after = {t: cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
             for t in ("persons", "facts", "relationships", "sources",
                       "person_photos")}
    for t, key in (("persons", "persons_after"), ("facts", "facts_after"),
                   ("relationships", "relationships_after"),
                   ("sources", "sources_after"),
                   ("person_photos", "person_photos_after")):
        if after[t] != ec[key]:
            con.rollback()
            fail(f"post-state {t}={after[t]} != expected {ec[key]}; "
                 "rolled back")
    f175 = cur.execute("SELECT COUNT(*) FROM facts WHERE person_id=175"
                       ).fetchone()[0]
    f6459 = cur.execute("SELECT COUNT(*) FROM facts WHERE person_id=6459"
                        ).fetchone()[0]
    if f175 != ec["facts_175_after"] or f6459 != ec["facts_6459_after"]:
        con.rollback()
        fail(f"post fact counts: 175={f175}, 6459={f6459}; rolled back")
    print("post-state counts OK:", after)

    con.commit()
    con.close()
    print("COMMITTED. New person ids:", ids)

    # ---------- EXPORT ----------
    candidates = [p for pat in ("export_data.py", "pipeline/export*.py",
                                "scripts/export*.py", "*/export_data.py")
                  for p in glob.glob(pat)]
    if candidates:
        print("running export:", candidates[0])
        subprocess.run([sys.executable, candidates[0]], check=True)
    else:
        print("WARNING: no export script found; run the pipeline export "
              "before committing.")


if __name__ == "__main__":
    main()
