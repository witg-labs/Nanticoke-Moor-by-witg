#!/usr/bin/env python3
"""Read-only gender measurement audit against preservation_output/genealogy_preservation.db.

Measures where gender signal exists across schema fields, relationship text,
fact/citation text, linked obituaries, and period given names, and where signals
conflict. Writes:
  - AUDIT_OUTPUT_gender_measurement.txt
  - register_gender_conflicts.csv
  - register_gender_unknown.csv
next to this script. Never writes to the database.
"""

from __future__ import annotations

import csv
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent
DB_PATH = REPO_ROOT / "preservation_output" / "genealogy_preservation.db"

EXPECTED_BASELINE = {
    "persons": 3846,
    "facts": 25906,
    "citations": 35489,
    "relationships": 3920,
    "person_photos": 3209,
    "person_obituaries": 122,
}

# Built-in period given-name lists (1700-1960 Mid-Atlantic / Delmarva archive corpus).
# Francis (M) and Frances (F) are distinct; Jesse (M) and Jessie (ambiguous) are distinct.
FEMALE_GIVEN_NAMES = frozenset({
    "ada", "addie", "adelaide", "adele", "agnes", "alice", "alberta", "almeda",
    "almira", "alta", "alverta", "amanda", "amelia", "amy", "angeline", "anita",
    "ann", "anna", "annabelle", "annabell", "anne", "annette", "annie", "arlena",
    "arzelia", "augusta", "aurelia", "barbara", "beatrice", "bernadine", "bernice",
    "bertha", "bessie", "betty", "beulah", "blanche", "brenda", "carol", "caroline",
    "carolyn", "carrie", "catherine", "catharine", "celeste", "celia", "charlotte",
    "cheryl", "christina", "christine", "clara", "clarissa", "claudette", "colleen",
    "constance", "cora", "cordelia", "cornelia", "cynthia", "daisy", "deborah",
    "delia", "della", "delores", "delphine", "diane", "dianne", "dolly", "dolores",
    "donna", "dora", "doris", "dorothea", "dorothy", "edith", "edna", "effie",
    "eileen", "elaine", "eleanor", "eliza", "elizabeth", "elisabeth", "ella", "ellen",
    "elmira", "eloise", "elsie", "elvira", "emily", "emma", "estella", "estelle",
    "esther", "ethel", "etta", "eugenia", "eula", "eunice", "eva", "evelyn", "fannie",
    "fanny", "faye", "flora", "florence", "frances", "francine", "frieda", "genevieve",
    "georgia", "geraldine", "gertrude", "gladys", "gloria", "goldie", "grace",
    "gwendolyn", "hannah", "harriet", "harriett", "hattie", "hazel", "helen",
    "henrietta", "hester", "hilda", "hortense", "ida", "inez", "irene", "iris",
    "isabel", "isabella", "isabelle", "iva", "jane", "janet", "janice", "janine",
    "jeanette", "jeannette", "jennie", "jennifer", "joan", "joann", "joanne",
    "josephine", "joyce", "juanita", "judith", "judy", "julia", "julie", "june",
    "karen", "kate", "katherine", "kathleen", "kathryn", "katie", "laura", "lavinia",
    "leah", "lena", "leona", "lethia", "lida", "lillian", "lillie", "lilly", "linda",
    "lisa", "lizzie", "lois", "lorena", "loretta", "lorraine", "louisa", "louise",
    "lucia", "lucille", "lucinda", "lucy", "lula", "lucretia", "lydia", "mabel",
    "mable", "madeline", "mae", "maggie", "mahala", "mamie", "marcella", "margaret",
    "marguerite", "maria", "mariah", "marie", "marilyn", "marjorie", "martha",
    "mary", "matilda", "maud", "maude", "may", "maybelle", "mildred", "minnie",
    "miriam", "mollie", "molly", "myrtle", "nadine", "nancy", "naomi", "natalie",
    "nellie", "nettie", "nina", "nora", "norma", "odessa", "ola", "oleeta", "olga",
    "olive", "olivia", "opal", "ora", "pamela", "patience", "patricia", "paula",
    "pauline", "pearl", "peggy", "phebe", "phoebe", "phyllis", "priscilla",
    "rachel", "rebecca", "regina", "rhoda", "rita", "roberta", "rosa", "rosalie",
    "rose", "rosella", "rosetta", "rosie", "ruby", "ruth", "sabina", "sadie",
    "sallie", "sally", "sandra", "sara", "sarah", "selma", "sharon", "shirley",
    "sophia", "sophie", "stella", "sue", "susan", "susanna", "susannah", "suzanne",
    "sylvia", "tabitha", "teresa", "thelma", "theresa", "tillie", "vera", "verna",
    "veronica", "victoria", "viola", "violet", "virginia", "vivian", "wanda",
    "wilhelmina", "willa", "willie", "wilma", "winifred", "yvonne", "zelda",
})

