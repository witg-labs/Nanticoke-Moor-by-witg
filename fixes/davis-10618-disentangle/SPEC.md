# Davis 10618 disentangle package: SPEC

Built 2026-12-02 from the William Henry Davis cluster audit (branch chore/william-henry-davis-audit, fixes/william-henry-davis-audit/AUDIT_OUTPUT.txt). Ruling (Jequan, 2026-12-02): disentangle 10618's layers first, then the 4997/10618 pair gets re-presented. This is a disentangle and a split, not a merge: no person row is deleted, and the 4997/10618 probable-duplicate question is NOT settled by this package.

Finding: profile 10618 William H Davis (GEDCOM dataset, b. abt 1768, death unknown) carries his Name/Birth/Death layer three times over from repeated GEDCOM ingest, and the three triples are not identical in name form:

- Triple 1 (facts 8200, 8201, 8202): Name "William H. Davis", Birth abt 1768, Death unknown. This is the kept layer.
- Triple 2 (facts 8591, 8592, 8593): Name "William A Davis", Birth abt 1768, Death unknown. A distinct name form (middle initial A, no period) riding inside the H profile; nothing else on the profile is attributable to it.
- Triple 3 (facts 9984, 9985, 9986): Name "William H Davis", Birth abt 1768, Death unknown. An exact duplicate of triple 1's layer (same name form modulo the period, same dates, same source-622 GEDCOM citations plus the same source-1271 template citation on the Birth fact).

Alongside the triples, 10618 carries fact 26196 (Census, 1790) and fact 26197 (Marriage), seven relationship rows, two photo attachments, and five accepted persona links, all in William H name forms.

Baseline (gated, current live): persons 3844, facts 25904, citations 35489, relationships 3917, sources 2716, person_photos 3209, person_obituaries 122, personas 23475, person_persona_links 23475.

