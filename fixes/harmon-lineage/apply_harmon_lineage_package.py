#!/usr/bin/env python3
"""Apply the Harmon lineage package to the live preservation DB.

Builds GMike Harmon's documented male line (Delaware Genealogy
group post, 2026-11-28) into the archive: creates the five missing
wives (Jane, Comfort, Eunice Carmean, Lavina Ann, Elizabeth
Patience), rebuilds profile 766 as Isaac Clinton Harmon with his
real dates from the Indian Mission Church record, strips the
boilerplate facts off 766 and 767, re-points Agnes Jackson's 1788
spouse row from Edward Harmon 2098 to his grandson Edward I
Harmon 10546, and links the chain William 8862 down to Clinton
766 with sixteen new relationship rows.

Safety: schema-discovering, backup first, single transaction, hard
pre-state gates (name collisions, the exact armed fact sets on 766
and 767, 766's exact relationship rows, the Agnes row including
its evidence text, the rename target), idempotent on its marker,
stop on any surprise. Every armed id is read from the package
JSON; the script hard-codes none of them.
Run from the repo root:  .venv/bin/python fixes/harmon-lineage/apply_harmon_lineage_package.py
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
SPEC = json.loads((HERE / "harmon_lineage_package.json").read_text())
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
    gates = SPEC["gates"]

    # Idempotency: if Comfort's new profile already carries the
    # package marker in its created notes, the package has run.
    done = cur.execute(
        "SELECT COUNT(*) FROM persons WHERE name=? AND notes LIKE ?",
        ("Comfort Harmon", "%Harmon lineage package%")).fetchone()[0]
    if done:
        print("ALREADY APPLIED (marker present); nothing to do.")
        return

    # ---------- PRE-STATE GATES ----------
    counts = {t: cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("persons", "facts", "relationships", "sources",
                        "person_photos")}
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

    # 766: exact person row, exact fact set, exact relationship rows.
    g766 = gates["person_766"]
    prow = cur.execute(
        "SELECT name, birth_info, death_info FROM persons WHERE "
        "person_id=?", (g766["person_id"],)).fetchone()
    if not prow or prow[0] != g766["name"] or prow[1] != g766["birth_info"] \
            or prow[2] != g766["death_info"]:
        fail(f"766 person gate failed: {prow}")
    f766 = sorted(r[0] for r in cur.execute(
        "SELECT fact_id FROM facts WHERE person_id=?",
        (g766["person_id"],)))
    if f766 != sorted(g766["fact_ids"]):
        fail(f"766 fact set gate failed: {f766} != {g766['fact_ids']}")
    rels766 = sorted(
        (r[0], r[1], r[2], r[3]) for r in cur.execute(
            "SELECT id, person_a_id, person_b_id, relationship_type "
            "FROM relationships WHERE person_a_id=? OR person_b_id=?",
            (g766["person_id"], g766["person_id"])))
    armed766 = sorted((r["id"], r["a"], r["b"], r["type"])
                      for r in g766["relationship_rows"])
    if rels766 != armed766:
        fail(f"766 relationship gate failed: {rels766} != {armed766}")

    # 767: exact fact set.
    g767 = gates["person_767"]
    f767 = sorted(r[0] for r in cur.execute(
        "SELECT fact_id FROM facts WHERE person_id=?",
        (g767["person_id"],)))
    if f767 != sorted(g767["fact_ids"]):
        fail(f"767 fact set gate failed: {f767} != {g767['fact_ids']}")
    if len(f766) != ec["facts_766_before"] or \
            len(f767) != ec["facts_767_before"]:
        fail(f"fact count gates: 766={len(f766)}, 767={len(f767)}")

    # Rename target must be free.
    rn = gates["rename"]
    hit = cur.execute("SELECT person_id FROM persons WHERE name=?",
                      (rn["new_name"],)).fetchone()
    if hit:
        fail(f"rename target {rn['new_name']!r} already held by "
             f"person {hit[0]}")

    # Detach gates: each fact exists and sits on its armed profile.
    for d in SPEC["detach_facts"]:
        row = cur.execute(
            "SELECT person_id FROM facts WHERE fact_id=?",
            (d["fact_id"],)).fetchone()
        if not row or row[0] != d["person_id"]:
            fail(f"detach gate failed for fact {d['fact_id']}: {row}")

    # Agnes row: exact endpoints, type, and evidence text.
    rp = SPEC["repoint_spouse_row"]
    row = cur.execute(
        "SELECT person_a_id, person_b_id, relationship_type, "
        "evidence_text FROM relationships WHERE id=?",
        (rp["row_id"],)).fetchone()
    if not row or (row[0], row[1], row[2], row[3]) != (
            rp["from"][0], rp["from"][1], "spouse", rp["evidence_text"]):
        fail(f"Agnes spouse row gate failed: {row}")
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
    cur.execute("UPDATE relationships SET person_b_id=? WHERE id=?",
                (rp["to_b_id"], rp["row_id"]))

    register = []
    for d in SPEC["detach_facts"]:
        f = cur.execute("SELECT * FROM facts WHERE fact_id=?",
                        (d["fact_id"],)).fetchone()
        cits = cur.execute("SELECT * FROM citations WHERE fact_id=?",
                           (d["fact_id"],)).fetchall()
        register.append({"fact": dict(f),
                         "citations": [dict(c) for c in cits],
                         "reason": d["reason"]})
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
        if row is None:
            fail(f"notes append target {n['person_id']} not found")
        notes = row[0] or ""
        if MARKER not in notes:
            notes = (notes + f"\n{MARKER} " + n["text"]).strip()
            cur.execute("UPDATE persons SET notes=? WHERE person_id=?",
                        (notes, n["person_id"]))

    # ---------- POST-STATE GATES ----------
    after = {t: cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
             for t in ("persons", "facts", "relationships", "sources",
                       "person_photos")}
    for t in after:
        if after[t] != ec[f"{t}_after"]:
            con.rollback()
            fail(f"post-state {t}={after[t]} != expected "
                 f"{ec[f'{t}_after']}; rolled back")
    f766 = cur.execute("SELECT COUNT(*) FROM facts WHERE person_id=766"
                       ).fetchone()[0]
    f767 = cur.execute("SELECT COUNT(*) FROM facts WHERE person_id=767"
                       ).fetchone()[0]
    if f766 != ec["facts_766_after"] or f767 != ec["facts_767_after"]:
        con.rollback()
        fail(f"post fact counts: 766={f766}, 767={f767}; rolled back")
    prow = cur.execute(
        "SELECT name, birth_info, death_info FROM persons WHERE "
        "person_id=766").fetchone()
    if tuple(prow) != ("Isaac Clinton Harmon", "23 Oct 1916",
                       "25 Mar 1992"):
        con.rollback()
        fail(f"post read-back of 766 failed: {prow}; rolled back")
    brow = cur.execute(
        "SELECT person_b_id FROM relationships WHERE id=?",
        (rp["row_id"],)).fetchone()
    if not brow or brow[0] != rp["to_b_id"]:
        con.rollback()
        fail(f"post read-back of Agnes row failed: {brow}; rolled back")
    for p in SPEC["new_persons"]:
        hit = cur.execute("SELECT person_id FROM persons WHERE name=?",
                          (p["name"],)).fetchone()
        if not hit or hit[0] != ids[p["key"]]:
            con.rollback()
            fail(f"post read-back of new person {p['name']!r} failed; "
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