MALE_GIVEN_NAMES = frozenset({
    "aaron", "abel", "abraham", "adam", "adolphus", "albert", "alexander", "alfred",
    "allen", "alonzo", "alvin", "amos", "andrew", "anthony", "archibald", "archie",
    "arnold", "arthur", "asa", "aubrey", "augustus", "austin", "barney", "barry",
    "benjamin", "bennett", "bernard", "bert", "billy", "bobby", "bowen", "bradley",
    "brady", "brian", "bruce", "byron", "caleb", "calvin", "carl", "cecil",
    "charles", "charlie", "chester", "clarence", "clark", "claude", "clayton",
    "cleveland", "clifford", "clifton", "clinton", "clyde", "cornelius", "curtis",
    "cyrus", "daniel", "david", "dean", "delbert", "dennis", "donald", "douglas",
    "earl", "earnest", "edgar", "edmund", "edward", "edwin", "elbert", "eldon",
    "eli", "elias", "elijah", "elisha", "elliott", "ellis", "elmer", "elwood",
    "emanuel", "emerson", "emil", "emmanuel", "emory", "enoch", "enos", "ephraim",
    "ernest", "eugene", "evan", "everett", "ezra", "felix", "ferdinand", "floyd",
    "forrest", "francis", "frank", "franklin", "fred", "frederick", "frazier",
    "garfield", "gardiner", "garrett", "gary", "george", "gerald", "gilbert",
    "glenn", "gordon", "grant", "gregory", "grover", "gus", "guy", "harold",
    "harrison", "harry", "harvey", "henry", "herbert", "herman", "herschel",
    "hershel", "hezekiah", "hiram", "homer", "hopewell", "horace", "howard",
    "hubert", "hugh", "ira", "irvin", "irving", "isaac", "isaiah", "israel",
    "ivan", "jack", "jacob", "james", "jasper", "jay", "jeremiah", "jerome",
    "jerry", "jesse", "jimmy", "joel", "john", "johnny", "jonathan", "joseph",
    "joshua", "josiah", "julian", "julius", "kenneth", "kevin", "larry",
    "lawrence", "lemuel", "leo", "leon", "leonard", "leroy", "lester", "levi",
    "levin", "lewis", "linford", "lloyd", "louis", "lowell", "lucas", "luther",
    "mahlon", "major", "malcolm", "manuel", "marcus", "mark", "marshall",
    "martin", "marvin", "mason", "matthew", "maurice", "melvin", "michael",
    "miles", "milton", "mitchell", "morris", "moses", "nathan", "nathaniel",
    "nehemiah", "nelson", "nicholas", "noah", "norman", "obed", "obediah",
    "oliver", "orlando", "orville", "oscar", "otto", "owen", "patrick", "paul",
    "peregrine", "perry", "peter", "philip", "phillip", "pierce", "purnell",
    "ralph", "randolph", "ray", "raymond", "reuben", "rex", "richard", "robert",
    "rodney", "roger", "roland", "ronald", "roscoe", "roy", "ruben", "rudolph",
    "rufus", "russell", "samuel", "sherman", "silas", "simon", "solomon",
    "spencer", "stanley", "stephen", "sterling", "steven", "stewart", "stuart",
    "sylvester", "theodore", "thomas", "timothy", "tobias", "vernon", "victor",
    "vincent", "virgil", "wade", "wallace", "walter", "warren", "wayne",
    "webster", "wendell", "wesley", "wilber", "wilbur", "wilbert", "wiley",
    "wilford", "wilfred", "william", "wm", "woodrow", "zachariah", "zachary",
})

AMBIGUOUS_GIVEN_NAMES = frozenset({
    "alex", "avery", "billie", "bobbie", "carey", "carroll", "chris", "clair",
    "courtney", "dale", "dana", "ferris", "frankie", "gale", "gene", "jan",
    "jean", "jessie", "jody", "jordan", "joy", "kelly", "kim", "lee", "leslie",
    "lin", "linden", "lonnie", "lynn", "marion", "merle", "morgan", "ora",
    "pat", "robin", "sandy", "shannon", "sidney", "stacy", "terry", "tracy",
    "tracey", "val", "willie",
})

# Keep female/male disjoint from ambiguous (e.g. remove 'willie'/'ora' from female if treated ambiguous)
FEMALE_GIVEN_NAMES = FEMALE_GIVEN_NAMES - AMBIGUOUS_GIVEN_NAMES
MALE_GIVEN_NAMES = MALE_GIVEN_NAMES - AMBIGUOUS_GIVEN_NAMES

WORD_MOTHER_RE = re.compile(r"\bmother(?:-in-law)?\b", re.IGNORECASE)
WORD_FATHER_RE = re.compile(r"\bfather(?:-in-law)?\b", re.IGNORECASE)
POSSESSIVE_REL_MOTHER_RE = re.compile(r"\b(?:his|her|their|my|its)\s+(?:widowed\s+)?mother\b", re.IGNORECASE)
POSSESSIVE_REL_FATHER_RE = re.compile(r"\b(?:his|her|their|my|its)\s+father\b", re.IGNORECASE)

HIS_WIFE_OR_WIFE_OF_RE = re.compile(r"\bhis\s+wife\b|\bwife\s+of\b|\bwife\b", re.IGNORECASE)
HER_HUSBAND_OR_HUSBAND_OF_RE = re.compile(r"\bher\s+husband\b|\bhusband\s+of\b", re.IGNORECASE)
STRICT_WIFE_PHRASE_RE = re.compile(r"\bhis\s+wife\b|\bwife\s+of\b", re.IGNORECASE)

DAUGHTER_OF_RE = re.compile(r"\bdaughter\s+of\b", re.IGNORECASE)
SON_OF_RE = re.compile(r"\bson\s+of\b", re.IGNORECASE)
WIDOW_RE = re.compile(r"\bwidow\b", re.IGNORECASE)
WIDOWER_RE = re.compile(r"\bwidower\b", re.IGNORECASE)
LEAVING_WIDOW_RE = re.compile(r"\bleaving\s+a\s+widow\b", re.IGNORECASE)