Post state (gated): persons 3845, facts 25901, citations 35485, relationships 3917, sources 2716, person_photos 3209, person_obituaries 122, personas 23476, person_persona_links 23476. Deltas: persons +1 (the split-out profile), facts -3 and citations -4 (the detached duplicate triple and its citations), personas +1 and links +1 (the new profile's persona), relationships unchanged.

Fingerprints (gated pre-apply; facts + citations based): 10618 = 8d66859eee8cde5acb90be7caec3c1716cda245ebcc2be63f3af08d43f30bd12; 4997 = b3a0940288166cabcbe1112cbda699468e7b0e8ded1f472295e354df39b695d6; 4867 = be75ae246a8e44911fe1341b2e9be0ea10f63d51c313da72cbd3b1b1195051fb; 5265 = eb9466552955e6f18aa6090b03c5d138d221a4107aee72b6b74978205c932216. Verification receipt: recomputing 10618's fingerprint from the audit's printed fact and citation values reproduces the armed value exactly, so the armed values were cross-checked mechanically against the audit output, not hand-copied on trust.

Row gates (exact sets, gated pre-apply and re-gated post-apply): relationship rows touching 10618 = {3768, 3923, 3957, 31856, 31857, 31858, 31859}; person_photos rows on 10618 = {204879 (photo 688, primary), 206203 (photo 690)}; persona links on 10618 = {20068, 20069, 20070, 20071, 20072}.

## Operations (one transaction)

1. Detach facts 9984 (Name), 9985 (Birth), 9986 (Death) with all their citations (9978; 9979 and 37702; 9980) to the register and delete them: triple 3 is an exact duplicate of the kept triple-1 layer from repeated GEDCOM ingest. Each fact and citation row is recorded in full in the register before deletion.
2. Create the split-out profile for the William A Davis layer, per the split conventions: persons.name "William A Davis" (no existing profile carries that name; the apply gates on the collision explicitly and aborts if one appears), first_name "William", middle_name "A", maiden_name "", married_last_name "Davis", suffix NULL, birth_info "abt 1768", death_info "unknown", evidence_level 1, dataset_source "davis_family_gedcom", source_page "Davis Family Tree.ged". Its notes begin "[Created by split package 2026-12-02 from profile 10618.]" and state that the layer was split out of 10618 (William H Davis) per the 2026-12-02 ruling because it carries a distinct name form, that no relationship or photo was attributed to it, and that whether William A Davis is a separate man or a mis-initialed rendering of William H Davis is unproven.
3. Move facts 8591 (Name), 8592 (Birth), 8593 (Death), with their citations (8585; 8586 and 37701; 8587), from 10618 to the new profile.
4. Create one persona for the new profile: source_id 622, name_as_recorded "William A Davis", citation_id = citation 8585 (the moved Name fact's citation, which stays attached to fact 8591 as it moves), recorded_text in the John A. Jackson creation package's pattern: a JSON string {"cluster_citation_ids": [8585, 8586, 8587, 37701], "evidence_text": the evidence_text of citation 8585 read verbatim from the DB at runtime (NULL in the audited live state), "name_from": "record"}, created_by "davis-10618-disentangle package 2026-12-02". Plus one accepted person_persona_links row (rationale recording that the persona was created with the profile from the split-out layer, decided_in "davis-10618-disentangle package 2026-12-02").
5. Append the disentangle note to 10618 (marker "10618 disentangle package 2026-12-02", idempotent): the duplicate third triple went to the register; the William A Davis triple was split to the new profile; what remains is the William H Davis layer (facts 8200, 8201, 8202, 26196, 26197); the 4997/10618 probable-duplicate question stays open pending a record.

## Explicitly NOT touched

- All seven relationship rows on 10618 stay, gated unchanged: 3768 (spouse Lillie Roma Wright 10136), 3923 (child_of Charles Morris Charlie Davis 10815), 3957 (Annie C Davis 10620 child_of 10618), 31856 (spouse Nancy J Carmean 11132), 31857 (parent_of George F. Davis 8891), 31858 (parent_of Sarah J Davis 8892), 31859 (parent_of Annie C Davis 10620). None of them is attributable to the A layer, and the new profile gets no relationship rows.
- Photos 688 (person_photos row 204879, primary) and 690 (row 206203) stay attached to 10618, gated unchanged. A separate photo ruling is pending; this package does not move, detach, or re-home any photo. (The same two photos are also attached to 8609, where Jequan ruled them the wrong William on 2026-12-02 with a detach queued in a separate package, and to 4867.)
- 10618's five persona links (20068-20072, all William H name forms) stay on 10618, gated unchanged.
- 10618's person row is otherwise unchanged, including maiden_name "Gusie" (see spotted follow-ups).
- Bystanders 4997, 4867, and 5265: no change of any kind; their fingerprints are gated before and after.

## After state (gated)

- 10618: 5 facts {8200, 8201, 8202, 26196, 26197}; exactly the same 7 relationship rows; both photo rows unchanged; disentangle note present.
- New profile (William A Davis): 3 facts {8591, 8592, 8593} with citation sets {8585}, {8586, 37701}, {8587}; zero relationship rows; one persona (source 622, citation 8585) with one accepted link.
- Facts 9984, 9985, 9986 and citations 9978, 9979, 37702, 9980 are absent from the DB and present in full in the register.

## Spotted follow-ups (recorded in the register, not acted on)

- Profile 10618 carries maiden_name "Gusie", an apparent name-field artifact on a male profile. Not changed by this package.
- Photos 688 and 690 on 10618 await the separate photo ruling (see above).
- 4997 (William Henry Davis) and 10618 (William H Davis) remain probable duplicates: shared children 8891 and 8892 and an identical Birth/Census/Death layer, with conflicting stored fathers (8613 for 4997, 10815 for 10618). Per the 2026-12-02 ruling, the pair is re-presented after this disentangle; no merge is made here.
