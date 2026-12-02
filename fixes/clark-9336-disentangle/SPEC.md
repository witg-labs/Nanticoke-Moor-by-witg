# Clark 9336 disentangle package: SPEC

Built 2026-12-02 from the Clark 9336 row-level disentangle audit (Part 7 of the master audit run, branch chore/clark-9336-disentangle) and the Set 1 fact-level check, which killed the 9336/10421 merge. Jequan ruled 2026-12-01: 9336 James Clark and 10421 James H Clark are two distinct men (identity settled); the pair stays in the disentangle queue for 9336's tangled relationship rows. Jequan directed the row-level disentangle audit 2026-12-02 ("Do it"). This package runs AFTER the harmon-1039-cleanup package.

Baseline (gated): persons 3827, facts 25909, citations 35499, relationships 3922, sources 2714, person_photos 3209, person_obituaries 122, personas 23458, person_persona_links 23458.

Post state (gated): persons 3827, facts 25907, citations 35495, relationships 3915, all other counts unchanged.

Re-arm note (Agnes fixup cascade, 2026-12-02): baseline and post relationships were each lowered by 6 (3928 -> 3922 and 3921 -> 3915) because the Agnes disentangle package earlier in the run gained six additional relationship deletions in its 2026-12-02 fixup (the superseded GEDCOM child_of rows 2443-2453; see that package's SPEC). This package's operations do not change.

## Findings

Profiles 9336 James Clark (b. 22 Jan 1831, d. 1834) and 10421 James H Clark (b. 22 Jan 1831, d. 1907) are two distinct men. Both carry the identical contaminated Marriage fact "married Cassius MOSLEY on 23 September, 1900" (WikiTree Clark-93419 template bleed; both profiles cite the same WikiTree ID), with reciprocal spouse rows to 11878 Cassius Mosley. Levin Clark 9350 (d. 1 Sep 1835) carries the same spouse rows. Profile 9336 is also stored as the child of his own wife: rel 31158 makes 9334 Lydia E Norwood the parent_of 9336 while rel 725 makes her his spouse.

Fingerprints (audit, facts-based; gate): 9336 = 75671e5cf833201e3307c264d362299da5eba152fa2a54bf349398340b49866c; 10421 = dcbd9ceaf5aa683899d2b5b00a80cdeb7fda36794e054d112a03bdb2ab34ceb5; 9334 = 84fbe93336e99fb47edb0b68f005d9ad4673e0ec90c02b844b8426df1ca676bc (9334's facts do not change in this package).

Row gates (exact relationship id sets touching each profile, gated before and after):
- 9336: 725, 730, 3443, 25297, 29436, 29437, 31158 -> after: 725, 730, 3443, 25297.
- 10421: 733, 734, 1473, 25295, 25296, 25299, 29506, 29507, 31161, 31163 -> after: 733, 734, 1473, 25295, 25296, 25299, 31161, 31163.
- 9334: 725, 731, 1434, 1435, 31158, 31159, 31305 -> after: 725, 731, 1434, 1435, 31159, 31305.
- 9350: 3435, 3437, 3439, 3441, 3443, 3445, 3447, 3615, 3616, 29438, 29439, 31738, 31739, 31740, 31741, 31798 -> after: the same set minus 29438, 29439.

## Operations (one transaction)

1. Delete relationship rows, each recorded in full in the register with its reason:
   - 31158 (9334 parent_of 9336): makes Lydia E Norwood the mother of her own husband; contradicts their spouse row 725.
   - 29436, 29437 (9336 <-> 11878 Cassius Mosley spouse pair): created from the contaminated 1900 marriage fact; 9336 died 1834.
   - 29506, 29507 (10421 <-> 11878 spouse pair): same contaminated fact.
   - 29438, 29439 (9350 <-> 11878 spouse pair): same contaminated fact; Levin Clark died 1835.
2. Detach to the register and delete the identical Cassius Mosley marriage facts: fact 12397 on 9336 (citations 16107, 32079) and fact 12451 on 10421 (citations 16161, 33772).
3. Append the disentangle note to 9336 and to 10421 (idempotent on the package marker). Nothing else on 9350 or 9334 changes.

After: 9336 has 3 facts {8710, 8711, 8712} and 4 relationship rows; 10421 has 5 facts {9715, 9716, 9717, 25987, 25988} and 8 relationship rows.

## Spotted follow-ups (register only, NOT in this package)

- 9350's rows 3615/3616 store Levin Clark as child_of 10334 William Russell Wyniaco Clark and 10335 Jane Clark, direction-flipped against his parent_of rows; needs its own ruling.
- 10421's duplicate-parent scaffolding rows 25295 (Boen Clark 11249) and 25296 (Ann Clark 11250) duplicate the Bowen Clark 9335 / Ann W. Johnson 10420 parentage; left for the duplicate-Lydia scaffolding review.
- 9336 still carries two father rows (730 to Bowen Clark 9335, 3443 to Levin Clark 9350); no ruling yet on which stands.
- Both profiles still cite WikiTree Clark-93419 and share the 22 Jan 1831 birth layer; identity is ruled distinct, the shared birth layer is a separate question.
- 11248 Sara Ann Thompson's spouse rows 29550/29551 to 2372 Sarah V. Durham carry garbled evidence text; outside this package's gates.
