# Episode 9 Samuel Thompson Jr facts package — SPEC (armed 2026-11-29)

Adds the three facts the Episode 9 research (2026-11-28) proved
but profile 8169 does not yet carry as cited facts. The audit
(audit_ep9.py, run on the live DB 2026-11-29, cursor bug in the
first version fixed and re-run) armed every id below. Harness:
harness_ep9.py (the harness re-arms its spec copy from the mock
it builds — the shipped JSON keeps its live-armed ids as the
record of the real run).

Research basis: ~/workspace/genealogy-records/thompson-samuel-jr/
familysearch-pulls-2026-11-28.md and the funeral program
transcription in the same folder. Episode 9 is WordPress draft
2507.

## Adds to profile 8169 only (facts 25969 → 25972; 8169: 6 → 9)
- Census, 1940: enumerated in the household of his father Samuel
  Thompson (head, 44) and mother Martha Thompson (42), Sussex
  County, Delaware, ED 3-29, sheet 2B, household 45; Samuel age 9,
  with siblings Paul (19), Dale (17), George (14), Jack (8),
  Primrose (5), James (1). FamilySearch ark VRZ2-26G.
- Occupation: truck driver, per his obituary in the Delaware
  State News, 15 Apr 2006 (GenealogyBank, ark QKTW-P2FX).
- Burial: Millsboro, Delaware (town only). The fact states that
  no cemetery is named in any record found; it does not invent
  one. Same obituary.
New sources (2; sources 2710 → 2712): the 1940 census entry
(dataset "familysearch") and the Delaware State News obituary
(dataset "genealogybank"). The audit confirmed no Delaware State
News or GenealogyBank source exists yet. Citations 35584 → 35587.
Persons 3819, relationships 3943, and person_photos unchanged.

## Notes append (marker "[Ep9 Samuel facts package 2026-11-29]")
Records the open birth-date conflict on the profile itself: the
funeral program's 27 Sep 1930, Lewes (carried under Jequan's
obituary-override ruling, 2026-11-27) against the NUMIDENT's
7 Sep 1929, Millsboro and the superseded vital return's 22 Sep
1929, Newark (already quoted in citation 30159 on Birth fact
7607), with the Delaware Public Archives birth-record search
requested 2026-11-27 named as the pending decider.

## NOT in this package
- No birth date change: the 1929 vs 1930 conflict stays open
  pending the Delaware Public Archives reply.
- No marriage fact change (1959 is already on the profile, fact
  24345), no Martha maiden-name change (open research question).
- Nothing detached; no register file.

## Gates
Pre-state counts (persons 3819, facts 25969, citations 35584,
relationships 3943, sources 2710), 8169's exact person row (name
"Samuel Thompson Jr", source_page "Davis Family Tree.ged",
birth_info "27 Sep 1930 Lewes Del", death_info "11 Apr 2006
Lewes", notes " Funeral program (2006): 25 grandchildren, 27
great-grandchildren.", dataset_source "davis_family_gedcom",
evidence_level 3), its exact fact id set [7606, 7607, 7608,
16131, 24345, 28316], and the absence on 8169 of any Census fact
dated 1940, any Occupation fact, and any Burial fact.
Post-state: persons 3819, facts 25972, citations 35587,
relationships 3943, sources 2712, person_photos unchanged,
facts on 8169 = 9, plus read-backs of each new fact with its
citation and source, and the notes marker present exactly once.
Backup first, single transaction, rollback on any gate failure,
idempotent on the package marker in 8169's notes.
