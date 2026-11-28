# Carney / Miller family package — SPEC (provisional, pending audit)

Built 2026-11-28 at Jequan's direction ("can we create, update
profiles"). The family of Enoch D. Miller and Phoebe A. Carney was
researched 2026-11-28 (pulls filed under
~/workspace/genealogy-records/miller-enoch-phoebe/). Until now the
archive held no profile for either of them; their portrait (photo
1527) sits on two wrong profiles, and their daughter Elizabeth
(6459) is an unconnected shell.

## Record basis (all read from images or indexes, filed)
- Will of Thomas Carney, Little Creek Hundred, Kent County, dated
  18 Dec 1856, proved 18 Sep 1857 (Kent Wills 1849-1860, images
  214-215): names wife Sarah and ten children: Rebecca, Phebe
  ("Phepe"), Veen [uncertain], Gustavus, Thomas, Morris, Cornelia,
  Ann, Sarah, Elijah. Morris gets the favourite gun; Sarah and
  Gustavus executors; Sarah renounced, Gustavus served.
- Deed, 13 Jul 1846 (Kent Deeds 1845-1846, images 284-285): the
  heirs of Debrix Miller of Duck Creek Hundred (widow Sarah) sell
  the Comegys share: Rachel (m. Benjamin Comegys/Greenage), Josiah,
  Elijah, Enoch "and Phebe his wife", Robert; Maria deceased (m.
  Benjamin Hughes). Enoch is Debrix's son; Phebe is his wife.
- Thomas Carney probate account (already cited on profile 2208,
  citation 1611, source 658): "Sarah Carney the Widow 1/3, Rebecca
  now the Widow of Myers Miller, Levi Carney, Phoebe the wife of
  Enoch Miller, Gustavus Carney this accountant, Thomas Carney,
  Morris Carney, Cornelia Ann..." each 1/9 of 2/3.
- 1850 census, Duck Creek Hundred, Kent (image saved): Enoch
  Miller 29, Phebe 26, Delorix 7, Thomas 5, Elizabeth 1; Mulatto.
- 1880 census, Bloomer Township, Montcalm, Michigan: Enoch 60,
  Phebe 57, daughter Ella F. 15; White.
- Phoebe's death record (as Pheobe Richardson): d. 14 Mar 1911
  Edmore, Michigan, age 87y 10m, b. Delaware, father Thomas
  Carrey. She remarried John H Richardson 16 Jun 1896 (index names
  her father Thomas Kerney, mother Sarah Hughs; her birth given
  1834 there, conflicting with 1823; flagged, not resolved).
- Enoch d. 14 Oct 1893, Carson City Cemetery (Find a Grave).
- Ella (as Ella Meacham) d. 25 Feb 1917, Ionia County; in the
  parents' 1880 household; Find a Grave b. 6 May 1867.
- Mitsawokett page MillerEnoch&PhoebeCarney.htm (source 445):
  Phoebe b. 14 May 1823 Kent County to Thomas Carney and Sarah
  Hughes Carney; photo 1527 credit: Mitsawokett research
  collection, photos by Ila Miller.

## Planned changes (final shape set by the audit)
NEW profiles (names must not collide with persons.name UNIQUE):
Thomas Carney; his wife Sarah (maiden Hughes per the 1896
marriage index, flagged); Debrix Miller; his widow Sarah Miller;
Enoch D. Miller (abt 1821 - 14 Oct 1893); Phoebe A. Carney Miller
(14 May 1823 - 14 Mar 1911); children Delorix Miller (abt 1843),
Thomas Miller (abt 1845), Ella Frances Miller (1867-1917).
BEFORE creating any Carney, the audit must rule on the existing
probate cluster (2204 Gustavus, 2205 Sarah, 2207 Levi, 2210
Cornelia Ann, 2211 Sally, 2212 Eliza, 2270 Thos): if a cluster
profile IS one of the will's people, link and build on it instead
of duplicating.

EDITS:
- 6459 Elizabeth Miller Parrish: detach boilerplate facts 22646,
  22647, 22648, 22649 to the register; add Birth (abt 1849,
  Delaware, from the 1850 census) and Census 1850 facts; child_of
  rows to the new Enoch and Phoebe profiles.
- 2208 Enoch Miller (the 1924-1954 man): move the two historical
  items to the new Enoch profile (citation 1611's evidence on a
  new Name fact; fact 12958 Document Mention); detach photo 1527.
  His modern vitals stay untouched.
- 1693 Phoebe Carney (1850-1892, a different woman): detach photo
  1527 only.
- Photo 1527: attach to the new Enoch and Phoebe profiles
  (primary for both), subject names unchanged.
- Spouse rows: Thomas-Sarah Carney; Debrix-Sarah Miller;
  Enoch-Phoebe. Child_of rows: Phoebe to Thomas + Sarah;
  Enoch to Debrix + Sarah; Delorix, Thomas, Elizabeth (6459),
  Ella to Enoch + Phoebe. Phoebe's second marriage (Richardson,
  1896) is a Marriage fact with citation, no profile, no row.
- Delorix: the Civil War soldier identification stays a flagged
  note, NOT asserted (name/age/township agree; no record names
  his parents).

## Gates and rules
Audit first (audit_carney.py, read-only). The apply script arms
every expected row id from the audit, aborts on any mismatch,
backs up first, single transaction, idempotent on its markers.
Harness file is harness_carney.py (never test_*.py). Expected
counts are derived from the audited pre-state, written here after
the audit returns.
