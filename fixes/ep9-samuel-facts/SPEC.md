# Episode 9 Samuel Thompson Jr facts package — SPEC (pending audit)

Built 2026-11-28. Episode 9 (WordPress draft 2507) states three
facts from the 2026-11-28 research that profile 8169 does not yet
carry as cited facts. This package adds them, nothing else.

Research basis: ~/workspace/genealogy-records/thompson-samuel-jr/
familysearch-pulls-2026-11-28.md and the funeral program
transcription in the same folder.

## Planned additions to profile 8169 (Samuel Thompson Jr)
1. Census fact, 1940: enumerated 4 Apr 1940, Representative
   District 6, Sussex County, Delaware (ED 3-29, sheet 2B,
   household 45), age 9, in the household of his father Samuel
   Thompson (44, mill laborer) and mother Martha (42), with
   siblings Paul, Dale, George, Jack, Primrose, and James; same
   house in 1935. Ark VRZ2-26G.
2. Occupation fact: truck driver, per his obituary in the
   Delaware State News, 15 Apr 2006 (GenealogyBank, ark
   QKTW-P2FX).
3. Burial fact: burial at Millsboro (town only; no cemetery
   named), per the same obituary. The fact must say the cemetery
   is not named; it must not invent one.

New sources as needed (1940 census source if no matching one
exists; a Delaware State News / GenealogyBank obituary source).
Datasets copied from live sibling sources by the apply script.

## NOT in this package
- No birth date change: the 1929 (NUMIDENT) vs 1930 (program +
  SSDI) conflict stays open pending the Delaware Public Archives
  reply. The NUMIDENT conflict is already described in the
  research files; if the audit shows the profile carries no note
  of it, the package adds a notes append recording both dates and
  their sources, marked as an open conflict.
- No marriage fact change (1959 already on the profile), no
  Martha maiden-name change (open research question).

## Gates and rules
Audit first (audit_ep9.py, read-only). Apply script arms expected
ids from the audit, backs up first, single transaction, idempotent
on its markers. Harness file is harness_ep9.py (never test_*.py).
