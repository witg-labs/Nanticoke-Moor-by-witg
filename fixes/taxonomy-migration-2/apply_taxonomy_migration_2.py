"""Apply package taxonomy-migration-2: REMOVALS + DUPLICATE MERGES.

Implements rulings R1 and R3 of TAXONOMY_DRAFT_2026-12-03.md (Jequan,
2026-12-03), armed from the migration-2 arming audit
(AUDIT_OUTPUT_migration2_arming.txt, post-migration-1 state) and the
PAIR_READS.md survivor verdicts:

- REMOVALS (R1): the 9 ruled screen captures (295, 296, 1000, 1001,
  1002, 2014, 2609, 2610, 3069) are deleted from unified_photo_catalog
  AND photo_catalog, together with every auxiliary row that references
  them (photo_surnames, face_embeddings, document_records). They carry
  0 person_photos rows and NULL primary pointers. Their full rows are
  preserved verbatim in RETIRED_RECORDS.md; their image files are
  git rm'd by the PC run in the same PR (the apply touches only the DB).
- MERGES (R3): 10 duplicate pairs retire one record each into the
  survivor named in the spec (2638->3396, 2995->2997, 3536->3542,
  3434->3704, 2822->2823, 3078->3064, 3574->3442, 3642->3640,
  2615->2864, 2617->2865). Person links re-point by row id; a link
  whose person already has a row on the survivor is deleted as a
  duplicate instead (exactly one live case: row 208288, pair P08).
  Tombstone links re-point the same way (armed live set is EMPTY: no
  involved record carries one; the code path is exercised by the
  harness on a synthetic pair). Auxiliary rows on a retired record are
  deleted with it (preserved verbatim in RETIRED_RECORDS.md); the
  survivor's own auxiliary rows are verified untouched.
- TEXT CARRY (one pair only, P01): photo 3396's transcription is
  replaced by retired photo 2638's fuller verified text (2,223 chars)
  in BOTH catalogs. The stub pairs' card texts (3574, 3642) do NOT
  carry; they are preserved in the register only.
- Photos 2903/2905 are NOT touched (ruling M3: keep both).

SAFETY SHAPE (carried from migration-1): backup-first, single
transaction, idempotent, stop-on-surprise. Every spec entry carries an
entry_digest verified before the DB is opened for writing. A
CONSTRAINT PRE-FLIGHT reads sqlite_master for every table the apply
writes to or deletes from, validates every armed written value against
CHECK ... IN (...) constraints on the written columns, and aborts
NAMING anything it does not recognize. A REFERENCE PRE-FLIGHT then
verifies the FULL reference set of every record about to be deleted —
catalog rows byte-equal to the armed pre rows in both catalogs, every
person_photos / tombstone / auxiliary row armed by row identity, and
ZERO canonical_photo_id or duplicate_cluster_id references from any
surviving row — and aborts NAMING the record on anything unarmed. No
silent orphans: a reference the audit did not document stops the run.

Usage:
  python3 apply_taxonomy_migration_2.py [--db PATH] [--spec PATH]
"""
import argparse, hashlib, json, os, re, shutil, sqlite3, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))

COUNT_TABLES = ["persons", "facts", "citations", "relationships", "sources",
                "person_photos", "person_obituaries", "personas",
                "person_persona_links", "fact_quality_flags", "cemeteries",
                "unified_photo_catalog", "photo_catalog"]
AUX_TABLES = ("document_records", "photo_surnames", "face_embeddings",
              "tombstone_cemetery_links")
# Columns this apply WRITES (updates), per table. Deletes are table-wide
# and cannot violate a CHECK; they are enumerated by the pre-flight but
# only written columns are value-validated.
WRITTEN = {"unified_photo_catalog": ("transcription",),
           "photo_catalog": ("transcript",),
           "person_photos": ("photo_id",),
           "tombstone_cemetery_links": ("photo_id",)}

def counts(cur):
    out = {}
    for t in COUNT_TABLES:  # one query per table; no nested cursor use
        out[t] = cur.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0]
    out["upc_transcription_nonempty"] = cur.execute(
        "SELECT COUNT(*) FROM unified_photo_catalog "
        "WHERE transcription IS NOT NULL AND transcription <> ''").fetchone()[0]
    return out