HONORIFIC_F_RE = re.compile(r"\bmrs\.|\bmiss\s+", re.IGNORECASE)
HONORIFIC_M_RE = re.compile(r"\bmr\.", re.IGNORECASE)

SHE_PRON_RE = re.compile(r"\b(?:she|her|hers|herself)\b", re.IGNORECASE)
HE_PRON_RE = re.compile(r"\b(?:he|him|his|himself)\b", re.IGNORECASE)

SKIP_FIRST_TOKENS = {"unknown", "unk", "mrs", "mr", "miss", "ms", "dr", "rev", "capt", "col", "sgt"}


def q(cur: sqlite3.Cursor, sql: str, params: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
    """Execute SQL query and immediately materialize all rows with fetchall()."""
    return cur.execute(sql, params).fetchall()


def extract_weak_token(first_name: str, full_name: str) -> str:
    """Extract first candidate alphabetic given-name token for dictionary lookup."""
    for source in (first_name, full_name):
        tokens = re.findall(r"[A-Za-z]+", source or "")
        for tok in tokens:
            low = tok.lower()
            if low in SKIP_FIRST_TOKENS:
                continue
            return low
    return ""


def name_tokens(person: dict[str, Any]) -> set[str]:
    """Return meaningful alphabetic tokens (len >= 2) from a person's name/first_name."""
    toks = set()
    for fld in (person["name"], person["first_name"]):
        for t in re.findall(r"[A-Za-z]+", fld or ""):
            tl = t.lower()
            if len(tl) >= 2 and tl not in SKIP_FIRST_TOKENS and tl not in {"jr", "sr", "ii", "iii"}:
                toks.add(tl)
    return toks


def role_word_matches_subject(text: str, word_re: re.Pattern[str], possessive_re: re.Pattern[str], person: dict[str, Any]) -> bool:
    """Return True if text calls `person` the role word ('mother'/'father') rather than another relative."""
    if not text or not word_re.search(text):
        return False
    # Census summary facts list other household members after 'Household:' or 'in the household of'
    scoped = text
    for marker in ("Household:", "in the household of"):
        if marker in scoped:
            scoped = scoped.split(marker, 1)[0]
    if not word_re.search(scoped):
        return False

    p_first = (re.findall(r"[A-Za-z]+", person["first_name"] or "") or [""])[0].lower()
    if not p_first:
        p_first = extract_weak_token("", person["name"])

    for m in word_re.finditer(scoped):
        start, end = m.span()
        before = scoped[max(0, start - 35):start]
        after = scoped[end:min(len(scoped), end + 35)]

        # Reject possessive ("her mother", "'s mother", "mother's") unless subject first_name is named right after
        if scoped[end:end + 2].lower() == "'s":
            continue
        if possessive_re.search(before + m.group(0)) or re.search(r"'s\s+(?:widowed\s+)?$", before, re.IGNORECASE):
            if p_first and re.search(rf"\b{re.escape(p_first)}\b", after, re.IGNORECASE):
                return True
            continue

        # Form "father[:] [as|named] <Name>" or "mother[:] <Name>" (death/marriage certs & headstone indexes)
        m_after = re.match(r"^\s*(?::|as|named(?:\s+only\s+as)?|was)?\s+([A-Z][a-z]+)\b", after)
        if m_after:
            named_tok = m_after.group(1).lower()
            if named_tok in {"of", "and", "in", "on", "at", "unknown"}:
                pass
            elif named_tok == p_first:
                return True
            else:
                # Explicitly names a different first name immediately after father/mother (e.g. "father Thomas Carrey")
                continue

        # Headstone-index pattern: '<First> <Last> <years> "Father"' -> verify nearby preceding name isn't another person
        m_head = re.search(r"\b([A-Z][a-z]{2,})\s+[A-Z][a-z.]*\s+(?:\d{1,2}/\d{1,2}/)?\d{4}[\s\-–\d/]*[\"']?\s*$", before)
        if m_head and m_head.group(1).lower() != p_first:
            continue

        return True
    return False


def spouse_phrase_points_at(
    ev_text: str,
    target: dict[str, Any],
    other: dict[str, Any],
    role: str,
) -> bool:
    """Determine whether a spouse row's wife/husband wording points at `target` (vs `other`).

    role is 'wife' or 'husband'.
    """
    ev_low = (ev_text or "").lower()
    t_first = (re.findall(r"[A-Za-z]+", target["first_name"] or "") or [""])[0].lower()
    o_first = (re.findall(r"[A-Za-z]+", other["first_name"] or "") or [""])[0].lower()

    if role == "wife":
        # Explicit name pattern "(Wife of ...)" on target profile itself
        if re.search(r"\bwife\s+of\b", target["name"], re.IGNORECASE):
            return True
        if not STRICT_WIFE_PHRASE_RE.search(ev_text):
            return False
        # e.g. "wife of Robert James Conaway" -> points away from Robert (other) toward target!
        if re.search(rf"\bwife\s+of\s+{re.escape(o_first)}\b", ev_low) if o_first else False:
            return True
        # e.g. "his wife Sarah" / "his wife, Mary Jane" -> points at named wife
        m_hw = re.search(r"\bhis\s+wife[,]?\s+([A-Za-z]+)", ev_low)
        if m_hw:
            named = m_hw.group(1).lower()
            if named in name_tokens(target):
                return True
            if named in name_tokens(other):
                return False
        # e.g. "Sarah his wife" / "Phebe his wife" -> name before "his wife"
        m_pre = re.search(r"([A-Za-z]+)\s+his\s+wife\b", ev_low)
        if m_pre and not m_hw:
            # Handle common Phebe/Phoebe spelling variant cleanly via prefix check
            named = m_pre.group(1).lower()
            if named in name_tokens(target) or (len(named) >= 3 and any(t.startswith(named[:2]) for t in name_tokens(target))):
                return True
            if named in name_tokens(other):
                return False
        # Fallback: target name starts clause with "Wife" (e.g. "Wife in Harry Mosley's household")
        if re.match(r"^\s*wife\b", ev_low) and o_first and re.search(rf"\b{re.escape(o_first)}\b", ev_low):
            return True
        # Symmetric fallback if only target contains "(Wife of" or no disambiguator
        if re.search(r"\bwife\s+of\b", ev_low) and t_first and not re.search(rf"\bwife\s+of\s+{re.escape(t_first)}\b", ev_low):
            return True
        return False

    # role == "husband"
    if not HER_HUSBAND_OR_HUSBAND_OF_RE.search(ev_text):
        return False
    if o_first and re.search(rf"\bhusband\s+of\s+{re.escape(o_first)}\b", ev_low):
        return True
    if o_first and re.search(rf"\b{re.escape(o_first)}\b.*\bher\s+(?:first\s+)?husband\b", ev_low):
        # e.g. "Catherine ... death of her husband ... married William ... buried next to her first husband, Robert"
        return True
    m_hh = re.search(r"\bher\s+(?:first\s+)?husband[,]?\s+([A-Za-z]+)", ev_low)
    if m_hh:
        named = m_hh.group(1).lower()
        if named in name_tokens(target):
            return True
        if named in name_tokens(other):
            return False
    return t_first != "" and not re.search(rf"\bhusband\s+of\s+{re.escape(t_first)}\b", ev_low)


def child_parent_rel_matches(ev_text: str, role: str, parent: dict[str, Any]) -> bool:
    """Return True if a child_of/parent_of evidence_text calls the parent endpoint `role` ('mother'|'father')."""
    if not ev_text:
        return False
    has_m = bool(WORD_MOTHER_RE.search(ev_text))
    has_f = bool(WORD_FATHER_RE.search(ev_text))
    if role == "mother" and not has_m:
        return False
    if role == "father" and not has_f:
        return False
    # If ONLY the target role appears (and it's not negated like "mother is not named"), accept!
    if role == "mother" and "mother is not named" in ev_text.lower():
        return False
    if role == "father" and "father is not named" in ev_text.lower():
        return False
    if not (has_m and has_f):
        return True
    # Both "mother" and "father" appear in the same relationship note -> disambiguate via parent's first name
    target_re = WORD_MOTHER_RE if role == "mother" else WORD_FATHER_RE
    p_first = (re.findall(r"[A-Za-z]+", parent["first_name"] or "") or [""])[0].lower()
    if not p_first:
        p_first = extract_weak_token("", parent["name"])
    if not p_first:
        return False
    for m in target_re.finditer(ev_text):
        after = ev_text[m.end():min(len(ev_text), m.end() + 40)].lower()
        if re.search(rf"\b{re.escape(p_first)}\b", after):
            return True
    return False


def fact_matches_f4_m2(text: str, person: dict[str, Any], target_token: str) -> bool:
    """Return True if fact value/date/place applies daughter of / son of / widow / widower to `person`."""
    if not text:
        return False
    low = text.lower()
    if target_token == "daughter_of":
        for m in DAUGHTER_OF_RE.finditer(text):
            before = text[max(0, m.start() - 45):m.start()].lower()
            # Exclude marriage clauses describing the spouse: "Married Allece Dorene Clark, daughter of ..."
            if re.search(r"\bmarried\b[^.;]*,\s*$", before):
                continue
            return True
        return False
    if target_token == "son_of":
        for m in SON_OF_RE.finditer(text):
            before = text[max(0, m.start() - 45):m.start()].lower()
            if re.search(r"\bmarried\b[^.;]*,\s*$", before):
                continue
            return True
        return False
    if target_token == "widow":
        if LEAVING_WIDOW_RE.search(low):
            return False
        for m in WIDOW_RE.finditer(low):
            before = low[max(0, m.start() - 25):m.start()]
            after = low[m.end():min(len(low), m.end() + 30)]
            if "leaving a" in before or "their widowed" in before:
                continue
            # If text says "widow Lydia Clark", confirm subject matches Lydia
            m_after = re.match(r"\s+([a-z]+)", after)
            if m_after and m_after.group(1) not in {"of", "and", "who", "in"}:
                if m_after.group(1) not in name_tokens(person):
                    continue
            return True
        return False
    if target_token == "widower":
        return bool(WIDOWER_RE.search(low))
    return False


def main() -> int:
    if not DB_PATH.exists():
        print(f"ERROR: Database not found at {DB_PATH}", file=sys.stderr)
        return 1

    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    cur = conn.cursor()

    # =========================================================================
    # BASELINE GATE
    # =========================================================================
    actual_counts = {
        tbl: q(cur, f"SELECT COUNT(*) FROM {tbl}")[0][0]
        for tbl in EXPECTED_BASELINE
    }
    print("=== BASELINE GATE ===")
    for tbl, expected in EXPECTED_BASELINE.items():
        actual = actual_counts[tbl]
        status = "OK" if actual == expected else "MISMATCH"
        print(f"  {tbl}: {actual} (expected {expected}) [{status}]")

    abort_tables = [t for t in ("persons", "facts", "relationships") if actual_counts[t] != EXPECTED_BASELINE[t]]
    if abort_tables:
        print(f"\nABORTING: baseline mismatch on: {', '.join(abort_tables)}", file=sys.stderr)
        return 2

    # =========================================================================
    # STEP 0: SCHEMA REALITY INSPECTION
    # =========================================================================
    person_cols = [r[1] for r in q(cur, "PRAGMA table_info(persons)")]
    all_tables = [r[0] for r in q(cur, "SELECT name FROM sqlite_master WHERE type IN ('table','view') ORDER BY name")]
    gender_named_cols: list[tuple[str, str]] = []
    for tbl in all_tables:
        for r in q(cur, f"PRAGMA table_info({tbl})"):
            col = r[1]
            if any(k in col.lower() for k in ("sex", "gender", "male", "female")):
                gender_named_cols.append((tbl, col))
    fact_types = q(cur, "SELECT fact_type, COUNT(*) FROM facts GROUP BY fact_type ORDER BY fact_type")
    rel_types = q(cur, "SELECT relationship_type, COUNT(*) FROM relationships GROUP BY relationship_type ORDER BY relationship_type")

    # =========================================================================
    # MATERIALIZE ALL AUDIT INPUTS ONCE (shared-cursor rule satisfied)
    # =========================================================================
    persons_rows = q(
        cur,
        "SELECT person_id, name, first_name, maiden_name, married_last_name, dataset_source FROM persons ORDER BY person_id",
    )
    persons: dict[int, dict[str, Any]] = {}
    for pid, name, first_name, maiden_name, married_last_name, ds in persons_rows:
        persons[pid] = {
            "person_id": pid,
            "name": name or "",
            "first_name": first_name or "",
            "maiden_name": (maiden_name or "").strip(),
            "married_last_name": (married_last_name or "").strip(),
            "dataset_source": ds or "(null/empty)",
        }

    facts_rows = q(
        cur,
        "SELECT fact_id, person_id, fact_type, value_string, date_string, place_string FROM facts ORDER BY person_id, fact_id",
    )
    facts_by_person: dict[int, list[dict[str, Any]]] = defaultdict(list)
    fact_to_person: dict[int, int] = {}
    for fid, pid, ftype, vstr, dstr, pstr in facts_rows:
        facts_by_person[pid].append({
            "fact_id": fid,
            "fact_type": ftype or "",
            "value_string": vstr or "",
            "date_string": dstr or "",
            "place_string": pstr or "",
        })
        fact_to_person[fid] = pid

    cit_rows = q(
        cur,
        "SELECT citation_id, fact_id, evidence_text FROM citations WHERE TRIM(COALESCE(evidence_text, '')) != '' ORDER BY fact_id, citation_id",
    )
    cits_by_person: dict[int, list[tuple[int, int, str]]] = defaultdict(list)
    for cid, fid, ev_text in cit_rows:
        pid = fact_to_person.get(fid)
        if pid is not None:
            cits_by_person[pid].append((cid, fid, ev_text))

    rel_rows = q(
        cur,
        "SELECT id, person_a_id, person_b_id, relationship_type, evidence_text FROM relationships ORDER BY id",
    )
    # Index parent links, spouse links, and general profile relationships
    is_parent_in_rel: set[int] = set()
    parent_rels_by_parent: dict[int, list[tuple[int, str, str]]] = defaultdict(list)
    spouse_rels_by_person: dict[int, list[tuple[int, int, str]]] = defaultdict(list)
    has_spouse_row: set[int] = set()
    for rid, pa_id, pb_id, rtype, ev_text in rel_rows:
        ev = ev_text or ""
        if rtype == "child_of":
            # person_a_id is child, person_b_id is parent
            is_parent_in_rel.add(pb_id)
            parent_rels_by_parent[pb_id].append((rid, rtype, ev))
        elif rtype == "parent_of":
            # person_a_id is parent, person_b_id is child
            is_parent_in_rel.add(pa_id)
            parent_rels_by_parent[pa_id].append((rid, rtype, ev))
        elif rtype in ("spouse", "spouse_of"):
            has_spouse_row.add(pa_id)
            has_spouse_row.add(pb_id)
            spouse_rels_by_person[pa_id].append((rid, pb_id, ev))
            spouse_rels_by_person[pb_id].append((rid, pa_id, ev))

    obit_rows = q(
        cur,
        """
        SELECT po.person_id, po.obituary_id, po.role, o.full_text
        FROM person_obituaries po
        JOIN obituaries o ON po.obituary_id = o.id
        ORDER BY po.person_id, po.obituary_id
        """,
    )
    obits_by_person: dict[int, list[tuple[int, str, str]]] = defaultdict(list)
    for pid, obit_id, role, full_text in obit_rows:
        obits_by_person[pid].append((obit_id, role or "", full_text or ""))

    conn.close()

    # =========================================================================
    # EVALUATE SIGNALS PER PROFILE
    # =========================================================================
    raw_f2_naive_count = sum(
        1 for p in persons.values()
        if p["married_last_name"] and p["married_last_name"].lower() != p["maiden_name"].lower()
    )

    signal_counts: Counter[str] = Counter()
    bucket_counts: Counter[str] = Counter()
    weak_dir_counts: Counter[str] = Counter()
    conflict_pair_counts: Counter[str] = Counter()
    unknown_by_ds: Counter[str] = Counter()
    unknown_zero_facts = 0
    spouse_no_strong_count = 0

    conflict_rows: list[dict[str, str]] = []
    unknown_rows: list[dict[str, str]] = []

    for pid in sorted(persons):
        p = persons[pid]
        pfacts = facts_by_person.get(pid, [])
        pcits = cits_by_person.get(pid, [])

        f_sigs: dict[str, list[str]] = defaultdict(list)
        m_sigs: dict[str, list[str]] = defaultdict(list)

        # F1: maiden_name is non-empty
        if p["maiden_name"]:
            f_sigs["F1"].append(f"persons.maiden_name='{p['maiden_name']}'")

        # F2: married_last_name is non-empty AND differs from non-empty maiden_name (see SCHEMA NOTE)
        if p["maiden_name"] and p["married_last_name"] and p["married_last_name"].lower() != p["maiden_name"].lower():
            f_sigs["F2"].append(
                f"persons.maiden_name='{p['maiden_name']}' != married_last_name='{p['married_last_name']}'"
            )

        # F3 (parent in child_of/parent_of + called "mother"; OR spouse row his wife/wife of pointing at profile)
        if pid in is_parent_in_rel:
            for f in pfacts:
                if role_word_matches_subject(f["value_string"], WORD_MOTHER_RE, POSSESSIVE_REL_MOTHER_RE, p):
                    f_sigs["F3"].append(f"fact#{f['fact_id']}({f['fact_type']}):'mother'")
            for cid, fid, cev in pcits:
                if role_word_matches_subject(cev, WORD_MOTHER_RE, POSSESSIVE_REL_MOTHER_RE, p):
                    f_sigs["F3"].append(f"cit#{cid}(fact#{fid}):'mother'")
            for rid, rtype, rev in parent_rels_by_parent.get(pid, []):
                if child_parent_rel_matches(rev, "mother", p):
                    f_sigs["F3"].append(f"rel#{rid}({rtype}):'mother'")
        for rid, other_id, sev in spouse_rels_by_person.get(pid, []):
            other = persons.get(other_id)
            if other and spouse_phrase_points_at(sev, p, other, "wife"):
                f_sigs["F3"].append(f"rel#{rid}(spouse):wife-phrase pointing at #{pid}")

        # M1 (called "father" in fact/citation/relationship; OR spouse row husband of/her husband pointing at profile)
        for f in pfacts:
            if role_word_matches_subject(f["value_string"], WORD_FATHER_RE, POSSESSIVE_REL_FATHER_RE, p):
                m_sigs["M1"].append(f"fact#{f['fact_id']}({f['fact_type']}):'father'")
        for cid, fid, cev in pcits:
            if role_word_matches_subject(cev, WORD_FATHER_RE, POSSESSIVE_REL_FATHER_RE, p):
                m_sigs["M1"].append(f"cit#{cid}(fact#{fid}):'father'")
        for rid, rtype, rev in parent_rels_by_parent.get(pid, []):
            if child_parent_rel_matches(rev, "father", p):
                m_sigs["M1"].append(f"rel#{rid}({rtype}):'father'")
        for rid, other_id, sev in spouse_rels_by_person.get(pid, []):
            other = persons.get(other_id)
            if other and spouse_phrase_points_at(sev, p, other, "husband"):
                m_sigs["M1"].append(f"rel#{rid}(spouse):husband-phrase pointing at #{pid}")

        # F4 / M2: daughter of / son of / widow / widower in fact text; Mrs./Miss / Mr. in Name fact or persons.name
        for f in pfacts:
            combined = " ".join(s for s in (f["value_string"], f["date_string"], f["place_string"]) if s)
            if fact_matches_f4_m2(combined, p, "daughter_of"):
                f_sigs["F4"].append(f"fact#{f['fact_id']}({f['fact_type']}):'daughter of'")
            if fact_matches_f4_m2(combined, p, "widow"):
                f_sigs["F4"].append(f"fact#{f['fact_id']}({f['fact_type']}):'widow'")
            if fact_matches_f4_m2(combined, p, "son_of"):
                m_sigs["M2"].append(f"fact#{f['fact_id']}({f['fact_type']}):'son of'")
            if fact_matches_f4_m2(combined, p, "widower"):
                m_sigs["M2"].append(f"fact#{f['fact_id']}({f['fact_type']}):'widower'")
            if f["fact_type"] == "Name":
                if HONORIFIC_F_RE.search(f["value_string"]):
                    f_sigs["F4"].append(f"fact#{f['fact_id']}(Name):honorific('{f['value_string']}')")
                if HONORIFIC_M_RE.search(f["value_string"]):
                    m_sigs["M2"].append(f"fact#{f['fact_id']}(Name):honorific('{f['value_string']}')")
        if HONORIFIC_F_RE.search(p["name"]):
            f_sigs["F4"].append(f"persons.name:honorific('{p['name']}')")
        if HONORIFIC_M_RE.search(p["name"]):
            m_sigs["M2"].append(f"persons.name:honorific('{p['name']}')")

        # F5 / M3: linked obituary pronoun dominance
        she_cnt = 0
        he_cnt = 0
        obit_ids: list[int] = []
        for obit_id, _role, full_text in obits_by_person.get(pid, []):
            obit_ids.append(obit_id)
            she_cnt += len(SHE_PRON_RE.findall(full_text))
            he_cnt += len(HE_PRON_RE.findall(full_text))
        if she_cnt > he_cnt and she_cnt > 0:
            f_sigs["F5"].append(f"obituaries={obit_ids}(she/her={she_cnt},he/him={he_cnt})")
        elif he_cnt > she_cnt and he_cnt > 0:
            m_sigs["M3"].append(f"obituaries={obit_ids}(he/him={he_cnt},she/her={she_cnt})")

        # Weak signal (W): first token of first_name (or persons.name)
        w_dir = ""
        w_tok = extract_weak_token(p["first_name"], p["name"])
        if w_tok and w_tok not in AMBIGUOUS_GIVEN_NAMES:
            if w_tok in FEMALE_GIVEN_NAMES:
                w_dir = "F"
            elif w_tok in MALE_GIVEN_NAMES:
                w_dir = "M"

        # Update per-signal fire counts (unique profiles per signal)
        for s in f_sigs:
            signal_counts[s] += 1
        for s in m_sigs:
            signal_counts[s] += 1
        if w_dir:
            signal_counts["W"] += 1
            signal_counts[f"W-{w_dir}"] += 1

        # Classification (mutually exclusive bucket)
        has_f = bool(f_sigs)
        has_m = bool(m_sigs)
        if has_f and not has_m:
            bucket = "FEMALE-STRONG"
        elif has_m and not has_f:
            bucket = "MALE-STRONG"
        elif has_f and has_m:
            bucket = "CONFLICT"
            f_desc = "; ".join(f"{k}=[{', '.join(v)}]" for k, v in sorted(f_sigs.items()))
            m_desc = "; ".join(f"{k}=[{', '.join(v)}]" for k, v in sorted(m_sigs.items()))
            for fk, mk in product(sorted(f_sigs), sorted(m_sigs)):
                conflict_pair_counts[f"{fk} vs {mk}"] += 1
            conflict_rows.append({
                "person_id": str(pid),
                "name": p["name"],
                "f_signals": f_desc,
                "m_signals": m_desc,
                "weak_signal": f"W-{w_dir}('{w_tok}')" if w_dir else "none",
            })
        elif w_dir:
            bucket = "WEAK-ONLY"
            weak_dir_counts[w_dir] += 1
        else:
            bucket = "UNKNOWN"
            unknown_by_ds[p["dataset_source"]] += 1
            if len(pfacts) == 0:
                unknown_zero_facts += 1
            unknown_rows.append({
                "person_id": str(pid),
                "name": p["name"],
            })

        bucket_counts[bucket] += 1
        if not has_f and not has_m and pid in has_spouse_row:
            spouse_no_strong_count += 1

    # =========================================================================
    # WRITE CSV REGISTERS
    # =========================================================================
    conflict_csv = SCRIPT_DIR / "register_gender_conflicts.csv"
    with conflict_csv.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["person_id", "name", "f_signals", "m_signals", "weak_signal"])
        writer.writeheader()
        writer.writerows(conflict_rows)

    unknown_csv = SCRIPT_DIR / "register_gender_unknown.csv"
    with unknown_csv.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["person_id", "name"])
        writer.writeheader()
        writer.writerows(unknown_rows)

    # =========================================================================
    # BUILD DIGEST & OUTPUT TEXT
    # =========================================================================
    total_persons = actual_counts["persons"]

    def pct(n: int) -> str:
        return f"{(100.0 * n / total_persons):.2f}%"

    digest_lines = [
        "========================================================================",
        "GENDER MEASUREMENT AUDIT (READ-ONLY)",
        f"Database: {DB_PATH}",
        "========================================================================",
        "",
        "1. BASELINE COUNTS",
        *(f"   - {tbl}: {actual_counts[tbl]} (expected {EXPECTED_BASELINE[tbl]})" for tbl in EXPECTED_BASELINE),
        "",
        "2. STEP 0: SCHEMA REALITY & WHERE GENDER SIGNAL EXISTS",
        f"   - persons columns ({len(person_cols)}): {', '.join(person_cols)}",
        f"   - Any column matching sex/gender/male/female across all {len(all_tables)} tables/views: {gender_named_cols if gender_named_cols else 'NONE (0 columns)'}",
        f"   - Distinct fact_type values ({len(fact_types)}): " + ", ".join(f"{ft}({cnt})" for ft, cnt in fact_types),
        f"   - Distinct relationship_type values ({len(rel_types)}): " + ", ".join(f"{rt}({cnt})" for rt, cnt in rel_types),
        "   - Where gender signal can exist today: (1) persons.maiden_name & persons.married_last_name, (2) Honorifics ('Mrs.'/'Miss'/'Mr.') on persons.name and Name facts, (3) Family-role prose/markers ('mother'/'father'/'his wife'/'wife of'/'her husband'/'husband of'/'daughter of'/'son of'/'widow'/'widower') in facts, citations.evidence_text, and relationships.evidence_text, (4) Linked obituary full_text pronouns via person_obituaries -> obituaries.full_text, and (5) Given names in first_name / name.",
        f"   - SCHEMA NOTE (F2): persons lacks a general last_name/surname column, so married_last_name stores ordinary surnames for 3,835/3,846 profiles (both men and women; naive raw married_last_name != '' and != maiden_name fires on {raw_f2_naive_count} profiles). Therefore F2 is measured strictly where BOTH maiden_name and married_last_name are non-empty and differ (N={signal_counts['F2']}).",
        "   - SCHEMA NOTE (F5/M3): person_obituaries joins cleanly to obituaries.full_text via obituary_id=obituaries.id (122 rows; some obituaries link multiple people at lower confidence).",
        "",
        "3. CLASSIFICATION BUCKETS (N=3,846; mutually exclusive)",
        f"   - FEMALE-STRONG : {bucket_counts['FEMALE-STRONG']:>4} ({pct(bucket_counts['FEMALE-STRONG'])})",
        f"   - MALE-STRONG   : {bucket_counts['MALE-STRONG']:>4} ({pct(bucket_counts['MALE-STRONG'])})",
        f"   - CONFLICT      : {bucket_counts['CONFLICT']:>4} ({pct(bucket_counts['CONFLICT'])})",
        f"   - WEAK-ONLY     : {bucket_counts['WEAK-ONLY']:>4} ({pct(bucket_counts['WEAK-ONLY'])}) [Female={weak_dir_counts['F']} ({pct(weak_dir_counts['F'])}), Male={weak_dir_counts['M']} ({pct(weak_dir_counts['M'])})]",
        f"   - UNKNOWN       : {bucket_counts['UNKNOWN']:>4} ({pct(bucket_counts['UNKNOWN'])})",
        "",
        "4. PER-SIGNAL FIRE COUNTS (profiles)",
        f"   - F1 (maiden_name non-empty)                      : {signal_counts['F1']}",
        f"   - F2 (maiden_name & married_last_name both != '' & differ): {signal_counts['F2']} [raw naive={raw_f2_naive_count}]",
        f"   - F3 (parent called mother / spouse wife pointer) : {signal_counts['F3']}",
        f"   - M1 (called father / spouse husband pointer)     : {signal_counts['M1']}",
        f"   - F4 (daughter of / widow / Mrs. / Miss)          : {signal_counts['F4']}",
        f"   - M2 (son of / widower / Mr.)                     : {signal_counts['M2']}",
        f"   - F5 (obituary she/her dominant)                  : {signal_counts['F5']}",
        f"   - M3 (obituary he/him dominant)                   : {signal_counts['M3']}",
        f"   - W  (given-name dict match)                      : {signal_counts['W']} [W-F={signal_counts['W-F']}, W-M={signal_counts['W-M']}]",
        "",
        "5. CONFLICT BREAKDOWN (top 5 colliding signal pairs)",
        *(
            [f"   - {pair}: {cnt} profiles" for pair, cnt in conflict_pair_counts.most_common(5)]
            if conflict_pair_counts else ["   - (none)"]
        ),
        "",
        "6. UNKNOWN & SPOUSE-UNSIGNALED METRICS",
        f"   - UNKNOWN profiles with zero facts: {unknown_zero_facts} / {bucket_counts['UNKNOWN']}",
        f"   - Profiles with spouse/spouse_of row but NO strong signal (WEAK-ONLY or UNKNOWN): {spouse_no_strong_count}",
        "   - UNKNOWN breakdown by dataset_source:",
        *[f"     * {ds}: {cnt}" for ds, cnt in unknown_by_ds.most_common()],
        "",
        "7. GIVEN-NAME DICTIONARY USED FOR WEAK SIGNAL (W)",
        f"   - FEMALE ({len(FEMALE_GIVEN_NAMES)}): {', '.join(sorted(FEMALE_GIVEN_NAMES))}",
        f"   - MALE ({len(MALE_GIVEN_NAMES)}): {', '.join(sorted(MALE_GIVEN_NAMES))}",
        f"   - AMBIGUOUS / NO SIGNAL ({len(AMBIGUOUS_GIVEN_NAMES)}): {', '.join(sorted(AMBIGUOUS_GIVEN_NAMES))}",
        "",
        "========================================================================",
        f"REGISTER 1: GENDER CONFLICTS ({len(conflict_rows)} rows)",
        "========================================================================",
    ]

    txt_out = SCRIPT_DIR / "AUDIT_OUTPUT_gender_measurement.txt"
    with txt_out.open("w", encoding="utf-8") as fh:
        fh.write("\n".join(digest_lines) + "\n")
        for r in conflict_rows:
            fh.write(
                f"[CONFLICT] id={r['person_id']} | name={r['name']} | "
                f"F=[{r['f_signals']}] | M=[{r['m_signals']}] | weak={r['weak_signal']}\n"
            )
        fh.write("\n========================================================================\n")
        fh.write(f"REGISTER 2: GENDER UNKNOWN ({len(unknown_rows)} rows)\n")
        fh.write("========================================================================\n")
        for r in unknown_rows:
            fh.write(f"[UNKNOWN] id={r['person_id']} | name={r['name']}\n")

    print("\n" + "\n".join(digest_lines[:-3]))
    print(f"\nWrote:\n  {txt_out}\n  {conflict_csv}\n  {unknown_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
