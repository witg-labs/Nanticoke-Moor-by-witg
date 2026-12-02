# Agnes disentangle package: SPEC

Built 2026-12-02 from the Agnes disentangle audit (Part 3 of the master audit run, branch chore/agnes-disentangle-audit). This package runs AFTER the sockum-disentangle package. Jequan ruled: build the disentangle audit for the Agnes pair (9964 / 11663). This is a disentangle, not a merge: no person row is deleted.

Finding: profile 11663 Agnes Jackson layers two women. Its 1772 layer (birth 18 Feb 1772; the 27 Nov 1788 marriage to Edward I Harmon 10546, spouse row 26698; child row 32230 for Robert Emanuel Harmon 9982) belongs to the earlier Agnes and stays. Its 1940/1950 census layer (wife of Samuel Jackson 10725, mother of his children) belongs to profile 9964 Agnes Beatrice Wright (b. 14 Sep 1913, d. 23 Aug 2000), who is Samuel's wife in the GEDCOM layer (spouse rows 2439 and 31495) and already carries the GEDCOM parent rows for the same children. Profile 11663's own notes (Harmon lineage package 2026-11-28) already concede the layering and the need for a split review.

Baseline (gated, post-sockum-disentangle): persons 3827, facts 25921, citations 35515, relationships 3933, sources 2714, person_photos 3209, person_obituaries 122, personas 23458, person_persona_links 23458.

Post state (gated): persons 3827, facts 25921, citations 35512, relationships 3930, all other counts unchanged. Deltas: citations -3 (36950, 36951, 33133 detached to the register and deleted), relationships -3 (28830, 28831, 28833 recorded in full in the register and deleted). Facts are unchanged in count: two facts move from 11663 to 9964.

Fingerprints (gated pre-apply; facts + citations based, so unaffected by the relationship changes): 9964 = 2ed567259d5d8af6814b2045dcc903cfbb908deb4acbbe86d23469d9de968c4a; 11663 = 026f66d95522d61554d85aaf778f813283aeec70db72b73c62a290ab5be858dc; 10725 = 6b73cbd789d6eb9e855e64a9135015fc96932be416fde2577002bd52ff9c0d39 (10725's facts do not change; his fingerprint is re-gated after the apply as an untouched check).

Row gates (exact sets of relationship row ids touching each profile, gated pre-apply): 11663: 26698, 28830, 28831, 28833, 28837, 28838, 28839, 28840, 28841, 28842, 32230 (11 rows). 9964: 2439, 2443, 2445, 2447, 2449, 2451, 2453, 4418, 31495, 31502, 31503, 31504, 31505, 31506, 31507, 31938, 32199, 32251 (18 rows).

## Operations (one transaction)

1. Facts 16087 (1940 census) and 16107 (1950 census) move from 11663 to 9964. Before the move, citations 36950 (source 1275, 1790 census template text) and 36951 (source 1280, 1840 census template text) are detached from fact 16087 to the register and deleted: they are wrong-era template texts riding on a 1940 fact. Fact 16087 keeps citation 14897 (source 861, the genuine 1940 census citation); fact 16107 keeps citation 14917 (source 862, 1950 census).
2. Citation 33133 (source 862, a 1950 census text) is detached from fact 25705 on 9964 to the register and deleted. Fact 25705 is dated 1920 and keeps citation 33132 (source 859, 1920 census). Mirror-image flaw to operation 1.
3. Relationship rows 28837, 28838, 28839, 28840, 28841, 28842 are re-pointed from person_b_id 11663 to 9964. These are the census_confirmed child_of rows for Betty Bernice Jackson 9965, Robert Winston Jackson 10727, Samuel Benson Jackson Jr 9374, George Bendell Jackson 10728, Blenda A. Jackson 10729, and Bruce L. Jackson 10730, the children whose GEDCOM parent rows already point at 9964.
4. Relationship rows deleted (each recorded in full in the register):
   - 28830 (10725 Samuel Jackson, spouse, 11663, census_confirmed): duplicate in substance of rows 2439 and 31495, which already link Samuel to his wife 9964.
   - 28831 (439 William Jackson, child_of, 11663, 1940 census): part of the known-bad 1940 attachments on Samuel's household; the boy on profile 439 is not an identified son of this couple, and 439's parentage is a parked question that this package does not touch.
   - 28833 (9564 Robert Jackson, child_of, 11663, 1940 census): same; 9564 is an unidentified child row from the same 1940 household attachment.
5. Person-row fix on 9964: maiden_name "" -> "Wright", married_last_name "Wright" -> "Jackson". Wright is her birth name and Jackson her married name; the fields are swapped on the live profile. Gated on the exact pre-values.
6. Notes appended (idempotent on the marker "[Agnes disentangle package 2026-12-02"): on 9964, recording that the 1940/1950 census facts and the census mother rows were moved here from 11663; on 11663, recording that the census layer moved to 9964, that this profile keeps the 1772 layer and the 1788 marriage to Edward I Harmon 10546, and that photo 157 remains on this profile flagged as unverified (which Agnes it depicts is not settled).

## Explicitly NOT touched

- Photo 157 and its person_photos row 207413 stay on 11663, unchanged (gated before and after). Which Agnes the photo depicts is unverified; the note on 11663 flags it.
- Profile 10725 Samuel Jackson: no fact, citation, or relationship change beyond the deletion of row 28830, which touches him as an endpoint. His fingerprint is gated before and after.
- Rows 26698 (11663 spouse 10546) and 32230 (9982 child_of 11663) stay on 11663: they belong to the 1772 layer.
- No persona or persona link is re-pointed: the two profiles' persona sets are fully disjoint, and the census-layer personas stay where the backfill put them. Persona counts are gated unchanged.

## After state (gated)

- 9964: 8 facts {9322, 9323, 9324, 25705, 25706, 25707, 16087, 16107}; 24 relationship rows (her 18 plus the 6 re-pointed census child rows); maiden_name "Wright", married_last_name "Jackson"; disentangle note present.
- 11663: 4 facts {11418, 12511, 15472, 27729}; exactly 2 relationship rows {26698, 32230}; disentangle note present; photo row 207413 unchanged.
- Fact 16087 carries exactly citation {14897}; fact 16107 exactly {14917}; fact 25705 exactly {33132}. Citations 36950, 36951, 33133 are absent from the DB and present in full in the register.
