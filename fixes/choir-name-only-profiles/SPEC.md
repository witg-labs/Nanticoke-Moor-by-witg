# Choir name-only profiles package: SPEC

Built 2026-12-02 from Jequan's direction of 2026-12-02 (given in the first Immanuel Union choir intake and applied to both choir portraits): everyone named in the two Immanuel Union choir group portraits who has no archive profile gets a name-only profile. His words: "Just named until we can connect to families." A name-only profile is a person row with the captioned name, one Name fact cited to the photo's caption, evidence level 1, no dates, and no relationships. This package creates profiles only for the 16 captioned people the two live cross-references (2026-12-02, against the live archive at 3,828 profiles) confirmed have no profile. People the captions name who already have profiles (4439, 5562, 10927, 3480, 4107, 3926, 6474), the ambiguous Donald Durham pair (4906/12039), and the lead-only near-matches (Corrine vs 7297 Priscilla Sammons Christiansen; Norma (Carney) Greenage vs 5573; Emma (Carney) Muntz vs 4135) get nothing here.

Baseline (gated; the live DB after the six-package run of 2026-12-02): persons 3828, facts 25906, citations 35494, relationships 3917, sources 2714, person_photos 3209, person_obituaries 122, personas 23459, person_persona_links 23459.

Post state (gated): persons 3844, facts 25922, citations 35510, relationships 3917 (unchanged), sources 2716, person_photos 3209, person_obituaries 122, personas 23475, person_persona_links 23475.

## Source wording rule (binding)

Both portraits' source is recorded exactly this way everywhere it appears in this package (source titles, source url notes, every citation's evidence_text, every profile's notes, every persona rationale): "believed to be from the Mitsawokett research collection, per Jequan, unconfirmed." Jequan's own words on the first photo were "I think I got it from Mittsawokett. I'm not sure," and on the second, "Mittsawokett probably." The wording is never upgraded to a confirmed Mitsawokett credit, and neither photo is ever credited to Jequan Davis.

Dataset choice: the two new source rows carry dataset "mitsawokett_photos" and the 16 person rows carry dataset_source "mitsawokett_photos". Mitsawokett-derived material in the archive is dataset-tagged by material type (mitsawokett_delaware, mitsawokett_primary, mitsawokett_obituaries, mitsawokett_photos, mitsawokett_ssa), and these sources are portrait photographs, so mitsawokett_photos is the convention-consistent value (compare also "lynncjackson", "davis_family_gedcom", "moors_delaware"). The dataset value names the believed collection only; the unconfirmed status travels with it in the source titles, the source url notes, every citation, and every profile note, so the value is never presented on its own as a confirmed credit.

## The two caption sources (created by this package)

1. key "photo1": title "Immanuel Union choir portrait caption (17-person portrait; believed Mitsawokett, unconfirmed)"; url "No URL. Caption as transcribed in the archive intake note INTAKE_2026-12-02_immanuel_union_choir.md. Portrait believed to be from the Mitsawokett research collection, per Jequan, unconfirmed."; dataset "mitsawokett_photos".
2. key "photo2": title "Immanuel Union choir portrait caption (portrait with Rev. Harry R. Snead; believed Mitsawokett, unconfirmed)"; url "No URL. Caption as transcribed in the archive intake note INTAKE_2026-12-02_immanuel_union_choir_snead.md. Portrait believed to be from the Mitsawokett research collection, per Jequan, unconfirmed."; dataset "mitsawokett_photos".

The apply gates on both exact titles being absent pre-run (no existing source represents these captions) and is idempotent on re-run (see Gates).

## The 16 profiles

Common to all: birth_info "" and death_info "" (no dates), evidence_level 1, dataset_source "mitsawokett_photos", source_page "" (empty: no source page exists for a photo caption; the schema allows the empty value and the caption source row carries the provenance instead), suffix NULL except where noted. Parenthetical in a captioned name is the maiden name; the final surname is married_last_name. Each profile carries one Name fact (value as listed) with ONE citation to its photo's caption source; the citation's evidence_text names the photo, carries the believed-Mitsawokett-unconfirmed wording, and quotes the caption row verbatim. Each profile also gets one persona (source_id = the caption source, citation_id = the new Name citation, name_as_recorded as listed, recorded_text a JSON string {"cluster_citation_ids": [the new citation id], "evidence_text": the citation text, "name_from": "record"}, created_by "choir-name-only-profiles package 2026-12-02") and one accepted person_persona_links row. INSERT shapes mirror the John A. Jackson creation package.

Photo 1 (17-person portrait; source key photo1):

