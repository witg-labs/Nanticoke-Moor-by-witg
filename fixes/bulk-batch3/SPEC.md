# Bulk Batch 3 — SPEC

Family Archive bulk accuracy program, Batch 3. Source of rulings:
`BULK_ACCURACY_RULING_SHEET.md` (ruled in full 2026-11-28), Section 2
(the 12 detach/flag lines) and Section 3 (combined rulings), RULED
PARTS ONLY. Built 2026-11-29; count gates re-armed to the
post-Horace audit state 2026-11-29 (see Arming state and
Sequencing below).

## Where this package lives

Built in a plain folder, `~/workspace/family-archive/bulk3-build/fixes/bulk-batch3/`,
not in the `bulk3-worktree` checkout: creating that worktree drew a
system execution-risk flag, so per the standing instruction its
content is not used. All five package files were written fresh here.
On the PC, the folder goes to `fixes/bulk-batch3/` on branch
`fix/bulk-batch3` as usual.

## Files

- `bulk_batch3_package.json` — the spec the apply executes.
- `apply_bulk_batch3_package.py` — backup-first, gated, single
  transaction, idempotent, stop-on-surprise. After commit it re-runs
  the repo export (both candidate paths, repo root and
  `pipeline/export/`) and checks the aggregate export.
- `harness_bulk3.py` — mock at live counts with the real constraints
  (persons.name UNIQUE, facts.fact_type NOT NULL,
  fact_quality_flags.fact_id PRIMARY KEY, person_photos.is_primary
  NOT NULL). 22/22 checks pass, including a stop-on-surprise run.
  Never named `test_*.py`.
- `audit_bulk3.py` — read-only, two-cursor. Dumps every touched
  profile in full, both endpoint pairs with stored row ids, the flag
  targets' existing flag rows, and context profiles 315 and 409.
- `unassigned_evidence_register.json` — template; the apply writes
  the real register (full detached rows) at run time.

## Arming state (live, post Batch 2 + Horace, re-armed 2026-11-29)

