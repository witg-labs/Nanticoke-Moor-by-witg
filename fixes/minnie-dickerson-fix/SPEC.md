# minnie-dickerson-fix — SPEC

Package: `minnie-dickerson-fix` (2026-12-03). Subject: Minnie Dickerson, profile 9071.
Arming audit: `fixes/conaway-minnie-audit/AUDIT_OUTPUT.txt` (branch `chore/conaway-minnie-audit`).
Apply: `apply_minnie_dickerson_fix.py`, armed by `minnie_dickerson_fix.json`; harness: `harness_minnie_dickerson_fix.py`.

## Problem

Profile 9071 read born "abt 1784". That date rests on citation 31756, a generated
boilerplate text claiming an "official vital return" for a 1784 birth. Delaware birth
registration begins in 1861; no such return exists. The same profile carried a census
fact dated 1790 (fact 25087), decades before her actual birth, supported only by two
more generated boilerplate citations, one of which cites an 1850 schedule against a
1790-dated fact. The 1790 census in any case named only heads of household.

The corrective evidence is the 1880 United States census, Broad Creek Hundred, Sussex
County, Delaware (image read in the Thompson/Dickerson research waves): Minnie
Dickerson, age 54, wife in the household of Richard Dickerson (8606), age 60, with
children Charles 20, John 18, Rachel 16, Mary 14, Jane 10, William 7, George 5 — the
same household the Thompson 8382 disentangle package (PR #91) cited for profile 8382's
1880 census fact. Age 54 in 1880 gives a birth about 1826.

## Operations

1. Person 9071: `birth_info` "abt 1784" → "abt 1826"; a correction note naming the
   package, the false basis, and the 1880 census basis is appended to `notes`
   (idempotent on its marker).
2. Fact 8511 (Birth): `date_string` → "abt 1826". Citation 31756 is marked
   SUPERSEDED in place (marker appended to its evidence text, idempotent). A new
   citation from source 856 (1880 United States Federal Census) is added to fact 8511,
   quoting the household and Minnie's age of 54.
3. A new Census fact (1880, Broad Creek Hundred, Sussex County, Delaware,
   "Enumerated as wife in the household of Richard Dickerson") is created on 9071 with
   one citation from source 856 carrying the same evidence text.
4. Fact 25087 (the 1790 census fact) and its citations 31758 and 31759 are detached:
   deleted from the database and recorded in full, with the reason, in the register.
5. Fact 25088 (Marriage, dateless) gains a `fact_quality_flags` row:
   flag `generic_unverified`, note recording that the fact rests on a generated
   boilerplate citation (source 1270, whose title names Delaware County) while the
   marriage itself is corroborated by the 1880 census household and no marriage record
   has been read. If a flag row for fact 25088 already exists, the apply stops and
   reports instead of writing.
6. Untouched and gated: facts 8510 (Name) and 8512 (Death), all 14 relationship rows
   touching 9071, and her five accepted persona links (17269–17273).

## Gates

- Baseline counts must equal the armed live baseline (persons 3845, facts 25907,
  citations 35490, relationships 3913, sources 2719, person_photos 3209,
  person_obituaries 122, personas 23476, person_persona_links 23476).
- Fingerprint of 9071 (pre-state) must equal the audit value
  `92c4f8d53cad58f0917a1152729b670b10b008b0288574811de5cf6861be0fd3`; fingerprints of
  bystanders 8606 (Richard Dickerson) and 8382 (Mary Elizabeth Dickerson) must equal
  their audit values before and after the write.
- Exact person-row gates on 9071, 8606, and 8382; exact relationship-id set and
  persona-link set on 9071; exact guard fields and citation sets on facts 8511 and
  25087.
- The package is net-zero on every counted table: the post-state counts equal the
  baseline exactly. `fact_quality_flags` (not a counted table) grows by exactly one
  row, which the apply reports.
- Backup first, single transaction, stop-on-surprise, idempotent re-run
  (a second run reports ALREADY APPLIED and writes nothing).

## Follow-ups recorded in the register

- Minnie Dickerson's maiden name is on no record read so far; `maiden_name` stays empty.
- No marriage record for Richard and Minnie Dickerson has been read; fact 25088 is
  flagged, not detached, because the 1880 household corroborates the marriage.
- Spotted in the arming audit, untouched here: Annie E. Dickerson (10327) carries no
  `child_of` row to 9071, unlike her six siblings and 8382.
