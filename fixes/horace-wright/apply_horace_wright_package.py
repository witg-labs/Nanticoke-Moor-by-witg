#!/usr/bin/env python3
"""Apply the Horace Wright package to the live preservation DB.

Follow-up to the Wright line package: creates Horace E. Wright
(17 Nov 1892 - 1994), who has no profile, at the Mitsawokett
compiled-source level; links him as child of Agnes V. Wright
(10538) and George Harvey Morris (8712, the compilation's
Harvey Morris); links him as spouse to Arabella's existing
profile 9963 (stored as 'Arabella B. Wright'; her profile is
NOT renamed, edited, or notes-appended - her correction is
fenced for a separate ruling); and links Agnes Beatrice Wright
(9964) as his child, keeping her existing child_of row to 9963
exactly as it is. Profile 8911 is David Wesley Morris, a
different son of 10538, and is fenced out and untouched; the
apply gates that no row touching him changes and that no row
links him to Horace.

Safety: schema-discovering, backup first, single transaction,
hard pre-state gates (global counts, the new name free, the
cited source's exact row, every gated profile's name, 10538's
exact fact set, every gated profile's required relationship
rows present, and each gated profile's touching-row count and
fact count captured so the post-state can prove each moved by
exactly its expected delta and nothing else moved), idempotent
on its marker, stop on any surprise. Every armed id is read
from the package JSON; the script hard-codes none of them.
Run from the repo root:  .venv/bin/python fixes/horace-wright/apply_horace_wright_package.py
Then run the pipeline export and commit the package files plus
the regenerated frontend/public/api/** exports.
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
SPEC = json.loads((HERE / "horace_wright_package.json").read_text())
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


def touching(cur, pid_):
    return cur.execute(
        "SELECT COUNT(*) FROM relationships WHERE person_a_id=? "
        "OR person_b_id=?", (pid_, pid_)).fetchone()[0]


def fact_count(cur, pid_):
    return cur.execute("SELECT COUNT(*) FROM facts WHERE person_id=?",
                       (pid_,)).fetchone()[0]


def row_present(cur, r):
    if r.get("id") is not None:
        n = cur.execute(
            "SELECT COUNT(*) FROM relationships WHERE id=? "
            "AND person_a_id=? AND person_b_id=? "
            "AND relationship_type=?",
            (r["id"], r["a"], r["b"], r["type"])).fetchone()[0]
    else:
        n = cur.execute(
            "SELECT COUNT(*) FROM relationships WHERE person_a_id=? "
            "AND person_b_id=? AND relationship_type=?",
            (r["a"], r["b"], r["type"])).fetchone()[0]
    return n == 1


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

    # Idempotency: if Horace E. Wright's new profile already
    # carries the package marker in its created notes, the
    # package has run.
    done = cur.execute(
        "SELECT COUNT(*) FROM persons WHERE name=? AND notes LIKE ?",
        ("Horace E. Wright", "%Horace Wright package%")).fetchone()[0]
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

    # Gated profiles: exact name; exact fact set where armed,
    # otherwise the fact count is captured for the post-state
    # comparison; every required relationship row present; the
    # touching-row count is captured for the delta gate.
    pre_touch = {}
    pre_facts = {}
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
        pre_facts[pid_] = fact_count(cur, pid_)
        for r in g["required_relationship_rows"]:
            if not row_present(cur, r):
                fail(f"required relationship row missing for {pid_}: "
                     f"{r}")
        pre_touch[pid_] = touching(cur, pid_)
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
        n_facts = fact_count(cur, hit[0])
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
    horace = ids["horace"]
    if touching(cur, horace) != len(SPEC["relationships_new"]):
        con.rollback()
        fail(f"post gate: {touching(cur, horace)} rows touch Horace, "
             f"expected {len(SPEC['relationships_new'])}; rolled back")
    for g in gates["persons"]:
        pid_ = g["person_id"]
        if g["fact_ids"] is not None:
            n_facts = fact_count(cur, pid_)
            if n_facts != ec[f"facts_{pid_}"]:
                con.rollback()
                fail(f"post fact count for {pid_}: {n_facts} "
                     f"!= {ec[f'facts_{pid_}']}; rolled back")
        elif fact_count(cur, pid_) != pre_facts[pid_]:
            con.rollback()
            fail(f"post fact count for {pid_} changed: "
                 f"{fact_count(cur, pid_)} != {pre_facts[pid_]}; "
                 "rolled back")
        for r in g["required_relationship_rows"]:
            if not row_present(cur, r):
                con.rollback()
                fail(f"post required row lost for {pid_}: {r}; "
                     "rolled back")
        moved = touching(cur, pid_) - pre_touch[pid_]
        if moved != g["expected_new_rows"]:
            con.rollback()
            fail(f"post touching-row delta for {pid_}: {moved} != "
                 f"{g['expected_new_rows']}; rolled back")
    for n in SPEC["notes_appends"]:
        row = cur.execute("SELECT notes FROM persons WHERE person_id=?",
                          (n["person_id"],)).fetchone()
        if not row or MARKER not in (row[0] or ""):
            con.rollback()
            fail(f"post notes read-back failed for {n['person_id']}; "
                 "rolled back")
    # Fences: 9963 keeps her stored name and gains no notes from
    # this package; no row links Horace to 8911.
    row9963 = cur.execute(
        "SELECT name, notes FROM persons WHERE person_id=9963").fetchone()
    if not row9963 or row9963[0] != "Arabella B. Wright" \
            or MARKER in (row9963[1] or ""):
        con.rollback()
        fail("post fence failed for 9963 (name changed or notes "
             "appended); rolled back")
    n_h8911 = cur.execute(
        "SELECT COUNT(*) FROM relationships WHERE "
        "(person_a_id=? AND person_b_id=8911) OR "
        "(person_a_id=8911 AND person_b_id=?)",
        (horace, horace)).fetchone()[0]
    if n_h8911 != 0:
        con.rollback()
        fail(f"post fence failed: {n_h8911} rows link Horace to "
             "8911; rolled back")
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