persons 3831, facts 25967, citations 35578, relationships 3948,
sources 2712, person_photos 3215, max person_id 12048. These are the
counts from the PC audit (`audit_bulk3.py`, run 2026-11-29 against
the live DB after Batch 2 and the Horace package landed); the spec's
count gates were re-armed to them the same day. Profile fact sets and
citation ids were armed from the production person JSONs fetched
2026-11-29 (the exports reflect the live DB). Stored relationship
row ids are NOT knowable from the exports (the export's rel_id is
the related person's id), so the two relationship detaches are
endpoint-armed and resolved by the apply at run time; the audit
resolved their stored rows (see the detach section), so the
relationships after-count is now armed literally.

## Sequencing — READ BEFORE THE PC RUN

Batch 3 runs AFTER Batch 2 (337, 409, 6307, 75, 5091 splits) and
after the Horace package. Both have now landed. Batch 2 split
profile 75; the ruling sheet keeps the Schroeder items on the
post-split profile 75 ("Sarah Morgan keeps id 75"), so they remain
in scope here.

The PC audit ran 2026-11-29 and settled the open items:

- Counts are the post-Horace state above; the spec's count gates
  were re-armed to them (this re-arm).
- Both endpoint pairs confirmed with stored row ids: 510↔752 holds
  ONE row (27495); 75↔11873 holds TWO rows (28872, 28873). R = 3,
  and the relationships after-count is armed at 3945.
- No flag target carries a fact_quality_flags row yet (0 rows on
  all seven targets).

Still to do before the apply is sent: re-arm profile 75's fact-set
gate in the spec copy from that audit (its shipped gate predates
the Batch 2 split; facts 11687/12014 themselves must still be on
75 — if they are not, stop and report).

The harness mock documents the same state: post-Horace counts, 75
seeded from the shipped spec gate, three stored spouse rows
(1 + 2) matching the audit.

## What the package does

### Detach facts to the register (12 facts, 14 citations)

| fact | profile | what it is |
|---|---|---|
| 11747, 11748, 11749 | 416 Wesley Jackson | the FindAGrave #46502258 layer (b. 1842, d. 1915) |
| 11710 | 193 Concilor Thomas | a 1739 death on the man who died 1908 |
| 15966 | 286 Peregrine Cork | his daughter Hester's birth (duplicates her own fact 15955) |
| 11776, 12513 | 510 Leomond Morgan | his son Leomond Jr's 1929 death; a stray 1949 death |
| 15960 | 7 John Lopeman | unverified second birth (1865 vs 1872) |
| 11878 | 31 James McCarty | a 1917 death on a boy who died 1867 |
| 11687, 12014 | 75 Sarah Carter | the Burt Schroeder 'died on' marriage pair |
| 11770 | 503 Araminta Sisco | her son Edward Morgan's birth (see deviation note) |

### Move 1 fact

15967 (Death, 23 Aug 1904) from 286 to 576 Hester Annie Cork — her
own death, machine-attached to her father. Her profile is identified
and its citations quote the same munce-j1.htm text naming her as
Peregrine's daughter, so the move satisfies the prevention rule.

### Detach 1 citation

17623 from Burial fact 16836 on 503: FindAGrave memorial #14214198
is Harley Wymore's memorial, not Araminta Sisco's. Recorded in the
register's `detached_citations` (a section new in Batch 3). Fact
11770's own Wymore citation (15480) travels with the fact into the
register instead. Fact 16836 itself stays; its value_string still
names the memorial number (fenced, Section 4).

### Flag 7 facts (fact_quality_flags inserts)

- 11695, 11762 (119 Francis Lawrence Jackson) — `superseded`
  candidates; both rest only on memorial #259704597 boilerplate.
- 1119 (5971 Noah C. Harmon) — `superseded`; its sourced citation
  states 1882, matching the kept fact 1118.
- 1699, 1700 (2266 John B Hodge) — `superseded` candidates; the
  1842 probate deponent layered with an 1892–1972 man.
- 6098 (6787 Stephen Fleming) — `generic_unverified`; 6106 (1916)
  is the death of record.
- 15813 (410 Lydia Ann Wright) — `generic_unverified`; the 1860
  entry is a 10-year-old, this Lydia was born 1827.

Flagging is the ruled remedy for these lines (the ruling sheet's
"flag both as superseded candidates" / "flag as generic_unverified"):
the facts stay on their profiles, visibly marked, until the fenced
reviews settle them.

### One value correction, one person-row correction

- Fact 11723 (286): value_string cleared to NULL. It carried Hester
  Annie Cork's birth sentence on Peregrine's own Birth fact; his
  date/place stay.
- Profile 510: person-row death_info reset to "unknown" (Batch 1's
  7356 precedent). The row carried the detached 1929 death. His 1976
  death is attested only in mention text and is NOT entered as a fact.

### Detach relationships (endpoint-armed, count audit-settled)

- All stored `spouse` rows between 510 and 752 (Mary Jane Norwood
  Jackson): the marriage is Leomond Jr's, to Mary Jane Norwood.
- All stored `spouse` rows between 75 and 11873 (Burt Schroeder):
  from the same 'died on' parser sentence as facts 11687/12014.

The apply resolves the rows live and records them in full in the
register. The PC audit of 2026-11-29 resolved the stored rows:
510↔752 holds one row (27495) and 75↔11873 holds two rows (28872,
28873), so R = 3 and the relationships after-count is armed
literally at 3945 (3948 − 3). The mock carries the same three rows
(1 + 2).

### Notes

A marker-carrying note (`[Bulk batch3 package 2026-11-29]`) is
appended on 14 profiles: 416, 119, 193, 286, 576, 410, 510, 5971,
6787, 7, 31, 2266, 503, 75. Person rows are otherwise unchanged:
119 keeps its 1992 death pending the memorial read; 2266 keeps
1892/1972 pending the Section 4 review.

## Two judgment calls, documented

1. **416's facts go to the register, not to profile 409.** The
   ruling allows either ("to profile 409 or the register"). Their
   only citations are memorial #46502258 boilerplate quoting neither
   Wesley's life, so the prevention rule (no fact attaches unless a
   citation on it quotes text matching that profile's own life)
   sends them to the register. Reattaching to the rebuilt 409 is a
   later one-line package.
2. **503's fact 11770 goes to the register, not to Edward Morgan's
   profile.** The ruling sheet says "detach to her son Edward
   Morgan's profile", but no clean profile for Edward (1894–1976)
   exists: the only Edward Morgan profile, 315, is the 1739–1816
   man carrying the younger Edward's mentions — itself a conflation
   candidate. Attaching the birth fact there would deepen a
   conflation. The register entry preserves the fact in full so it
   reattaches when Edward's profile is created or 315 is split.
   Flagged here for Jequan's eye, since it departs from the ruling
   sheet's literal wording.

## Expected deltas (live, post-Horace re-arm 2026-11-29)

- persons 3831 → 3831 (0)
- facts 25967 → 25955 (−12 detached; the move is net 0)
- citations 35578 → 35563 (−14 with detached facts, −1 detached
  citation)
- relationships 3948 → 3945 (−3: R = 3, audit-resolved 2026-11-29 —
  one stored row for 510↔752 (27495), two for 75↔11873 (28872,
  28873))
- sources 2712 → 2712 (0); person_photos 3215 → 3215 (0)
- fact_quality_flags +7 rows (not one of the six gated tables)

## Fenced out (not armed; pending)

- **Facts 11742/11743 (409) and 11744/11745 (410)** — the 8 Jan 1939
  death layer, believed John A. Jackson's. Destination depends on
  Jequan's pending decision (create a John A. Jackson profile vs
  register). No such profile exists (only 18 'John Jackson'
  1864–1914 and 418 'John A. Jackson' 1816–1877). Fenced
  consistently in both the Section 2 line for 410 and Section 3;
  410's fact set still includes them and they are untouched.
- **The ~25 additional 'died on' marriage facts** beyond the ruled
  subset (combined audit found 50 rows in the class; ruled subset =
  135's 11700, done in Batch 1, plus 75's pair here). Burt
  Schroeder's remaining false spouse rows to other profiles ride
  with this follow-up ruling and are untouched.
- **All of Section 4** (separate reviews): 503's full split (nine
  spouse rows, the second Araminta layering, fact 16836's
  value_string and the person-row notes still naming memorial
  #14214198); 5971's Sr/Jr relationship layer; 2266's second-Hodge
  question; 31's facts 49–51 evidence layering.
- **Section 5 subsets** (later packages).
- **Adjacent issues noticed while arming, not ruled**: 576's Death
  fact 11791 ('1840') and her person-row death_info conflict with
  the moved 1904 death; profile 315's Edward Morgan conflation;
  119's Burial fact 16328 carries the 1992 date. Each needs its own
  ruling; recorded in the spec's `fenced_out` so they are not lost.

## Harness result

22/22 checks pass: mock counts exact at live totals; apply commits;
post counts exact (relationships 3945 at mock R = 3); all 12 facts
detached, 15967 on 576, citation 17623 gone with fact 16836 intact,
7 flags present, 11723 cleared, 510 reset, both pairs detached,
markers on all 14 profiles, register written (12 facts, 3
relationships, 1 citation); re-run reports ALREADY APPLIED with
counts stable; a tampered mock (citation 15457 removed) aborts with
the DB unchanged; shipped JSON byte-stable.