| # | persons.name | first | middle | maiden | married | suffix | caption row |
|---|---|---|---|---|---|---|---|
| 1 | Julia Morris | Julia | | | Morris | | front |
| 2 | Gloria Morgan | Gloria | | | Morgan | | front |
| 3 | Edna Mae (Carney) Grigsby Carney | Edna | Mae | Carney | Carney | | front |
| 4 | Corrine (Sammons) Christiansen | Corrine | | Sammons | Christiansen | | middle |
| 5 | Cordelia (Carney) Rockford | Cordelia | | Carney | Rockford | | middle |
| 6 | Clarissa (Morgan) Mosley | Clarissa | | Morgan | Mosley | | middle |
| 7 | Naomi (Mosley) Ridgeway | Naomi | | Mosley | Ridgeway | | middle |
| 8 | Victorine (Coker) Durham | Victorine | | Coker | Durham | | middle |
| 9 | Ruth Lee (Carney) Sowell | Ruth | Lee | Carney | Sowell | | middle |
| 10 | Glendon Mosley | Glendon | | | Mosley | | back |
| 11 | Amiel Lee Durham Sr | Amiel | Lee | | Durham | Sr | back |

Photo 2 (portrait with Rev. Harry R. Snead; source key photo2):

| # | persons.name | first | middle | maiden | married | suffix | caption row |
|---|---|---|---|---|---|---|---|
| 12 | Beatrice (Clark) Ridgway | Beatrice | | Clark | Ridgway | | front |
| 13 | Betty (Carney) Seeney | Betty | | Carney | Seeney | | front |
| 14 | Liza/Eliza Morris | Liza | | | Morris | | front |
| 15 | Harry R. Snead | Harry | R. | | Snead | | front |
| 16 | Harriet "Sissy" (Carney) Street | Harriet | | Carney | Street | | back |

Name fact value equals persons.name for every profile except #15 (below); name_as_recorded equals the captioned form for every profile, including #15.

### Naming choices (documented per the brief)

- Edna Mae (Carney) Grigsby Carney (#3): the caption gives two married surnames in sequence (Grigsby, then Carney). The persons schema has one married_last_name field; it carries the final captioned surname, Carney. Grigsby is preserved in persons.name itself, in the Name fact, and in the persona, so no part of the captioned name is lost.
- Liza/Eliza Morris (#14): the photo-2 caption prints her name exactly as "Liza/Eliza Morris", both given-name forms in one entry. persons.name, the Name fact value, and the persona's name_as_recorded all keep that exact captioned form. first_name carries "Liza", the first of the two printed forms; the full form is what displays and what searches match.
- Rev. Harry R. Snead (#15): the caption names him "Rev. Harry R. Snead, pastor during late 1940s / early 1950s." "Rev." is a title, not part of his name, and archive person names do not carry titles, so persons.name and the Name fact value are "Harry R. Snead". The persona's name_as_recorded keeps the exact captioned form "Rev. Harry R. Snead", the citation quotes the caption's front row including the title and the pastorate note, and the profile note names him as captioned.
- Amiel Lee Durham Sr (#11): queued from photo 1, whose caption prints "Amiel Lee Durham Sr"; photo 2's caption prints the same man without the suffix. The profile is armed from photo 1 (his queue origin), so the name, fact, persona, and citation all follow photo 1's captioned form, with suffix "Sr" in its own field.
- Spellings are preserved as printed in each caption and never smoothed: Ridgeway in photo 1 (Naomi) against Ridgway in photo 2 (Beatrice) and in photo 1's front row (Billy); Corrine (not Corinne); Victorine; Amiel.

## What the package does (one transaction)

1. Pre-flight gates (before any write): baseline counts exact; none of the 16 captioned names exists as a persons.name; neither caption source title exists. If post counts match AND both titles and all 16 names exist, the run is the ALREADY APPLIED path (exit 0, nothing done). Any partial state aborts with the gate named.
2. Backup of the DB file, then one transaction: insert the two caption sources (ids captured at runtime; never hard-coded); for each of the 16 profiles insert the person row, its Name fact, its citation, its persona, and its accepted link, recording every created row in full in the register.
3. Post gates inside the transaction: counts exact; each source row carries its armed title/url/dataset; each person row carries exactly its armed fields; each profile has exactly the one created Name fact with exactly the one created citation (right source, verbatim armed evidence_text); each persona and link carries the armed fields and the recorded_text parses to the armed JSON; no relationship row touches any new profile.

No existing profile, fact, citation, source, persona, or relationship is modified by this package, so there are no per-profile fingerprints to arm (the John A. Jackson template's fingerprints gate profiles it detaches from and appends to; this package touches none). The absence gates above plus the exact baseline/post counts are the stop-on-surprise mechanism. The harness mock mirrors the live shapes that matter here: persons.name UNIQUE, UNIQUE(persona_id, person_id) on person_persona_links, UNIQUE(person_a_id, person_b_id, relationship_type) on relationships (the constraint whose absence from an earlier mock let the Agnes package abort live, 2026-12-02), and a NULL-source citation on a filler profile.

## Register

The apply writes choir_name_only_register.json beside itself: pre/post counts, the backup path, and every created source, person, fact, citation, persona, and link row in full, plus a created_ids map from captioned name to the five new row ids.
