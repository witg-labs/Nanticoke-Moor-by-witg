# Carney-Miller family package — SPEC (armed 2026-11-28)

Builds the record-proven Enoch Miller and Phoebe Carney family into
the archive from the records pulled 2026-11-28 (research files:
~/workspace/genealogy-records/miller-enoch-phoebe/). The audit
(audit_carney.py, run on the live DB 2026-11-28) armed every id
below. Harness: 19/19 checks (harness_carney.py).

## Creates (7 new profiles; persons 3807 → 3814)
- Thomas Carney (d. 1857), of Little Creek Hundred. Will dated
  18 Dec 1856, proved 18 Sep 1857 (Kent Wills, film 007652924).
- Debrix Miller (died before 1845), of Duck Creek Hundred, split
  off profile 175. Named "Debrix Miller (died before 1845)"
  because persons.name is UNIQUE and 175 holds the plain name.
- Enoch D. Miller (abt 1821 – 14 Oct 1893).
- Phoebe A. Carney Miller (14 May 1823 – 14 Mar 1911).
- Delorix Miller (abt 1843), Thomas Miller (abt 1845),
  Ella Frances Miller (1867–1917): household children, evidence
  level 1, conflicts flagged in their notes.
New sources (7): the will, the 1846 heirs deed, Phoebe's Michigan
death record, her 1896 Richardson marriage index, Enoch's and
Ella's Find a Grave memorials, Ella's Michigan death record.
Sources 2701 → 2708.

## Links (24 new relationship rows; 3903 → 3927)
Spouse: Thomas ↔ Sarah Carney 2205; Enoch ↔ Phoebe.
Child_of: Phoebe → Thomas + 2205; Enoch → Debrix + Sarah Concilor
174; Gustavus 2204, Levi 2207, Cornelia Ann 2210, Sally 2211,
Eliza 2212 → Thomas + 2205 (the probate account's heir list);
Delorix, Thomas Jr, Elizabeth 6459 → Enoch + Phoebe (1850 census);
Ella → Enoch + Phoebe (1880 census).
Spouse row 45 (174 ↔ 175) is re-pointed to the new elder Debrix:
its own evidence text is about him.

## Edits to existing profiles
- 175: facts 14463 and 14560 (Orphans Court / Probate mentions of
  Sarah as the elder Debrix's widow) move to the new profile;
  12 → 10 facts; notes append explains the split.
- 6459: boilerplate facts 22646–22649 detached to the register;
  real Birth (abt 1849) and 1850 Census facts added; 6 → 4 facts;
  birth_info set to "abt 1849".
- 2208: notes append only (the account and Concilor texts on his
  facts describe the elder Enoch; his own 1924–1954 life stands).
- 2204, 2205, 2207, 2211, 2212, 174: notes appends recording the
  identification and its flags (Levi absent from the will and his
  1839 death against the account; Sally = the will's Sarah,
  probable; Eliza 2212 layers an 1860 cook and an 1888–1893 child,
  split review queued; Sarah Concilor's own dates conflict with
  the Concilor record's description of her).
- 2270 (Thos Carney, an inquest mention) is NOT Thomas. Untouched.

## Photo 1527
person_photos rows 206533 (on 1693) and 207360 (on 2208) deleted;
new rows attach the portrait to the new Enoch and Phoebe profiles
as primary for both; both catalog tables' primary_person_id
re-pointed to the new Phoebe. person_photos count unchanged (3220).

## Gates
Pre-state counts (persons 3807, relationships 3903, sources 2701,
person_photos 3220), a name-collision check on all seven new names,
armed gates on every detached/moved fact, spouse row 45, and both
photo rows. Post-state: persons 3814, facts 25961, relationships
3927, sources 2708, person_photos 3220, facts 175 = 10, 6459 = 4.
Backup first, single transaction, rollback on any gate failure,
idempotent on the package marker in the new profiles' notes.
