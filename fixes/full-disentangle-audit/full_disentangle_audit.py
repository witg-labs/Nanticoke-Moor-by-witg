#!/usr/bin/env python3
"""Read-only full disentanglement (Audit 1) and photo attribution (Audit 2) audit.

Connects to preservation_output/genealogy_preservation.db in strict SQLite URI
read-only mode (mode=ro), verifies baseline table counts, executes screens
S1a-S4 and P1-P4b, and writes:
  - AUDIT_OUTPUT_full_disentangle.txt
  - register_profiles.csv
  - register_photos.csv
next to this script.
"""

from __future__ import annotations

import csv
import re
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent
DB_PATH = REPO_ROOT / "preservation_output" / "genealogy_preservation.db"

YEAR_RE = re.compile(r"\b(1[5-9]\d{2}|20[0-2]\d)\b")
SUFFIX_TOKENS = {"jr", "sr", "ii", "iii"}
ENRICHMENT_DATASET_KEYWORDS = ("gedcom", "import", "enrichment")
ENRICHMENT_TITLE_RE = re.compile(r"\b(?:xpage|carty)", re.IGNORECASE)
PHOTO_DOC_TYPES = {"portrait", "group_photo", "photograph_other"}

EXPECTED_BASELINE = {
    "persons": 3846,
    "facts": 25906,
    "citations": 35489,
    "relationships": 3920,
    "sources": 2720,
    "person_photos": 3209,
    "unified_photo_catalog": 2886,
    "fact_quality_flags": 79,
}


