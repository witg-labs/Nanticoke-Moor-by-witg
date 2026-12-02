# John A. Jackson creation package: SPEC

Built 2026-12-02 from the John A. Jackson creation audit (Part 2 of the master audit run, branch chore/john-a-jackson-audit). Ruling (Jequan, 2026-12-02): create a profile for John A. Jackson, the jacksnja.htm man (b. 2 Apr 1869, d. 8 Jan 1939), son of Robert B. Jackson (409) and Lydia Ann Wright (410). This package runs AFTER the clark-9336-disentangle package; its baseline is the post-disentangle state.

Baseline (gated): persons 3827, facts 25907, citations 35495, relationships 3915, sources 2714, person_photos 3209, person_obituaries 122, personas 23458, person_persona_links 23458.

Post state (gated): persons 3828, facts 25906, citations 35494, relationships 3917, sources 2714, person_photos 3209, person_obituaries 122, personas 23459, person_persona_links 23459.

Re-arm note (Agnes fixup cascade, 2026-12-02): baseline and post relationships were each lowered by 6 (3921 -> 3915 and 3923 -> 3917) because the Agnes disentangle package earlier in the run gained six additional relationship deletions in its 2026-12-02 fixup (the superseded GEDCOM child_of rows 2443-2453; see that package's SPEC). This package's operations do not change.

Fingerprints (gated): 409 = fbf09a698d7fbf75efb1677db370070574b98c27e06cfdee7c50c8e21c41d0a6; 410 = 494633a69d8aa1a28a7f17ec06471b4f99bb516d67312927f56fdc7ff334082d.

## NAME COLLISION BLOCKER — RESOLVED (2026-12-02)

Profile 418 already holds the exact name "John A. Jackson" (b. 1816, d. 23 Oct 1877, source_page jacksnr2.htm; verified on the live profile export 2026-12-02). The live persons table enforces UNIQUE on persons.name (the constraint every prior package harness in this workspace mirrors: hersel-davis-infant-pair, bulk-batch1, william-jackson-obituary). A second person row named exactly "John A. Jackson" therefore cannot be inserted while 418 holds the name.

The apply gates on this explicitly, before any mutation: if any existing person row carries the new profile's exact name, it aborts with a "name collision" message and changes nothing.

RESOLVED (2026-12-02): the new profile is armed under the archive's disambiguation convention: persons.name = "John A. Jackson (1869-1939)". Split/creation packages disambiguate a new profile's display name with its life years when the plain name is taken, e.g. "Robert B. Jackson (1883-1886)" (Bulk Batch 2), "David W. Wright (1846-1913)" (Wright-line package), and "Donald Marvin Durham (1914-1987)". Only persons.name carries the suffix: the Name fact value and the persona's name_as_recorded stay "John A. Jackson", and birth_info, death_info, and notes are unaffected, because only persons.name is unique-constrained. The exists gate asserts both that no existing person carries the disambiguated name and that no person named "John A. Jackson" has birth_info containing "1869" (profile 418's birth_info is "1816", so it does not trip the gate). The harness validates the full mechanics against the shipped (disambiguated) name, and keeps a negative test that arming the bare name "John A. Jackson" aborts at the collision gate with zero writes. Profile 418 itself is a separate problem (its own citations describe the 1869-1939 man while its person row reads 1816-1877; it carries a standing AMBIGUOUS_MATCH audit flag) and is NOT touched here.

## What the package does (one transaction)

1. Source-text gate: citation 658 (on fact 658 of profile 409, source 67, jacksnja.htm) must exist with non-empty evidence_text containing "John A. Jackson" and "2 April, 1869". The apply copies that text verbatim from the live DB at runtime and uses the copy for every new citation and the persona's recorded_text. The text is never hand-typed into the spec (the audit output truncates it, so the full text exists only in the DB).
2. Detach to the register and delete the four fenced Death facts: 11742 (citation 15452) and 11743 (citation 15453) on 409; 11744 (citation 15454) and 11745 (citation 15455) on 410. Each fact and citation row is recorded in full in the register before deletion. These facts are NOT moved onto the new profile: their only citations are FindAGrave memorial assertions naming Robert (source 982) and Lydia (source 983), so they fail the prevention rule for John's profile. The 8 Jan 1939 date reaches John's profile through the source-67 evidence instead.
3. Create the person: name "John A. Jackson (1869-1939)" (see resolved blocker above), first_name "John", middle_name "A.", maiden_name "", married_last_name "Jackson", suffix NULL, birth_info "2 April 1869 Sussex County, Delaware", death_info "8 January 1939", dataset_source "lynncjackson", source_page "jacksnja.htm", evidence_level 1, notes "[Created by john-a-jackson-creation package 2026-12-02. Son of Robert B. Jackson (409) and Lydia Ann Wright (410) per jacksnja.htm (source 67). Compiled-source level; no primary record has been read for this man yet.]". The new person_id is captured into the register.
4. Create three facts on the new profile, each with ONE new citation to source 67 carrying the verbatim copied text: Name (value "John A. Jackson"), Birth (date "2 April 1869", place "Sussex County, Delaware"), Death (date "8 January 1939").
5. Create one persona (source_id 67, citation_id = the new Name fact's citation id, name_as_recorded "John A. Jackson", recorded_text a JSON string {"cluster_citation_ids": [the three new citation ids], "evidence_text": the copied text, "name_from": "record"}, created_by "john-a-jackson-creation package 2026-12-02", created_at the run timestamp) and one accepted person_persona_links row (rationale "Created with the profile from jacksnja.htm (source 67), which names him as the son of Robert B. Jackson and Lydia Ann Wright.", decided_in "john-a-jackson-creation package 2026-12-02", decided_at the run timestamp). INSERT shapes mirror the persona layer package (apply_persona_layer.py).
6. Create two relationships: new person child_of 409 and child_of 410, certainty "confirmed", evidence_text "Per jacksnja.htm (source 67): John A. Jackson was the son of Robert B. Jackson and Lydia Ann Wright."
7. Append package notes to 409 and 410 (idempotent on the marker "[John A. Jackson creation package 2026-12-02"). The 410 note records that the Batch 3 fencing is resolved and names the spotted follow-up below.

## Gates

- Baseline counts exact; post counts exact.
- Fingerprints of 409 and 410 match the armed values (fingerprint() materializes the facts query with fetchall before the citation loop, per the shared-cursor lesson).
- Bystanders unchanged: profile 18 (John Jackson, birth_info "1864", death_info contains "1914") and profile 418 (John A. Jackson, birth_info "1816", death_info contains "1877").
- No pre-existing person carrying "John A. Jackson (1869-1939)", and no person named "John A. Jackson" with birth_info containing "1869" (a hit with baseline counts aborts; a hit with post counts is the ALREADY APPLIED path). Profile 418 (birth_info "1816") does not trip this gate.
- Exact-name collision gate (see resolved blocker).
- Each detach fact sits on its armed profile and carries exactly its armed citation set.
- Post gates inside the transaction: detached facts/citations absent; new profile carries exactly the three created facts, each with exactly one source-67 citation whose text equals the copied text; exactly two child_of rows; persona and link rows carry the armed fields; note markers present; bystanders re-verified.

## Spotted follow-up (recorded in the register, not acted on)

Profile 7978, "Lydia Ann Wright Jackson," may duplicate profile 410, "Lydia Ann Wright." Profile 409's stored spouse row (rel 882) points to 7978, while 410, the jacksnja.htm Lydia, carries no relationship rows at all. The parent links created here follow the jacksnja.htm evidence (410). Settling 410 vs 7978 is its own packet.