def entry_digest(e):
    slim = {k: v for k, v in e.items() if k != "entry_digest"}
    payload = json.dumps(slim, sort_keys=True, ensure_ascii=False,
                         separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()

def verify_spec_digests(spec):
    n = 0
    for section in ("removals", "merges"):
        for e in spec[section]:
            n += 1
            if entry_digest(e) != e["entry_digest"]:
                raise SystemExit(
                    "ABORT: spec entry for photo %d fails its armed "
                    "entry_digest (spec tampered: armed values do not "
                    "match the digest armed at build time)"
                    % (e.get("photo_id") or e.get("retired_id")))
    return n

def table_columns(cur, table):
    return [r[1] for r in cur.execute(
        "PRAGMA table_info(%s)" % table).fetchall()]

def check_schema(cur, spec):
    upc_cols = table_columns(cur, "unified_photo_catalog")
    pc_cols = table_columns(cur, "photo_catalog")
    if not upc_cols or not pc_cols:
        raise SystemExit("ABORT: a catalog table is missing")
    armed_upc, armed_pc = set(), set()
    for e in spec["removals"]:
        armed_upc |= set(e["upc_pre"]); armed_pc |= set(e["pc_pre"])
    for m in spec["merges"]:
        armed_upc |= set(m["retired_upc_pre"]) | set(m["survivor_upc_pre"])
        armed_pc |= set(m["retired_pc_pre"]) | set(m["survivor_pc_pre"])
    for c in sorted(armed_upc):
        if c not in upc_cols:
            raise SystemExit("ABORT: unified_photo_catalog lacks armed "
                             "column %s" % c)
    for c in sorted(armed_pc):
        if c not in pc_cols:
            raise SystemExit("ABORT: photo_catalog lacks armed column %s" % c)
    for t in ("person_photos",) + AUX_TABLES:
        cols = table_columns(cur, t)
        if not cols:
            raise SystemExit("ABORT: table %s is missing" % t)
        if "photo_id" not in cols:
            raise SystemExit("ABORT: table %s lacks photo_id" % t)
    for t, key in (("person_photos", "id"), ("face_embeddings", "id"),
                   ("document_records", "doc_id")):
        if key not in table_columns(cur, t):
            raise SystemExit("ABORT: table %s lacks key column %s" % (t, key))

# ---- constraint pre-flight (carried from migration-1, extended) ------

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
    """Parse the inside of an IN (...) list into literal values (strings
    or integers), or None if any element is not a plain literal."""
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
        elif re.fullmatch(r"-?\d+", tok):
            vals.append(int(tok))
        else:
            return None
    return vals

def constraint_preflight(cur, spec):
    """Validate every armed WRITTEN value against live CHECK ... IN (...)
    constraints on the written columns, read from sqlite_master for
    every table this apply writes to or deletes from. Aborts naming the
    table, column, constraint, and first offending value/context on a
    violation; aborts naming any CHECK in another form that touches a
    written column (never proceed blind)."""
    written_values = {}  # (table, column) -> [(value, context), ...]
    for m in spec["merges"]:
        for a in m["link_actions"]:
            if a["action"] == "move":
                written_values.setdefault(("person_photos", "photo_id"),
                    []).append((m["survivor_id"],
                                "pair %s link row %d" % (m["pair_id"],
                                                         a["row_id"])))
        for a in m.get("tombstone_actions", []):
            if a["action"] == "move":
                written_values.setdefault(("tombstone_cemetery_links",
                    "photo_id"), []).append((m["survivor_id"],
                    "pair %s tombstone link" % m["pair_id"]))
        if m.get("text_carry"):
            c = m["text_carry"]
            written_values.setdefault(("unified_photo_catalog",
                "transcription"), []).append((c["upc_transcription"],
                                              "photo %d text carry"
                                              % c["to_id"]))
            written_values.setdefault(("photo_catalog", "transcript"),
                []).append((c["pc_transcript"],
                            "photo %d text carry" % c["to_id"]))
    tables = list(WRITTEN) + [t for t in AUX_TABLES if t not in WRITTEN]
    for table in tables:
        row = cur.execute("SELECT sql FROM sqlite_master WHERE type='table' "
                          "AND name=?", (table,)).fetchone()
        if row is None or not row[0]:
            raise SystemExit("ABORT: pre-flight: no CREATE TABLE sql found "
                             "for %s in sqlite_master" % table)
        fields = WRITTEN.get(table, ())
        allowed = {}
        for body in _check_bodies(row[0]):
            norm = re.sub(r'["`\[]([A-Za-z_][A-Za-z0-9_]*)["`\]]', r"\1", body)
            idents = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", norm))
            touched = [c for c in fields if c in idents]
            mm = re.fullmatch(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s+IN\s*\((.*)\)\s*",
                              norm, re.S | re.I)
            if mm and mm.group(1) in fields:
                vals = _parse_in_list(mm.group(2))
                if vals is None:
                    raise SystemExit(
                        "ABORT: pre-flight: unrecognized CHECK constraint "
                        "on %s.%s: CHECK(%s) — its IN list is not plain "
                        "literals; refusing to proceed blind"
                        % (table, mm.group(1), body.strip()))
                col = mm.group(1)
                allowed[col] = set(vals) if col not in allowed \
                    else allowed[col] & set(vals)
            elif touched:
                raise SystemExit(
                    "ABORT: pre-flight: unrecognized CHECK constraint on "
                    "%s (touches written column %s): CHECK(%s) — not of "
                    "the form column IN (...); refusing to proceed blind"
                    % (table, ", ".join(touched), body.strip()))
        for col in fields:
            if col not in allowed:
                continue
            vals = allowed[col]
            for v, ctx in written_values.get((table, col), []):
                if v is not None and v not in vals:
                    raise SystemExit(
                        "ABORT: pre-flight CHECK constraint violation: "
                        "%s.%s is constrained by CHECK(%s IN (%s)) but the "
                        "armed written value for %s is %r"
                        % (table, col, col,
                           ", ".join(repr(x) for x in sorted(vals, key=str)),
                           ctx, v))
        if allowed:
            print("Pre-flight: %s armed written values validated against "
                  "the live CHECK constraint(s) on %s."
                  % (table, ", ".join(sorted(allowed))))

# ---- live-state fetching ----------------------------------------------

def fetch_catalog(cur, table, pid):
    cur2 = cur.execute("SELECT * FROM %s WHERE photo_id=?" % table, (pid,))
    cols = [d[0] for d in cur2.description]
    row = cur2.fetchone()
    return None if row is None else dict(zip(cols, row))

def row_matches(live, armed):
    return live is not None and all(live.get(k) == v for k, v in armed.items())

def fetch_pp(cur, pid):
    rows = cur.execute(
        "SELECT id, person_id, photo_id, is_primary, confidence_score "
        "FROM person_photos WHERE photo_id=? ORDER BY id", (pid,)).fetchall()
    return [{"row_id": r[0], "person_id": r[1], "photo_id": r[2],
             "is_primary": r[3], "confidence_score": r[4]} for r in rows]

def pp_matches(live_rows, armed_rows, photo_id):
    want = [{"row_id": a["row_id"], "person_id": a["person_id"],
             "photo_id": photo_id, "is_primary": a["is_primary"],
             "confidence_score": a["confidence_score"]} for a in armed_rows]
    return sorted(live_rows, key=lambda r: r["row_id"]) == \
        sorted(want, key=lambda r: r["row_id"])

def fetch_aux(cur, pid):
    out = {}
    for t in AUX_TABLES:
        cur2 = cur.execute("SELECT * FROM %s WHERE photo_id=?" % t, (pid,))
        cols = [d[0] for d in cur2.description]
        out[t] = [dict(zip(cols, r)) for r in cur2.fetchall()]
    return out

def aux_matches(live_aux, armed_aux):
    for t, armed_rows in armed_aux.items():
        live_rows = live_aux.get(t, [])
        if len(live_rows) != len(armed_rows):
            return False
        pool = list(live_rows)
        for a in armed_rows:
            hit = next((r for r in pool
                        if all(r.get(k) == v for k, v in a.items())), None)
            if hit is None:
                return False
            pool.remove(hit)
    return True

def canonical_refs(cur, pid, deletion_ids):
    # References from OTHER surviving rows only: a record's canonical
    # pointer at ITSELF (e.g. survivor 2997) is its own business, and
    # pointers from rows inside the deletion set die with those rows.
    rows = cur.execute(
        "SELECT photo_id FROM unified_photo_catalog "
        "WHERE canonical_photo_id=? ORDER BY photo_id", (pid,)).fetchall()
    return [r[0] for r in rows
            if r[0] not in deletion_ids and r[0] != pid]

def cluster_refs(cur, cluster_id, deletion_ids):
    if cluster_id is None:
        return []
    rows = cur.execute(
        "SELECT photo_id FROM unified_photo_catalog "
        "WHERE duplicate_cluster_id=? ORDER BY photo_id",
        (cluster_id,)).fetchall()
    return [r[0] for r in rows if r[0] not in deletion_ids]

# ---- classification -----------------------------------------------------

def classify_removal(cur, e, deletion_ids):
    pid = e["photo_id"]
    refs = canonical_refs(cur, pid, deletion_ids) + \
        cluster_refs(cur, e["upc_pre"].get("duplicate_cluster_id"),
                     deletion_ids)
    if refs:
        raise SystemExit(
            "ABORT: photo %d is referenced by surviving catalog rows %s "
            "(canonical_photo_id / duplicate_cluster_id) that the spec "
            "does not arm; refusing to orphan them" % (pid, refs))
    u = fetch_catalog(cur, "unified_photo_catalog", pid)
    p = fetch_catalog(cur, "photo_catalog", pid)
    pp = fetch_pp(cur, pid)
    aux = fetch_aux(cur, pid)
    armed_aux = dict(e["aux"])
    if u is None and p is None:
        if pp or any(aux[t] for t in AUX_TABLES):
            raise SystemExit(
                "ABORT: removal photo %d absent from catalogs but still "
                "carries references (person_photos=%d, aux=%s); partial "
                "state the spec does not arm"
                % (pid, len(pp), {t: len(aux[t]) for t in AUX_TABLES}))
        return "post"
    if row_matches(u, e["upc_pre"]) and row_matches(p, e["pc_pre"]) \
            and pp_matches(pp, e["person_photos"], pid) \
            and aux_matches(aux, armed_aux):
        return "pre"
    raise SystemExit(
        "ABORT: removal photo %d in unexpected state (upc match=%s, pc "
        "match=%s, person_photos=%d, aux=%s)"
        % (pid, row_matches(u, e["upc_pre"]), row_matches(p, e["pc_pre"]),
           len(pp), {t: len(aux[t]) for t in AUX_TABLES}))

def expected_survivor_post(m):
    upc = dict(m["survivor_upc_pre"])
    pc = dict(m["survivor_pc_pre"])
    if m.get("text_carry"):
        upc["transcription"] = m["text_carry"]["upc_transcription"]
        pc["transcript"] = m["text_carry"]["pc_transcript"]
    return upc, pc

def classify_merge(cur, m, deletion_ids):
    rid, sid = m["retired_id"], m["survivor_id"]
    for pid, armed in ((rid, m["retired_upc_pre"]),
                       (sid, m["survivor_upc_pre"])):
        refs = canonical_refs(cur, pid, deletion_ids) + \
            cluster_refs(cur, armed.get("duplicate_cluster_id"),
                         deletion_ids)
        if pid == sid and refs:
            raise SystemExit(
                "ABORT: survivor photo %d (pair %s) is referenced by "
                "surviving catalog rows %s that the spec does not arm"
                % (sid, m["pair_id"], refs))
        if pid == rid and refs:
            raise SystemExit(
                "ABORT: retired photo %d (pair %s) is referenced by "
                "surviving catalog rows %s (canonical_photo_id / "
                "duplicate_cluster_id) that the spec does not arm; "
                "refusing to orphan them" % (rid, m["pair_id"], refs))
    ru = fetch_catalog(cur, "unified_photo_catalog", rid)
    rp = fetch_catalog(cur, "photo_catalog", rid)
    su = fetch_catalog(cur, "unified_photo_catalog", sid)
    sp = fetch_catalog(cur, "photo_catalog", sid)
    rpp = fetch_pp(cur, rid)
    spp = fetch_pp(cur, sid)
    raux = fetch_aux(cur, rid)
    saux = fetch_aux(cur, sid)
    armed_raux = dict(m["retired_aux"])
    armed_raux["tombstone_cemetery_links"] = m["retired_tombstone_links"]
    armed_saux = dict(m["survivor_aux"])
    armed_saux["tombstone_cemetery_links"] = m["survivor_tombstone_links"]
    post_upc, post_pc = expected_survivor_post(m)
    # Post-state survivor person_photos: armed survivor rows + moved rows.
    post_spp = list(m["survivor_person_photos"])
    for a in m["link_actions"]:
        if a["action"] == "move":
            src = next(r for r in m["retired_person_photos"]
                       if r["row_id"] == a["row_id"])
            post_spp.append({"row_id": src["row_id"],
                             "person_id": src["person_id"],
                             "photo_id": sid,
                             "is_primary": src["is_primary"],
                             "confidence_score": src["confidence_score"]})
    post_saux = dict(armed_saux)
    moved_tomb = [a for a in m.get("tombstone_actions", [])
                  if a["action"] == "move"]
    if moved_tomb:
        post_saux["tombstone_cemetery_links"] = \
            list(m["survivor_tombstone_links"]) + \
            [{"photo_id": sid, "cemetery_id": a["cemetery_id"]}
             for a in moved_tomb]
    is_post = ru is None and rp is None \
        and row_matches(su, post_upc) and row_matches(sp, post_pc) \
        and rpp == [] and pp_matches(spp, post_spp, sid) \
        and not any(raux[t] for t in AUX_TABLES) \
        and aux_matches(saux, post_saux)
    if is_post:
        return "post"
    is_pre = row_matches(ru, m["retired_upc_pre"]) \
        and row_matches(rp, m["retired_pc_pre"]) \
        and row_matches(su, m["survivor_upc_pre"]) \
        and row_matches(sp, m["survivor_pc_pre"]) \
        and pp_matches(rpp, m["retired_person_photos"], rid) \
        and pp_matches(spp, m["survivor_person_photos"], sid) \
        and aux_matches(raux, armed_raux) \
        and aux_matches(saux, armed_saux)
    if is_pre:
        return "pre"
    raise SystemExit(
        "ABORT: pair %s (retired %d, survivor %d) in unexpected state; "
        "neither the armed pre state nor the armed post state matches "
        "(retired present=%s, survivor upc match pre=%s post=%s, retired "
        "links=%d, survivor links=%d)"
        % (m["pair_id"], rid, sid, ru is not None,
           row_matches(su, m["survivor_upc_pre"]),
           row_matches(su, post_upc), len(rpp), len(spp)))

# ---- execution ----------------------------------------------------------

def delete_aux_rows(cur, pid, armed_aux, label):
    n = 0
    for row in armed_aux.get("document_records", []):
        n += cur.execute(
            "DELETE FROM document_records WHERE doc_id=? AND photo_id=?",
            (row["doc_id"], pid)).rowcount
    for row in armed_aux.get("photo_surnames", []):
        n += cur.execute(
            "DELETE FROM photo_surnames WHERE photo_id=? AND surname=? "
            "AND is_primary=?", (pid, row["surname"], row["is_primary"])
            ).rowcount
    for row in armed_aux.get("face_embeddings", []):
        n += cur.execute(
            "DELETE FROM face_embeddings WHERE id=? AND photo_id=?",
            (row["id"], pid)).rowcount
    want = sum(len(armed_aux.get(t, [])) for t in
               ("document_records", "photo_surnames", "face_embeddings"))
    if n != want:
        raise SystemExit("ABORT: aux deletion rowcount for %s: %d, armed %d"
                         % (label, n, want))
    return n

def delete_tombstone_rows(cur, pid, armed_rows, label):
    n = 0
    for row in armed_rows:
        n += cur.execute(
            "DELETE FROM tombstone_cemetery_links WHERE photo_id=? "
            "AND cemetery_id=?", (pid, row["cemetery_id"])).rowcount
    if n != len(armed_rows):
        raise SystemExit("ABORT: tombstone deletion rowcount for %s: %d, "
                         "armed %d" % (label, n, len(armed_rows)))
    return n

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="preservation_output/genealogy_preservation.db")
    ap.add_argument("--spec", default=os.path.join(HERE, "taxonomy_migration_2_spec.json"))
    args = ap.parse_args()

    spec = json.load(open(args.spec, encoding="utf-8"))
    try:
        n_entries = verify_spec_digests(spec)
    except SystemExit as e:
        print(str(e))
        return 2
    print("Spec digest check: %d entries verified." % n_entries)
    base, expect = spec["baseline_counts"], spec["expected_post_counts"]
    deletion_ids = {e["photo_id"] for e in spec["removals"]} | \
        {m["retired_id"] for m in spec["merges"]}

    if not os.path.exists(args.db):
        print("ABORT: DB not found: %s" % args.db); return 2
    backup = "%s.bak-taxonomy-migration-2-%s" % (
        args.db, time.strftime("%Y%m%d%H%M%S"))
    shutil.copy2(args.db, backup)
    print("Backup: %s" % backup)

    con = sqlite3.connect(args.db)
    cur = con.cursor()
    try:
        cur.execute("BEGIN IMMEDIATE")
        check_schema(cur, spec)
        pre_counts = counts(cur)
        # This package CHANGES counts (migration-1 did not), so the
        # gate accepts each count at either its armed baseline value
        # or its armed post value; per-record classification below
        # then decides what still has to move, and the final post
        # verification requires the exact post counts. Anything else
        # is a state the spec does not arm.
        for k, v in base.items():
            if pre_counts[k] not in (v, expect[k]):
                raise SystemExit("ABORT: count %s = %d, spec arms "
                                 "baseline %d / post %d"
                                 % (k, pre_counts[k], v, expect[k]))
        print("Counts within the armed baseline/post envelope.")
        constraint_preflight(cur, spec)

        rem_state = {e["photo_id"]: classify_removal(cur, e, deletion_ids)
                     for e in spec["removals"]}
        mer_state = {m["pair_id"]: classify_merge(cur, m, deletion_ids)
                     for m in spec["merges"]}
        n_done = sum(1 for s in rem_state.values() if s == "post") + \
            sum(1 for s in mer_state.values() if s == "post")
        total = len(spec["removals"]) + len(spec["merges"])

        if n_done == total:
            post = counts(cur)
            for k, v in expect.items():
                if post[k] != v:
                    raise SystemExit("ABORT: marked done but post count "
                                     "%s = %d, expected %d"
                                     % (k, post[k], v))
            con.rollback()
            print("ALREADY APPLIED. %d/%d records at post state "
                  "(%d removals, %d merges); counts match. No changes "
                  "made." % (total, total, len(spec["removals"]),
                             len(spec["merges"])))
            return 0

        n_removed = n_retired = n_moved = n_dup = n_tomb_moved = \
            n_tomb_dup = n_carry = 0
        for e in spec["removals"]:
            if rem_state[e["photo_id"]] != "pre":
                continue
            pid = e["photo_id"]
            armed_aux = dict(e["aux"])
            delete_aux_rows(cur, pid,
                            {t: armed_aux.get(t, []) for t in
                             ("document_records", "photo_surnames",
                              "face_embeddings")}, "photo %d" % pid)
            delete_tombstone_rows(cur, pid,
                                  armed_aux.get("tombstone_cemetery_links",
                                                []), "photo %d" % pid)
            for t in ("unified_photo_catalog", "photo_catalog"):
                n = cur.execute("DELETE FROM %s WHERE photo_id=?" % t,
                                (pid,)).rowcount
                if n != 1:
                    raise SystemExit("ABORT: catalog deletion rowcount "
                                     "for photo %d in %s: %d" % (pid, t, n))
            n_removed += 1

        for m in spec["merges"]:
            if mer_state[m["pair_id"]] != "pre":
                continue
            rid, sid = m["retired_id"], m["survivor_id"]
            if m.get("text_carry"):
                c = m["text_carry"]
                n1 = cur.execute(
                    "UPDATE unified_photo_catalog SET transcription=? "
                    "WHERE photo_id=?", (c["upc_transcription"], sid)
                    ).rowcount
                n2 = cur.execute(
                    "UPDATE photo_catalog SET transcript=? "
                    "WHERE photo_id=?", (c["pc_transcript"], sid)).rowcount
                if n1 != 1 or n2 != 1:
                    raise SystemExit("ABORT: text carry rowcount for "
                                     "pair %s: upc=%d pc=%d"
                                     % (m["pair_id"], n1, n2))
                n_carry += 1
            for a in m["link_actions"]:
                if a["action"] == "move":
                    n = cur.execute(
                        "UPDATE person_photos SET photo_id=? WHERE id=? "
                        "AND photo_id=? AND person_id=?",
                        (sid, a["row_id"], rid, a["person_id"])).rowcount
                    if n != 1:
                        raise SystemExit("ABORT: link move rowcount for "
                                         "pair %s row %d: %d"
                                         % (m["pair_id"], a["row_id"], n))
                    n_moved += 1
                elif a["action"] == "delete_duplicate":
                    n = cur.execute(
                        "DELETE FROM person_photos WHERE id=? AND "
                        "photo_id=? AND person_id=?",
                        (a["row_id"], rid, a["person_id"])).rowcount
                    if n != 1:
                        raise SystemExit("ABORT: duplicate link deletion "
                                         "rowcount for pair %s row %d: %d"
                                         % (m["pair_id"], a["row_id"], n))
                    n_dup += 1
            for a in m.get("tombstone_actions", []):
                if a["action"] == "move":
                    n = cur.execute(
                        "UPDATE tombstone_cemetery_links SET photo_id=? "
                        "WHERE photo_id=? AND cemetery_id=?",
                        (sid, rid, a["cemetery_id"])).rowcount
                    if n != 1:
                        raise SystemExit("ABORT: tombstone move rowcount "
                                         "for pair %s: %d"
                                         % (m["pair_id"], n))
                    n_tomb_moved += 1
                elif a["action"] == "delete_duplicate":
                    n = cur.execute(
                        "DELETE FROM tombstone_cemetery_links WHERE "
                        "photo_id=? AND cemetery_id=?",
                        (rid, a["cemetery_id"])).rowcount
                    if n != 1:
                        raise SystemExit("ABORT: tombstone duplicate "
                                         "deletion rowcount for pair "
                                         "%s: %d" % (m["pair_id"], n))
                    n_tomb_dup += 1
            # Any retired tombstone link not covered by an action is a
            # spec error: armed links exist only via tombstone_actions.
            covered = {a["cemetery_id"]
                       for a in m.get("tombstone_actions", [])}
            uncovered = [r for r in m["retired_tombstone_links"]
                         if r["cemetery_id"] not in covered]
            if uncovered:
                raise SystemExit("ABORT: pair %s has retired tombstone "
                                 "links with no armed action: %s"
                                 % (m["pair_id"], uncovered))
            delete_aux_rows(cur, rid, m["retired_aux"],
                            "pair %s" % m["pair_id"])
            for t in ("unified_photo_catalog", "photo_catalog"):
                n = cur.execute("DELETE FROM %s WHERE photo_id=?" % t,
                                (rid,)).rowcount
                if n != 1:
                    raise SystemExit("ABORT: catalog deletion rowcount "
                                     "for retired photo %d in %s: %d"
                                     % (rid, t, n))
            n_retired += 1

        # Post-state verification inside the transaction: every item
        # must now classify as post, and counts must equal the spec.
        for e in spec["removals"]:
            if classify_removal(cur, e, deletion_ids) != "post":
                raise SystemExit("ABORT: post check failed, removal "
                                 "photo %d" % e["photo_id"])
        for m in spec["merges"]:
            if classify_merge(cur, m, deletion_ids) != "post":
                raise SystemExit("ABORT: post check failed, pair %s"
                                 % m["pair_id"])
        post = counts(cur)
        for k, v in expect.items():
            if post[k] != v:
                raise SystemExit("ABORT: post count %s = %d, expected %d"
                                 % (k, post[k], v))

        con.commit()
        print("APPLIED. %d records deleted (%d removals, %d merge "
              "retirements), %d already at post state, %d person_photos "
              "rows re-pointed, %d duplicate person_photos rows deleted, "
              "%d tombstone links re-pointed, %d duplicate tombstone "
              "links deleted, %d transcriptions carried. Post counts: %s"
              % (n_removed + n_retired, n_removed, n_retired, n_done,
                 n_moved, n_dup, n_tomb_moved, n_tomb_dup, n_carry,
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
