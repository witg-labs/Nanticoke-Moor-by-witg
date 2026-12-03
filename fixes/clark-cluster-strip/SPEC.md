# Clark cluster strip package: SPEC

Built 2026-12-02 from the William Clark cluster audit (Part 6 of the master audit run, branch chore/clark-cluster-audit). This package runs AFTER the choir name-only creation package. Jequan ruled 2026-12-02: strip the shared 1855 birth layer and the generic "William Clark" Document Mention facts from all three cluster profiles to the register, leaving each profile its own death layer and its birth unknown. This is a strip, NOT a merge: no person row is deleted, no profile is merged into another, and no relationship row changes.

Finding: profiles 9352 William Aydelott Clark, 10336 William Vine Clark Jr, and 10337 William CLARKE Esq are three differently named men whose profiles all rest on a single WikiTree profile, Clark-93421, named in each profile's notes as the authority. All three carry the identical Birth fact "30 Nov 1855" (cited to the WikiTree assertion, source 1251, plus a template vital-registration citation, source 1271), and their three recorded deaths (1837 Knox Co IN; 1743 Sussex DE; 24 Apr 1705 Lewes Hundred) are mutually exclusive and all precede the shared birth. The Document Mention facts duplicated across the profiles (7 of 10 facts identical between 9352 and 10336; 4 shared with 10337) cite records naming a bare "William Clark" (a 1778 tax list, 1681-1688 rent rolls, a probate warrant, a Mitsawokett signer list, a Wright narrative, a Coker narrative). No fact on any of the three carries a citation naming the profile's distinctive full name other than the WikiTree assertion and boilerplate. The overlap is one shared layer pasted onto three men, not evidence about any one of them.

Baseline (gated, post choir name-only creation): persons 3844, facts 25922, citations 35510, relationships 3917, sources 2716, person_photos 3209, person_obituaries 122, personas 23475, person_persona_links 23475.

Post state (gated): persons 3844, facts 25904, citations 35489, relationships 3917, sources 2716, person_photos 3209, person_obituaries 122, personas 23475, person_persona_links 23475. Deltas: facts -18 (the shared Birth fact and the generic Document Mention facts on the three profiles, detached to the register and deleted); citations -21 (every citation on those 18 facts, recorded in full in the register). Nothing else changes count.

Fingerprints (gated pre-apply; facts + citations based, from the Part 6 audit, fetchall-safe pattern): 9352 = dc5acd681b9d29e87c7ccbf6194d2e540e9cd6b2c802d2af61028f72fe6a7801; 10336 = ba3d092ac73e1b7e6d36541333002d43e868415a5b5baf13d81a48668e5cb640; 10337 = cfeae0f76fdb0217b82c8267725f5eb4b6eaef04dbe84aafe0aa34c07f09ccca. None of the six 2026-12-02 packages and not the choir package touch these profiles, so the audit fingerprints are still live.

Person-row gates (exact pre-state): each profile's name as above; birth_info "30 Nov 1855" on all three; death_info 9352 "1837 Knox Co IN", 10336 "1743 Sussex, Delaware, USA", 10337 "24 April 1705 Lewes Hundred, Sussex, Delaware, USA".

Row gates (exact sets of relationship row ids touching each profile, gated pre- and post-apply): 9352: 3435. 10336: 3641, 3647. 10337: 3641.

## Operations (one transaction)

1. Detach 18 facts to the register and delete them with all their citations (21 citations). Each fact row and each citation row is recorded in full in the register, with the reason: shared cluster layer resting on the single WikiTree Clark-93421 assertion; the citations name records for a generic "William Clark", not the profile's distinctive man.
   - Birth facts: 12399 (9352, citations 16109, 32085), 12445 (10336, citations 16155, 33653), 12446 (10337, citations 16156, 33656).
   - Document Mention facts on 9352: 12848 (cit 11650), 14919 (13721), 15181 (13983), 15227 (14029), 15270 (14072), 15534 (14336).
   - Document Mention facts on 10336: 12850 (cit 11652), 14921 (13723), 15188 (13990), 15237 (14039), 15271 (14073), 15543 (14345).
   - Document Mention facts on 10337: 14922 (cit 13724), 15238 (14040), 15544 (14346).
2. Clear birth_info to empty on all three profiles. The old value ("30 Nov 1855") and the full pre-state person row are recorded in the register for each. death_info, names, and every other person-row field are unchanged (gated before and after).
3. Append a note to each profile (idempotent on the marker "[Clark cluster strip package 2026-12-02"): the shared 30 Nov 1855 birth and the generic William Clark mentions were removed to the register per the 2026-12-02 ruling because all three profiles rest on the single WikiTree Clark-93421 assertion and no citation names this profile's distinctive full name; birth is unknown; the death layer shown is the profile's own as recorded. The existing WikiTree note text stays, now framed by this note.

## Explicitly NOT touched

- The Name, Death, and Marriage facts on each profile stay, with their citations exact (gated post-apply): 9352 keeps 8716 {8710}, 8718 {8712, 32086}, 25223 {32087}; 10336 keeps 9635 {9629}, 9637 {9631, 33654}, 25940 {33655}; 10337 keeps 9638 {9632}, 9640 {9634, 33657}, 25941 {33658}.
- All relationship rows stay: 3435 (9352 child_of 9350 Levin Clark), 3641 (10336 child_of 10337), 3647 (10334 child_of 10336). The cluster's stored family shape is a separate question from the shared evidence layer this package strips.
- All photos and person_photos rows stay (all six rows gated before and after). See spotted follow-up 1.
- All persona links stay (counts gated: 10 on 9352, 10 on 10336, 7 on 10337). The detached facts' personas are part of the persona layer's own record and are not re-pointed or deleted by this package.
- Profile 10336's maiden_name "Clark" stays. See spotted follow-up 2.

## Spotted follow-ups (recorded in the register; no action in this package)

1. Photos 776 and 1918 are attached to all three cluster profiles. Photo 776 is primary on 9352 (person_photos row 204985), on 10336 (row 207675), and on 10337 (row 205662); photo 1918 is attached to all three as well (rows 205896, 206624, 207633). One photograph cannot depict three different men. Attachments left unchanged pending identification.
2. Profile 10336 carries maiden_name "Clark", a name-parser artifact (his own surname in the maiden-name field). Left unchanged.

## After state (gated)

- 9352: 3 facts {8716 Name, 8718 Death, 25223 Marriage}; birth_info empty; death_info "1837 Knox Co IN"; relationship rows {3435}; strip note present.
- 10336: 3 facts {9635 Name, 9637 Death, 25940 Marriage}; birth_info empty; death_info "1743 Sussex, Delaware, USA"; relationship rows {3641, 3647}; strip note present.
- 10337: 3 facts {9638 Name, 9640 Death, 25941 Marriage}; birth_info empty; death_info "24 April 1705 Lewes Hundred, Sussex, Delaware, USA"; relationship rows {3641}; strip note present.
- The 18 detached facts and their 21 citations are absent from the DB and present in full in the register (clark_cluster_strip_register.json, written by the apply).