def q(cur: sqlite3.Cursor, sql: str, params: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
    """Execute a query and immediately materialize all rows via fetchall().

    Satisfies the shared-cursor rule so no cursor handles remain mid-iteration.
    """
    return cur.execute(sql, params).fetchall()


def parse_years(text: str | None) -> list[int]:
    """Extract sorted unique 4-digit historical years (1500..2029) from text."""
    if not text:
        return []
    return sorted({int(m) for m in YEAR_RE.findall(str(text))})


def normalize_name(name: str | None) -> str:
    """Lowercase, strip punctuation and Jr/Sr/II/III suffixes, collapse whitespace."""
    if not name:
        return ""
    cleaned = re.sub(r"[^\w\s]", " ", name.lower())
    tokens = [tok for tok in cleaned.split() if tok not in SUFFIX_TOKENS]
    return " ".join(tokens)


def normalize_tokens_keep_order(name: str | None) -> list[str]:
    """Return lowercased, punctuation-stripped name tokens without suffixes."""
    norm = normalize_name(name)
    return norm.split() if norm else []


def is_initial_only_variant(name_a: str, name_b: str) -> bool:
    """Return True if two Name fact strings differ only by case, punctuation, suffixes, or initials.

    Allows:
      - Identical normalized tokens
      - Same first & last token where middle differences are solely omitted/added
        1-letter initials or 1-letter initial matching full middle word prefix
      - First name being a 1-letter initial of the other's first name when surname matches
    """
    ta = normalize_tokens_keep_order(name_a)
    tb = normalize_tokens_keep_order(name_b)
    if ta == tb:
        return True
    if not ta or not tb:
        return False
    # Same word count: every pair of aligned tokens must match or one is 1-char prefix of the other.
    if len(ta) == len(tb):
        all_compat = True
        for wa, wb in zip(ta, tb):
            if wa == wb:
                continue
            if len(wa) == 1 and wb.startswith(wa):
                continue
            if len(wb) == 1 and wa.startswith(wb):
                continue
            all_compat = False
            break
        if all_compat and ta[-1] == tb[-1]:
            return True

    # Dropping 1-letter middle tokens must yield identical core names (e.g. "John R Smith" vs "John Smith").
    def strip_middle_initials(toks: list[str]) -> list[str]:
        if len(toks) <= 2:
            return toks
        return [toks[0]] + [t for t in toks[1:-1] if len(t) > 1] + [toks[-1]]

    sa = strip_middle_initials(ta)
    sb = strip_middle_initials(tb)
    if sa == sb:
        return True
    # Also allow single-initial first-name + stripped middle initials (e.g. "J R Smith" vs "John Smith").
    if len(sa) == len(sb) == 2 and sa[1] == sb[1]:
        if (len(sa[0]) == 1 and sb[0].startswith(sa[0])) or (len(sb[0]) == 1 and sa[0].startswith(sb[0])):
            return True
    return False


def format_id_list(values: list[Any], limit: int = 25) -> str:
    """Format a compact sorted summary list without blowing up CSV readability."""
    if len(values) <= limit:
        return ", ".join(str(v) for v in values)
    head = ", ".join(str(v) for v in values[:limit])
    return f"{head} ... (+{len(values) - limit} more)"


def infer_parent_sex(parent_row: dict[str, Any], rel_evidence: str | None) -> str:
    """Best-effort parent sex cue ('mother', 'father', or 'unknown') from available fields."""
    maiden = (parent_row.get("maiden_name") or "").strip()
    if maiden:
        return "mother"
    ev = (rel_evidence or "").lower()
    if re.search(r"\bmother\b", ev):
        return "mother"
    if re.search(r"\bfather\b", ev):
        return "father"
    return "unknown"


def extract_subject_candidates(subject_names: str | None) -> list[str]:
    """Return normalized multi-token candidate person names from photo subject_names."""
    if not subject_names:
        return []
    candidates: list[str] = []
    seen: set[str] = set()
    # Check full string first, then split on common multi-subject delimiters.
    parts = [subject_names] + re.split(r"[,;/&]+|\band\b", subject_names, flags=re.IGNORECASE)
    for part in parts:
        norm = normalize_name(part)
        # Require 2+ words so single first names/years never falsely collide with full names.
        if norm and len(norm.split()) >= 2 and norm not in seen:
            seen.add(norm)
            candidates.append(norm)
    return candidates


def resolve_photo_year(photo: dict[str, Any]) -> tuple[list[int], str]:
    """Determine photo year bounds (sorted ints) and provenance field name."""
    approx_years = parse_years(photo.get("approximate_year"))
    if approx_years:
        return approx_years, "approximate_year"
    dm_years = parse_years(photo.get("dates_mentioned"))
    if dm_years:
        return dm_years, "dates_mentioned"
    cap_years = parse_years(photo.get("title_or_caption"))
    if cap_years:
        return cap_years, "title_or_caption"
    return [], "none"


def main() -> int:
    if not DB_PATH.exists():
        print(f"ERROR: Database not found at {DB_PATH}", file=sys.stderr)
        return 1

    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    cur = conn.cursor()

    # 1. Baseline gate
    actual_counts = {
        tbl: q(cur, f"SELECT COUNT(*) FROM {tbl}")[0][0]
        for tbl in EXPECTED_BASELINE
    }
    print("=== BASELINE GATE ===")
    for tbl, expected in EXPECTED_BASELINE.items():
        actual = actual_counts[tbl]
        status = "OK" if actual == expected else ("NOTE(sources changed)" if tbl == "sources" else "MISMATCH")
        print(f"  {tbl}: {actual} (expected {expected}) [{status}]")

    abort_tables = [t for t in ("persons", "facts", "relationships") if actual_counts[t] != EXPECTED_BASELINE[t]]
    if abort_tables:
        print(f"\nABORTING: baseline mismatch on critical table(s): {', '.join(abort_tables)}", file=sys.stderr)
        return 2

    # Schema & NULL fingerprint checks
    null_cit_source = q(cur, "SELECT COUNT(*) FROM citations WHERE source_id IS NULL")[0][0]
    null_upc_primary = q(cur, "SELECT COUNT(*) FROM unified_photo_catalog WHERE primary_person_id IS NULL")[0][0]
    source_cols = [r[1] for r in q(cur, "PRAGMA table_info(sources)")]
    person_cols = [r[1] for r in q(cur, "PRAGMA table_info(persons)")]
    sources_has_page = any("page" in c.lower() for c in source_cols)
    persons_has_sex = any(c.lower() in ("sex", "gender") for c in person_cols)

    # Materialize all needed tables once (shared-cursor safety + fast O(N) Python analysis).
    persons_rows = q(
        cur,
        "SELECT person_id, name, source_page, birth_info, death_info, dataset_source, maiden_name FROM persons ORDER BY person_id",
    )
    persons: dict[int, dict[str, Any]] = {}
    norm_to_pids: dict[str, list[int]] = defaultdict(list)
    for pid, name, source_page, birth_info, death_info, dataset_source, maiden_name in persons_rows:
        norm = normalize_name(name)
        persons[pid] = {
            "person_id": pid,
            "name": name or "",
            "norm_name": norm,
            "source_page": source_page or "",
            "birth_info": birth_info or "",
            "death_info": death_info or "",
            "dataset_source": dataset_source or "",
            "maiden_name": maiden_name or "",
        }
        if norm:
            norm_to_pids[norm].append(pid)

    facts_rows = q(
        cur,
        "SELECT fact_id, person_id, fact_type, date_string, place_string, value_string FROM facts ORDER BY person_id, fact_id",
    )
    cit_rows = q(
        cur,
        """
        SELECT c.fact_id, c.source_id, s.dataset, s.title, s.url
        FROM citations c
        LEFT JOIN sources s ON c.source_id = s.source_id
        ORDER BY c.fact_id, c.citation_id
        """,
    )
    fact_sources: dict[int, list[tuple[int | None, str, str, str]]] = defaultdict(list)
    for fid, sid, ds, title, url in cit_rows:
        fact_sources[fid].append((sid, ds or "", title or "", url or ""))

    facts_by_person: dict[int, list[dict[str, Any]]] = defaultdict(list)
    fact_by_id: dict[int, dict[str, Any]] = {}
    for fid, pid, ftype, date_str, place_str, val_str in facts_rows:
        rec = {
            "fact_id": fid,
            "person_id": pid,
            "fact_type": ftype or "",
            "date_string": date_str or "",
            "place_string": place_str or "",
            "value_string": val_str or "",
            "years": parse_years(date_str),
            "sources": fact_sources.get(fid, []),
        }
        facts_by_person[pid].append(rec)
        fact_by_id[fid] = rec

    rel_child_of = q(
        cur,
        "SELECT id, person_a_id, person_b_id, evidence_text FROM relationships WHERE relationship_type = 'child_of' ORDER BY id",
    )
    fqf_rows = q(
        cur,
        """
        SELECT fqf.fact_id, fqf.flag, fqf.note, f.person_id, f.fact_type, f.date_string
        FROM fact_quality_flags fqf
        LEFT JOIN facts f ON fqf.fact_id = f.fact_id
        ORDER BY f.person_id, fqf.fact_id
        """,
    )
    photo_catalog_rows = q(
        cur,
        """
        SELECT u.photo_id, u.document_type, u.approximate_year, u.dates_mentioned,
               u.contains_face, u.local_image_path, u.subject_names, u.primary_person_id,
               pc.title_or_caption, pc.subject_names
        FROM unified_photo_catalog u
        LEFT JOIN photo_catalog pc ON u.photo_id = pc.photo_id
        ORDER BY u.photo_id
        """,
    )
    photos: dict[int, dict[str, Any]] = {}
    for ph_id, doc_type, approx_yr, dates_ment, has_face, img_path, u_subj, prim_pid, pc_cap, pc_subj in photo_catalog_rows:
        photos[ph_id] = {
            "photo_id": ph_id,
            "document_type": doc_type or "",
            "approximate_year": approx_yr or "",
            "dates_mentioned": dates_ment or "",
            "contains_face": bool(has_face),
            "local_image_path": img_path or "",
            "subject_names": u_subj or pc_subj or "",
            "primary_person_id": prim_pid,
            "title_or_caption": pc_cap or "",
        }

    pp_rows = q(
        cur,
        "SELECT id, person_id, photo_id, confidence_score, is_primary FROM person_photos ORDER BY id",
    )
    conn.close()

    # Precompute extreme vital bounds per profile from Birth/Death facts (fallback to birth_info/death_info).
    vital_bounds: dict[int, dict[str, int | None]] = {}
    for pid, pinfo in persons.items():
        pfacts = facts_by_person.get(pid, [])
        birth_years = [y for f in pfacts if f["fact_type"] == "Birth" for y in f["years"]]
        death_years = [y for f in pfacts if f["fact_type"] == "Death" for y in f["years"]]
        if not birth_years:
            birth_years = parse_years(pinfo["birth_info"])
        if not death_years:
            death_years = parse_years(pinfo["death_info"])
        vital_bounds[pid] = {
            "earliest_birth": min(birth_years) if birth_years else None,
            "latest_death": max(death_years) if death_years else None,
        }

    # =========================================================================
    # AUDIT 1: PROFILE DISENTANGLEMENT SCREENS (S1a - S4)
    # =========================================================================
    profile_rows: list[dict[str, str]] = []
    screen_counts: dict[str, int] = defaultdict(int)
    flagged_profiles_s1_s3: set[int] = set()

    def add_profile_row(
        screen: str,
        entity_id: str,
        name: str,
        evidence: str,
        sweep_status: str = "n/a",
        member_pids: list[int] | None = None,
    ) -> None:
        profile_rows.append({
            "screen": screen,
            "profile_or_group_id": entity_id,
            "name": name,
            "evidence": evidence,
            "sweep_status": sweep_status,
        })
        screen_counts[screen] += 1
        if member_pids is None and entity_id.isdigit():
            flagged_profiles_s1_s3.add(int(entity_id))

    def fact_src_summary(fact: dict[str, Any]) -> str:
        sids = sorted({str(s[0]) if s[0] is not None else "NULL" for s in fact["sources"]})
        return f"src=[{','.join(sids)}]" if sids else "src=[none]"

    # S1a: 2+ Birth facts or 2+ Death facts differing by > 2 years
    for pid, pinfo in persons.items():
        pfacts = facts_by_person.get(pid, [])
        reasons: list[str] = []
        for ftype in ("Birth", "Death"):
            typed = [f for f in pfacts if f["fact_type"] == ftype and f["years"]]
            if len(typed) >= 2:
                max_lo = max(min(f["years"]) for f in typed)
                min_hi = min(max(f["years"]) for f in typed)
                if max_lo - min_hi > 2:
                    items = [
                        f"{ftype}#{f['fact_id']}='{f['date_string']}'({min(f['years'])}..{max(f['years'])},{fact_src_summary(f)})"
                        for f in typed
                    ]
                    reasons.append(f"{ftype} spread={max_lo - min_hi}y: " + "; ".join(items))
        if reasons:
            add_profile_row("S1a", str(pid), pinfo["name"], " | ".join(reasons))

    # S1b: 2+ Name facts carrying materially different full names (not initial-only variants)
    for pid, pinfo in persons.items():
        name_facts = [f for f in facts_by_person.get(pid, []) if f["fact_type"] == "Name" and f["value_string"].strip()]
        if len(name_facts) < 2:
            continue
        material_pairs: list[str] = []
        for i in range(len(name_facts)):
            for j in range(i + 1, len(name_facts)):
                fa, fb = name_facts[i], name_facts[j]
                if not is_initial_only_variant(fa["value_string"], fb["value_string"]):
                    material_pairs.append(
                        f"fact#{fa['fact_id']}='{fa['value_string']}'({fact_src_summary(fa)}) vs "
                        f"fact#{fb['fact_id']}='{fb['value_string']}'({fact_src_summary(fb)})"
                    )
        if material_pairs:
            add_profile_row("S1b", str(pid), pinfo["name"], "; ".join(material_pairs))

    # S2a: any non-vital fact dated before earliest_birth - 1 or after latest_death + 1
    for pid, pinfo in persons.items():
        eb = vital_bounds[pid]["earliest_birth"]
        ld = vital_bounds[pid]["latest_death"]
        if eb is None and ld is None:
            continue
        offending: list[str] = []
        for f in facts_by_person.get(pid, []):
            if f["fact_type"] in ("Birth", "Death") or not f["years"]:
                continue
            f_lo, f_hi = min(f["years"]), max(f["years"])
            bad_before = eb is not None and f_hi < eb - 1
            bad_after = ld is not None and f_lo > ld + 1
            if bad_before or bad_after:
                reason = f"<birth-1({eb-1})" if bad_before else f">death+1({ld+1})"
                offending.append(
                    f"fact#{f['fact_id']}({f['fact_type']})='{f['date_string']}'[{reason},{fact_src_summary(f)}]"
                )
        if offending:
            add_profile_row(
                "S2a",
                str(pid),
                pinfo["name"],
                f"vitals=[{eb}..{ld}] | " + "; ".join(offending),
            )

    # S2b: Marriage > latest_death; Burial < latest_death; Census > latest_death
    for pid, pinfo in persons.items():
        ld = vital_bounds[pid]["latest_death"]
        if ld is None:
            continue
        offending_s2b: list[str] = []
        for f in facts_by_person.get(pid, []):
            if not f["years"]:
                continue
            f_lo, f_hi = min(f["years"]), max(f["years"])
            ft = f["fact_type"]
            if ft in ("Marriage", "Census") and f_lo > ld:
                offending_s2b.append(
                    f"fact#{f['fact_id']}({ft})='{f['date_string']}'>{ld}({fact_src_summary(f)})"
                )
            elif ft == "Burial" and f_hi < ld:
                offending_s2b.append(
                    f"fact#{f['fact_id']}(Burial)='{f['date_string']}'<{ld}({fact_src_summary(f)})"
                )
        if offending_s2b:
            add_profile_row("S2b", str(pid), pinfo["name"], f"latest_death={ld} | " + "; ".join(offending_s2b))

    # S2c: child_of where child_birth < parent_birth + 12 or child_birth > parent_death (+1 mother / +0 father)
    s2c_by_child: dict[int, list[str]] = defaultdict(list)
    for rel_id, child_id, parent_id, rel_ev in rel_child_of:
        if child_id not in persons or parent_id not in persons:
            continue
        c_eb = vital_bounds[child_id]["earliest_birth"]
        p_eb = vital_bounds[parent_id]["earliest_birth"]
        p_ld = vital_bounds[parent_id]["latest_death"]
        if c_eb is None:
            continue
        sex_cue = infer_parent_sex(persons[parent_id], rel_ev)
        grace = 1 if sex_cue == "mother" else 0
        violations: list[str] = []
        if p_eb is not None and c_eb < p_eb + 12:
            violations.append(f"child_birth({c_eb})<parent_birth+12({p_eb + 12})")
        if p_ld is not None and c_eb > p_ld + grace:
            note = " [parent_sex=unknown; within mother+1]" if (sex_cue == "unknown" and c_eb == p_ld + 1) else ""
            violations.append(f"child_birth({c_eb})>parent_death+{grace}({p_ld + grace}){note}")
        if violations:
            s2c_by_child[child_id].append(
                f"rel#{rel_id} child={child_id}({persons[child_id]['name']},b={c_eb}) "
                f"parent={parent_id}({persons[parent_id]['name']},b={p_eb},d={p_ld},sex_cue={sex_cue}): "
                + ", ".join(violations)
            )
    for child_id in sorted(s2c_by_child):
        add_profile_row("S2c", str(child_id), persons[child_id]["name"], " | ".join(s2c_by_child[child_id]))

    # S3a: profiles carrying any fact_quality_flags row
    fqf_by_person: dict[int, list[str]] = defaultdict(list)
    orphan_fqf = 0
    for fid, flag, note, pid, ftype, dstr in fqf_rows:
        if pid is None or pid not in persons:
            orphan_fqf += 1
            continue
        note_part = f",note='{note}'" if note else ""
        fqf_by_person[pid].append(f"fact#{fid}({ftype},{dstr}):flag={flag}{note_part}")
    for pid in sorted(fqf_by_person):
        add_profile_row("S3a", str(pid), persons[pid]["name"], " | ".join(fqf_by_person[pid]))

    # S3b: 3+ distinct (sources.dataset, sources.title) via facts->citations->sources + >=1 enrichment/import or XPAGE/carty
    for pid in sorted(persons):
        distinct_src_pages: set[tuple[str, str]] = set()
        datasets_seen: set[str] = set()
        enrichment_hits: set[str] = set()
        for f in facts_by_person.get(pid, []):
            for sid, ds, title, url in f["sources"]:
                if sid is None:
                    continue
                distinct_src_pages.add((ds, title))
                if ds:
                    datasets_seen.add(ds)
                ds_low = ds.lower()
                if any(k in ds_low for k in ENRICHMENT_DATASET_KEYWORDS) or ENRICHMENT_TITLE_RE.search(title):
                    enrichment_hits.add(f"{ds}:{title}" if title else ds)
        if len(distinct_src_pages) >= 3 and enrichment_hits:
            add_profile_row(
                "S3b",
                str(pid),
                persons[pid]["name"],
                f"distinct_sources(dataset+title)={len(distinct_src_pages)}; "
                f"datasets=[{', '.join(sorted(datasets_seen))}]; "
                f"enrichment_hits=[{format_id_list(sorted(enrichment_hits), 10)}]",
            )

    # S4: normalized-name collision groups (size >= 2)
    s4_groups = sorted(
        [(norm, pids) for norm, pids in norm_to_pids.items() if len(pids) >= 2],
        key=lambda item: (-len(item[1]), item[0]),
    )
    s4_total_profiles = sum(len(pids) for _, pids in s4_groups)
    for norm, pids in s4_groups:
        sorted_pids = sorted(pids)
        sample_names = sorted({persons[pid]["name"] for pid in sorted_pids})
        add_profile_row(
            "S4",
            f"group:{norm}",
            " / ".join(sample_names),
            f"group_size={len(sorted_pids)}; person_ids=[{', '.join(str(p) for p in sorted_pids)}]",
            sweep_status="unknown",
        )

    # =========================================================================
    # AUDIT 2: PHOTO ATTRIBUTION SCREENS (P1 - P4b)
    # =========================================================================
    photo_rows: list[dict[str, str]] = []
    photo_screen_counts: dict[str, int] = defaultdict(int)

    # Track link-level flags (by person_photos.id) for P4b and primary-link metrics
    link_flagged_p1_p3: set[int] = set()
    link_flagged_any: set[int] = set()
    links_by_photo: dict[int, list[tuple[int, int, int]]] = defaultdict(list)
    links_by_person: dict[int, list[tuple[int, int, int]]] = defaultdict(list)
    total_primary_links = 0
    flagged_primary_link_ids: set[int] = set()
    p2_undated_face_skipped_photos: set[int] = set()
    p2_undated_face_on_pre1920_links = 0

    for link_id, pid, ph_id, conf, is_primary in pp_rows:
        is_prim_int = 1 if is_primary else 0
        if is_prim_int:
            total_primary_links += 1
        links_by_photo[ph_id].append((link_id, pid, is_prim_int))
        links_by_person[pid].append((link_id, ph_id, is_prim_int))

    def add_photo_row(
        screen: str,
        link_id: Any,
        pid: int,
        ph_id: Any,
        is_prim: int,
        verdict: str,
        evidence: str,
        lead_pid: str = "",
    ) -> None:
        pname = persons[pid]["name"] if pid in persons else f"UNKNOWN({pid})"
        photo_rows.append({
            "screen": screen,
            "link_id": str(link_id),
            "person_id": str(pid),
            "person_name": pname,
            "photo_id": str(ph_id),
            "is_primary": str(is_prim),
            "verdict": verdict,
            "evidence": evidence,
            "lead_person_id": lead_pid,
        })
        photo_screen_counts[screen] += 1
        if isinstance(link_id, int):
            link_flagged_any.add(link_id)
            if screen in ("P1", "P2", "P3"):
                link_flagged_p1_p3.add(link_id)
            if is_prim:
                flagged_primary_link_ids.add(link_id)

    for link_id, pid, ph_id, conf, is_primary in pp_rows:
        is_prim_int = 1 if is_primary else 0
        if pid not in persons or ph_id not in photos:
            continue
        pinfo = persons[pid]
        ph = photos[ph_id]
        eb = vital_bounds[pid]["earliest_birth"]
        ld = vital_bounds[pid]["latest_death"]
        ph_years, yr_src = resolve_photo_year(ph)

        # P1: photo year > latest_death or < earliest_birth - 5
        if ph_years and (eb is not None or ld is not None):
            y_lo, y_hi = min(ph_years), max(ph_years)
            reasons_p1: list[str] = []
            if ld is not None and y_lo > ld:
                reasons_p1.append(f"photo_year({y_lo})>latest_death({ld})")
            if eb is not None and y_hi < eb - 5:
                reasons_p1.append(f"photo_year({y_hi})<earliest_birth-5({eb-5})")
            if reasons_p1:
                add_photo_row(
                    "P1",
                    link_id,
                    pid,
                    ph_id,
                    is_prim_int,
                    "impossible",
                    f"doc_type={ph['document_type']}; year_src={yr_src}; years={ph_years}; "
                    + "; ".join(reasons_p1)
                    + f"; caption='{ph['title_or_caption']}'",
                )

        # P2: color/modern photo (portrait/photograph with approx/parsed year >= 1950) on latest_death < 1920
        if ld is not None and ld < 1920:
            is_photo_or_face = (ph["document_type"] in PHOTO_DOC_TYPES) or ph["contains_face"]
            if is_photo_or_face:
                if ph_years and min(ph_years) >= 1950:
                    add_photo_row(
                        "P2",
                        link_id,
                        pid,
                        ph_id,
                        is_prim_int,
                        "impossible",
                        f"modern_photo year={min(ph_years)}({yr_src})>=1950; doc_type={ph['document_type']}; "
                        f"contains_face={int(ph['contains_face'])}; path='{ph['local_image_path']}'; latest_death={ld}",
                    )
                elif not ph_years and ph["contains_face"]:
                    p2_undated_face_skipped_photos.add(ph_id)
                    p2_undated_face_on_pre1920_links += 1

        # P3: subject_names matches a DIFFERENT profile's normalized name exactly and NOT attached profile's name
        candidates = extract_subject_candidates(ph["subject_names"])
        if candidates:
            attached_norm = pinfo["norm_name"]
            matched_different_pids: list[int] = []
            attached_matched = attached_norm in candidates
            if not attached_matched:
                # Also avoid flagging if attached person shares an initial-variant match with any candidate
                attached_matched = any(is_initial_only_variant(pinfo["name"], c) for c in candidates)
            if not attached_matched:
                matched_names: list[str] = []
                for cand in candidates:
                    hits = [mpid for mpid in norm_to_pids.get(cand, []) if mpid != pid]
                    if hits:
                        matched_different_pids.extend(hits)
                        matched_names.append(f"'{cand}'->[{','.join(str(h) for h in hits)}]")
                if matched_different_pids:
                    uniq_leads = sorted(set(matched_different_pids))
                    add_photo_row(
                        "P3",
                        link_id,
                        pid,
                        ph_id,
                        is_prim_int,
                        "wrong person",
                        f"subject_names='{ph['subject_names']}' does not match attached '{pinfo['name']}'; "
                        f"matched_profiles: {'; '.join(matched_names)}",
                        lead_pid=",".join(str(x) for x in uniq_leads),
                    )

    # P4a: photo_ids attached to 2+ distinct profiles (one row per link)
    shared_photo_ids = {
        ph_id for ph_id, lks in links_by_photo.items() if len({pid for _, pid, _ in lks}) >= 2
    }
    for ph_id in sorted(shared_photo_ids):
        lks = links_by_photo[ph_id]
        distinct_pids = sorted({pid for _, pid, _ in lks})
        for link_id, pid, is_prim_int in lks:
            add_photo_row(
                "P4a",
                link_id,
                pid,
                ph_id,
                is_prim_int,
                "uncertain",
                f"photo_id={ph_id} shared across {len(distinct_pids)} profiles: [{format_id_list(distinct_pids, 15)}]",
            )

    # P4b: profiles whose EVERY attached photo is flagged by P1-P3
    for pid in sorted(links_by_person):
        lks = links_by_person[pid]
        if lks and all(link_id in link_flagged_p1_p3 for link_id, _, _ in lks):
            flagged_ph = [ph_id for _, ph_id, _ in lks]
            flagged_lk = [link_id for link_id, _, _ in lks]
            has_prim = 1 if any(is_p for _, _, is_p in lks) else 0
            add_photo_row(
                "P4b",
                ",".join(str(x) for x in flagged_lk),
                pid,
                ",".join(str(x) for x in flagged_ph),
                has_prim,
                "uncertain",
                f"all links flagged ({len(lks)}/{len(lks)} links failed P1-P3): links={flagged_lk}, photos={flagged_ph}",
            )

    # =========================================================================
    # WRITE CSV OUTPUTS & HUMAN-READABLE DIGEST
    # =========================================================================
    prof_csv = SCRIPT_DIR / "register_profiles.csv"
    with prof_csv.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=["screen", "profile_or_group_id", "name", "evidence", "sweep_status"],
        )
        writer.writeheader()
        writer.writerows(profile_rows)

    photo_csv = SCRIPT_DIR / "register_photos.csv"
    with photo_csv.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "screen",
                "link_id",
                "person_id",
                "person_name",
                "photo_id",
                "is_primary",
                "verdict",
                "evidence",
                "lead_person_id",
            ],
        )
        writer.writeheader()
        writer.writerows(photo_rows)

    s4_all_pids = {pid for _, pids in s4_groups for pid in pids}
    distinct_flagged_all_audit1 = flagged_profiles_s1_s3 | s4_all_pids
    total_clean_links = actual_counts["person_photos"] - len(link_flagged_any)

    digest_lines = [
        "========================================================================",
        "FULL DISENTANGLEMENT + PHOTO ATTRIBUTION AUDIT (READ-ONLY)",
        f"Database: {DB_PATH}",
        "========================================================================",
        "",
        "1. BASELINE COUNTS",
        *(f"   - {tbl}: {actual_counts[tbl]} (expected {EXPECTED_BASELINE[tbl]})" for tbl in EXPECTED_BASELINE),
        "",
        "2. FINGERPRINT & SCHEMA NOTES",
        f"   - citations.source_id NULL count: {null_cit_source}",
        f"   - unified_photo_catalog.primary_person_id NULL count: {null_upc_primary}",
        f"   - SCHEMA NOTE (S3b): sources.page column present = {sources_has_page}; used distinct (sources.dataset, sources.title) via facts->citations->sources and matched enrichment/import datasets (gedcom/import/enrichment) plus XPAGE/carty patterns in sources.title.",
        f"   - SCHEMA NOTE (S2c): persons sex/gender column present = {persons_has_sex}; inferred mother vs father from parent.maiden_name and relationships.evidence_text when available, otherwise applied parent death+0 (annotating parent_sex=unknown edge cases within mother+1).",
        f"   - fact_quality_flags orphan/unlinked rows (no matching person): {orphan_fqf}",
        f"   - SCHEMA NOTE (P2): archival monochrome scans and modern photos both use .jpg/.png/.jpeg extensions, so extension alone cannot establish color/modern era; P2 flags portrait/photograph/face records with approximate_year (or parsed date/caption year) >= 1950 attached to profiles with latest_death < 1920, and skips {len(p2_undated_face_skipped_photos)} distinct undated contains_face=1 photos ({p2_undated_face_on_pre1920_links} pre-1920 death links) where era cannot be determined from catalog fields.",
        "",
        "3. AUDIT 1 DIGEST (PROFILE DISENTANGLEMENT)",
        f"   - S1a (Birth/Death >2y spread): {screen_counts['S1a']} profiles",
        f"   - S1b (Materially different Name facts): {screen_counts['S1b']} profiles",
        f"   - S2a (Non-vital facts outside [birth-1, death+1]): {screen_counts['S2a']} profiles",
        f"   - S2b (Post-death Marriage/Census or pre-death Burial): {screen_counts['S2b']} profiles",
        f"   - S2c (child_of biological impossibility): {screen_counts['S2c']} child profiles",
        f"   - S3a (fact_quality_flags attached): {screen_counts['S3a']} profiles",
        f"   - S3b (3+ distinct dataset+title & enrichment/import/XPAGE/carty): {screen_counts['S3b']} profiles",
        f"   - S4  (Normalized-name collision groups): {len(s4_groups)} groups covering {s4_total_profiles} profiles (all register rows marked sweep_status=unknown for Orbit reconciliation)",
        f"   - Audit 1 total distinct flagged profiles: {len(distinct_flagged_all_audit1)} (S1a-S3b only: {len(flagged_profiles_s1_s3)}; S4 collision members: {len(s4_all_pids)})",
        f"   - Total Audit 1 register rows: {len(profile_rows)}",
        "",
        "4. AUDIT 2 DIGEST (PHOTO ATTRIBUTION)",
        f"   - P1  (Photo year > death or < birth-5): {photo_screen_counts['P1']} links",
        f"   - P2  (Modern >=1950 photo on death <1920): {photo_screen_counts['P2']} links",
        f"   - P3  (subject_names matches different profile): {photo_screen_counts['P3']} links",
        f"   - P4a (Shared photo_id across 2+ profiles): {photo_screen_counts['P4a']} links ({len(shared_photo_ids)} distinct photos)",
        f"   - P4b (Profiles where ALL attached photos fail P1-P3): {photo_screen_counts['P4b']} profiles",
        f"   - Total Audit 2 register rows: {len(photo_rows)}",
        f"   - Audit 2 total flagged links: {len(link_flagged_any)} (of {actual_counts['person_photos']})",
        f"   - Audit 2 total clean links ({actual_counts['person_photos']} minus flagged): {total_clean_links}",
        f"   - Primary links (person_photos.is_primary = 1): {total_primary_links} total; {len(flagged_primary_link_ids)} flagged by any P screen (P1-P4a)",
        "",
        "========================================================================",
        "REGISTER 1: PROFILES (S1a - S4)",
        "========================================================================",
    ]

    txt_out = SCRIPT_DIR / "AUDIT_OUTPUT_full_disentangle.txt"
    with txt_out.open("w", encoding="utf-8") as fh:
        fh.write("\n".join(digest_lines) + "\n")
        for row in profile_rows:
            fh.write(
                f"[{row['screen']}] id={row['profile_or_group_id']} | name={row['name']} | "
                f"sweep={row['sweep_status']} | {row['evidence']}\n"
            )
        fh.write("\n========================================================================\n")
        fh.write("REGISTER 2: PHOTOS (P1 - P4b)\n")
        fh.write("========================================================================\n")
        for row in photo_rows:
            lead = f" | lead={row['lead_person_id']}" if row["lead_person_id"] else ""
            fh.write(
                f"[{row['screen']}] link_id={row['link_id']} | person={row['person_id']} ({row['person_name']}) | "
                f"photo_id={row['photo_id']} | is_primary={row['is_primary']} | verdict={row['verdict']}{lead} | "
                f"{row['evidence']}\n"
            )

    print("\n" + "\n".join(digest_lines[:-3]))
    print(f"\nWrote:\n  {txt_out}\n  {prof_csv}\n  {photo_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
