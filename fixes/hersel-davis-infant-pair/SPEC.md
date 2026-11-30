# Hersel Davis merge package: SPEC

Branch `fix/hersel-davis-infant-pair`, folder `fixes/hersel-davis-infant-pair/`.
Built 2026-11-30 from the PC audit of the same day (branch head
`a76b3b9d6`; live counts persons 3831, facts 25950, citations
35559, relationships 3945, sources 2714, person_photos 3215).
Approved by Jequan Davis 2026-11-30 ("Yes, build the merge as
planned"), acting on his ruling of 2026-11-18 that Hersel Davis
(8158) and Hershel Davis (2646) are one person. This package
closes the last open contradiction profile on the accuracy board
(entry 1, 26 of 27: Hersel R. Davis 8158's duplicated infant fact
pair).

## The three layers the audit found

1. **The man**: Hersel R. Davis 8158, b. 3 Jun 1913 (ruled
   2026-11-27 from his 1947 Delaware marriage certificate, File
   No. 4339), d. 9 Aug 2005, husband of Myrtle Mosley, son of
   Morris Davis 12006 and Hester A. Morris Davis 11247.
2. **His duplicate**: profile 2646 "Hershel Davis" (Mitsawokett
   page DavisHesterMorris.htm), carrying b. 1926 / d. 1930. The
   page's own relationship text names him "Hershel (Hersel)", and
   his one real record, the 1920 census fact 16041, shows Hershel
   age 6 in Hester's household, which is the boy born 1913. The
   1926/1930 layer rests only on boilerplate vital-record
   citations (source 1270) and the page's null citations.
3. **An unattributed infant**: facts 3797/7592 (Birth 14 May
   1921) and 3798/7593 (Death 12 Mar 1922, aged 9 months) sit on
   8158 twice over. None of their ten citations quotes those
   dates: two quote the superseded "born 3 Jun 1915" text and two
   quote the adult's 2005 death registration. No record on file
   identifies the infant, so the prevention rule sends the facts
   to the register, not to any profile.

## What the package does

- Moves fact 16041 from 2646 to 8158, keeping citation 14851
  (1920 census dwelling record). Citation 20773 (1930 census
  boilerplate on a 1920 fact) detaches to the register.
- Detaches the four infant facts and their ten citations from
  8158 to the register.
- Retires profile 2646: its remaining facts (2165 Name, 2166
  Birth, 2167 Death, 18743 Marriage; six citations), its two
  parent links (rows 440 from Hester, 32173 from Morris; 8158
  already carries both parents), and its one photo link
  (person_photos 208156: photo 3415, a 1940 census document
  titled "Hershel David Household", a different surname) are
  recorded in the register. Any unified_photo_catalog row with
  primary_person_id 2646 is nulled and recorded. A pre-delete
  sweep asserts no table still references 2646, then the person
  row is deleted.
- Appends the merge note to 8158's notes, gated on the exact
  armed notes and the tail "not settled here.]" (the flag the
  2026-11-27 correction left open).
- Gates 8158's six relationship rows (2070, 3453, 3454, 32169,
  32170, 32194) byte-identical before and after. Nothing else on
  8158 changes: the 1913 birth, 1947 marriage, 2005 death,
  burial, spouse, children, and ten photos are untouched.

## Expected deltas

persons 3831 to 3830; facts 25950 to 25942 (8 deleted, 1 moved);
citations 35559 to 35542 (17 deleted); relationships 3945 to
3943; sources 2714 unchanged; person_photos 3215 to 3214.

## Safety

House standard: already-applied check before backup, timestamped
backup, runtime schema discovery, exact gates on every row moved
or deleted, single transaction, stop-on-surprise, idempotent
re-run, register written after commit, repo export re-run with
the aggregate check (2646 absent from the summary, 3830 persons).
Harness: `harness_hersel_davis.py` (never test_*.py) builds mocks
at live counts with the real constraints, re-arms relationship
and photo-link ids from the mock it built, runs the clean merge,
an idempotent re-run, and a tampered-notes abort.
