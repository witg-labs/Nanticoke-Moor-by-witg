#!/usr/bin/env python3
"""Apply the Wright line package to the live preservation DB.

Encodes the second documented line between Jequan Davis and Isaac
Clinton Harmon (766), through Clinton's mother Elizabeth Patience
(Wright) Harmon (12036), at the Mitsawokett compiled-source level:
creates David W. Wright (1846-1913), who has no profile; links him
to his wife Emily C. Johnson (7941, linked as-is, her facts
untouched); links Warren Talbert Wright (7989, 'Talbert Wright',
not renamed here) to both parents and to his daughter 12036; and
links Agnes V. Wright (10538) to both parents. Six new relationship
rows in total. Horace E. Wright is deliberately NOT created and
Agnes Beatrice Wright (9964) is NOT linked to a father: whether
profile 8911, already 10538's child, is Horace is unsettled and is
the immediate follow-up package. Profile 493 (a garbled David
Johnson merge) and profile 9963 (Arabella) are fenced out and
untouched.

Safety: schema-discovering, backup first, single transaction, hard
pre-state gates (global counts, the new name free, the three cited
sources' exact rows, every touched profile's name, exact fact set,
and exact relationship rows in both directions, all read from the
live audit), idempotent on its marker, stop on any surprise. Every
armed id is read from the package JSON; the script hard-codes none
of them.
Run from the repo root:  .venv/bin/python fixes/wright-line/apply_wright_line_package.py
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
SPEC = json.loads((HERE / "wright_line_package.json").read_text())
MARKER = SPEC["marker"]
DB = Path("preservation_output/genealogy_preservation.db")


def fail(msg):
    print("ABORT:", msg)
    sys.exit(1)


def create_person(cur, p):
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
            cur.execute(
                "INSERT INTO citations (fact_id, source_id, evidence_text)"
                " VALUES (?,?,?)", (fid, c["source_id"], c["evidence_text"]))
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
    gates = SPEC["gates"]

    # Idempotency: if David W. Wright's new profile already carries
    # the package marker in its created notes, the package has run.
    done = cur.execute(
        "SELECT COUNT(*) FROM persons WHERE name=? AND notes LIKE ?",
        ("David W. Wright (1846-1913)", "%Wright line package%")).fetchone()[0]
    if done:
        print("ALREADY APPLIED (marker present); nothing to do.")
        return

    # ---------- PRE-STATE GATES ----------
    counts = {t: cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("persons", "facts", "citations", "relationships",
                        "sources", "person_photos")}
    for t in counts:
        if counts[t] != ec[f"{t}_before"]:
            fail(f"pre-state {t}={counts[t]} != expected {ec[f'{t}_before']}")
    print("pre-state counts OK:", counts)

    for p in SPEC["new_persons"]:
        hit = cur.execute("SELECT person_id FROM persons WHERE name=?",
                          (p["name"],)).fetchone()
        if hit:
            fail(f"name collision: {p['name']!r} already exists as "
                 f"person {hit[0]}; package must be re-armed")
    print("name collision check OK")

    # Cited sources: exact id, title, url, dataset.
    for s in gates["sources"]:
        row = cur.execute(
            "SELECT title, url, dataset FROM sources WHERE source_id=?",
            (s["source_id"],)).fetchone()
        if not row or tuple(row) != (s["title"], s["url"], s["dataset"]):
            fail(f"source gate failed for {s['source_id']}: {row}")
    print("source gates OK")

    # Touched profiles: exact name, exact fact set (where armed),
    # exact relationship rows in both directions.
    for g in gates["persons"]:
        pid_ = g["person_id"]
        prow = cur.execute(
            "SELECT name FROM persons WHERE person_id=?",
            (pid_,)).fetchone()
        if not prow or prow[0] != g["name"]:
            fail(f"person gate failed for {pid_}: {prow}")
        if g["fact_ids"] is not None:
            fids = sorted(r[0] for r in cur.execute(
                "SELECT fact_id FROM facts WHERE person_id=?", (pid_,)))
            if fids != sorted(g["fact_ids"]):
                fail(f"fact set gate failed for {pid_}: {fids} != "
                     f"{g['fact_ids']}")
        rels = sorted(
            (r[0], r[1], r[2], r[3]) for r in cur.execute(
                "SELECT id, person_a_id, person_b_id, relationship_type "
                "FROM relationships WHERE person_a_id=? OR person_b_id=?",
                (pid_, pid_)))
        armed = sorted((r["id"], r["a"], r["b"], r["type"])
                       for r in g["relationship_rows"])
        if rels != armed:
            fail(f"relationship gate failed for {pid_}: {rels} != {armed}")
    print("armed profile gates OK")

    # ---------- APPLY ----------
    ids = {}
    for p in SPEC["new_persons"]:
        ids[p["key"]] = create_person(cur, p)
    print("new persons:", ids)

    def pid(x):
        return ids[x] if isinstance(x, str) else x

    for r in SPEC["relationships_new"]:
        a, b = pid(r["a"]), pid(r["b"])
        dup = cur.execute(
            "SELECT COUNT(*) FROM relationships WHERE person_a_id=? "
            "AND person_b_id=? AND relationship_type=?",
            (a, b, r["type"])).fetchone()[0]
        if dup:
            fail(f"relationship already exists: {a} -> {b} {r['type']}")
        cur.execute(
            "INSERT INTO relationships (person_a_id, person_b_id,"
            " relationship_type, evidence_text, certainty)"
            " VALUES (?,?,?,?,?)",
            (a, b, r["type"], r["evidence_text"], r["certainty"]))

    for n in SPEC["notes_appends"]:
        row = cur.execute("SELECT notes FROM persons WHERE person_id=?",
                          (n["person_id"],)).fetchone()
        if row is None:
            fail(f"notes append target {n['person_id']} not found")
        notes = row[0] or ""
        if MARKER not in notes:
            notes = (notes + f"\n{MARKER} " + n["text"]).strip()
            cur.execute("UPDATE persons SET notes=? WHERE person_id=?",
                        (notes, n["person_id"]))

    # ---------- POST-STATE GATES ----------
    after = {t: cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
             for t in ("persons", "facts", "citations", "relationships",
                       "sources", "person_photos")}
    for t in after:
        if after[t] != ec[f"{t}_after"]:
            con.rollback()
            fail(f"post-state {t}={after[t]} != expected "
                 f"{ec[f'{t}_after']}; rolled back")
    for p in SPEC["new_persons"]:
        hit = cur.execute("SELECT person_id FROM persons WHERE name=?",
                          (p["name"],)).fetchone()
        if not hit or hit[0] != ids[p["key"]]:
            con.rollback()
            fail(f"post read-back of new person {p['name']!r} failed; "
                 "rolled back")
        n_facts = cur.execute(
            "SELECT COUNT(*) FROM facts WHERE person_id=?",
            (hit[0],)).fetchone()[0]
        if n_facts != len(p["facts"]):
            con.rollback()
            fail(f"post fact count for {p['name']!r}: {n_facts} != "
                 f"{len(p['facts'])}; rolled back")
        for f in p["facts"]:
            for c in f["citations"]:
                n_cit = cur.execute(
                    "SELECT COUNT(*) FROM citations ci JOIN facts fa "
                    "ON ci.fact_id=fa.fact_id WHERE fa.person_id=? "
                    "AND fa.fact_type=? AND ci.source_id=?",
                    (hit[0], f["fact_type"], c["source_id"])).fetchone()[0]
                if n_cit != 1:
                    con.rollback()
                    fail(f"post citation read-back failed for "
                         f"{p['name']!r} {f['fact_type']}; rolled back")
    for r in SPEC["relationships_new"]:
        a, b = pid(r["a"]), pid(r["b"])
        n_rel = cur.execute(
            "SELECT COUNT(*) FROM relationships WHERE person_a_id=? "
            "AND person_b_id=? AND relationship_type=?",
            (a, b, r["type"])).fetchone()[0]
        if n_rel != 1:
            con.rollback()
            fail(f"post relationship read-back failed: {a} -> {b} "
                 f"{r['type']} found {n_rel}; rolled back")
    for g in gates["persons"]:
        if g["fact_ids"] is not None:
            n_facts = cur.execute(
                "SELECT COUNT(*) FROM facts WHERE person_id=?",
                (g["person_id"],)).fetchone()[0]
            if n_facts != ec[f"facts_{g['person_id']}"]:
                con.rollback()
                fail(f"post fact count for {g['person_id']}: {n_facts} "
                     f"!= {ec[f'facts_{g['person_id']}']}; rolled back")
    for n in SPEC["notes_appends"]:
        row = cur.execute("SELECT notes FROM persons WHERE person_id=?",
                          (n["person_id"],)).fetchone()
        if not row or MARKER not in (row[0] or ""):
            con.rollback()
            fail(f"post notes read-back failed for {n['person_id']}; "
                 "rolled back")
    n493 = cur.execute(
        "SELECT COUNT(*) FROM relationships WHERE person_a_id=493 "
        "OR person_b_id=493").fetchone()[0]
    if n493 != 0:
        con.rollback()
        fail(f"post gate: profile 493 gained relationships ({n493}); "
             "rolled back")
    print("post-state counts OK:", after)

    con.commit()
    con.close()
    print("COMMITTED. New person ids:", ids)

    # ---------- EXPORT ----------
    candidates = [p for pat in ("export_static_build_for_vercel.py",
                                "pipeline/export/export_static_build_for_vercel.py",
                                "export_data.py", "pipeline/export*.py",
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
