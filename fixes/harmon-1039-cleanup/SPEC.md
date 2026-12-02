# Harmon 1039 cleanup package: SPEC

Built 2026-12-02 from the 1039 conflation review audit (Part 5 of the master audit run, branch chore/harmon-1039-review). This package runs AFTER the agnes-disentangle package; its baseline is the post-Agnes state.

Baseline (gated): persons 3827, facts 25921, citations 35512, relationships 3924, sources 2714, person_photos 3209, person_obituaries 122, personas 23458, person_persona_links 23458.

Post state (gated): persons 3827, facts 25909, citations 35499, relationships 3922, all other counts unchanged.

Re-arm note (Agnes fixup cascade, 2026-12-02): baseline and post relationships were each lowered by 6 (3930 -> 3924 and 3928 -> 3922) because the Agnes disentangle package ahead of this one in the run gained six additional relationship deletions in its 2026-12-02 fixup (the superseded GEDCOM child_of rows 2443-2453; see that package's SPEC). This package's operations do not change.

Fingerprints (gated, from the audit): 1039 = d1c08ffe3faa3cd713d6e000f1082d3ea4bb1a307704236b1523c2bcfecd768c; 9667 = 4510b7fd4fa19b28c5fdd1873d14088ebe168f9976ee3d5d0b494d90c7931875.

## Findings

(a) Profile 9667 John Wesley Harmon Sr (b. 29 Jun 1857, d. 13 Jul 1890) carries a marriage to Lillie White 11872 dated 1918, 28 years after his death: Marriage fact 12419 (citations 16129, 32584) and the reciprocal spouse rows 29468 (9667 -> 11872) and 29469 (11872 -> 9667). The 1918 marriage belongs to a later John Harmon, not to this man.

(b) The same five generic "John Harmon" Document Mention texts are cross-attached to both 9667 and profile 1039 John Wesley Harmon. On 9667 they are facts 12735 (cit 11537), 13584 (cit 12386), 15183 (cit 13985), 15442 (cit 14244), 15537 (cit 14339). They name a bare John Harmon and are name-matches only; they stay on 1039 (whose own review note records that status) and come off 9667, whose identity is otherwise fully documented by his own fact set.

(c) Profile 1039 (b. 1820, d. 20 Jun 1939, both resting on the single FindAGrave memorial assertion #197220951) carries five exact duplicate Document Mention facts and one exact duplicate Birth fact: 11849 (duplicate of 11847, cit 15559), 12720 (of 12719, cit 11522), 13579 (of 13578, cit 12381), 15157 (of 15156, cit 13959), 15432 (of 15431, cit 14234), 15518 (of 15517, cit 14320).

## Operations (one transaction)

1. Delete relationship rows 29468 and 29469 (the 9667 <-> 11872 spouse pair), each recorded in full in the register.
2. Detach to the register and delete on 9667, with all citations: facts 12419, 12735, 13584, 15183, 15442, 15537 (citations 16129, 32584, 11537, 12386, 13985, 14244, 14339).
3. Detach to the register and delete on 1039, with all citations: facts 11849, 12720, 13579, 15157, 15432, 15518 (citations 15559, 11522, 12381, 13959, 14234, 14320).
4. Append the package notes to 9667 and 1039 (idempotent on the marker "[Harmon 1039 cleanup package 2026-12-02").

## Gates

- Baseline counts exactly as above; per-profile fingerprints exactly as above.
- 9667's relationship rows before are exactly {1027, 1028, 29468, 29469}; the deleted pair's endpoints are exactly {9667, 11872}.
- 1039's only relationship rows are the cross_dataset_match rows 208 and 209. They are NOT touched: the apply records them in full before the transaction and verifies them byte-identical after.
- Each deleted fact exists and belongs to its profile; the citation set carried by the deleted facts equals the spec's citation list exactly.
- After: 9667 has exactly facts {9012, 9013, 9014, 25448} and relationship rows {1027, 1028}; 1039 has exactly 13 facts {1229, 1230, 1231, 1235, 11847, 12719, 13578, 15156, 15431, 15517, 17332, 17333, 17334} and rows {208, 209}; post counts exactly as above; both notes carry the package marker.
- Idempotent: a second run against the post state prints ALREADY APPLIED and changes nothing.
