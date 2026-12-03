# Davis 4997/10618 probable-duplicate hold package: SPEC

Built 2026-12-02 from the William Henry Davis cluster audit (branch chore/william-henry-davis-audit, fixes/william-henry-davis-audit/AUDIT_OUTPUT.txt) and the davis-10618-disentangle package that followed it (PR #87). Ruling (Jequan, 2026-12-02): profiles 4997 (William Henry Davis) and 10618 (William H Davis) are HELD as probable duplicates, flagged on both profiles, NO MERGE.

Basis: the two profiles carry an identical vital layer (Birth abt 1768, 1790 Census, Death unknown) and the same two children are recorded on both profiles: George F. Davis 8891 and Sarah J Davis 8892. Against a merge: the profiles name different fathers (4997's stored father is Joseph Henry Davis 8613; 10618's stored father is Charles Morris Charlie Davis 10815), and no record connects the two profiles. Everything tying them is GEDCOM and compiled-page material; under the archive's standard, alignment is not proof.

Missing record that would settle it: a primary record naming William Henry Davis's father, or a record tying the Mitsawokett-page profile (4997) and the GEDCOM profile (10618) to the same household.

Baseline (gated, current live): persons 3845, facts 25901, citations 35485, relationships 3917, sources 2716, person_photos 3209, person_obituaries 122, personas 23476, person_persona_links 23476.

Re-arm note, 2026-12-03: the global baseline moved after this package was built, because two unrelated packages landed first: thompson-8381-correction (PR #88) and thompson-8382-disentangle (PR #91). The shipped JSON's "baseline" and "post" were re-armed to the current live counts: persons 3845, facts 25907, citations 35490, relationships 3913, sources 2719, person_photos 3209, person_obituaries 122, personas 23476, person_persona_links 23476 (baseline and post remain identical; this is still a notes-only package). The harness's BRIEFED_COUNTS was updated to match. ONLY the baseline/post counts changed: every subject gate is unchanged (4997 and 4867 fingerprints, 10618's exact fact/relationship/photo/persona-link id sets and person-row gate fields, 12066's bystander fact set, both hold note texts and markers), and the apply's logic and idempotency behavior are untouched. Neither Thompson package touched any gated subject or bystander.

Post state (gated): identical counts. The only writes in this package are the two notes appends below; no fact, citation, relationship, photo, or persona row changes anywhere.

## Operation (one transaction)

Append the probable-duplicate hold note to persons.notes on 4997 and on 10618, following the note-append separator convention of the davis-10618-disentangle package (the note text carries its leading space; a profile with empty notes would take the text lstripped — neither profile's notes are empty: 4997 carries "Ingested from DavisWilliamHenry.htm", 10618 carries the disentangle note). The append is idempotent on the marker "Probable-duplicate hold, ruled 2026-12-02": a second run reports ALREADY APPLIED and exits 0.

Note text on 4997 (identical on 10618 except the other profile's number and name, 4997 / William Henry Davis):

[Probable-duplicate hold, ruled 2026-12-02: this profile and profile 10618 (William H Davis) are held as probable duplicates of one man, William Henry Davis (b. abt 1768). Basis: identical birth/census/death layer and the same two children (George F. Davis 8891, Sarah J Davis 8892) recorded on both profiles. Held, not merged: the profiles name different fathers (Joseph Henry Davis 8613 on one, Charles Morris Charlie Davis 10815 on the other) and no record connects them. Missing record that would settle it: a primary record naming William Henry Davis's father, or a record tying the Mitsawokett-page profile and the GEDCOM profile to the same household.]

## Gates

- 4997 fingerprint (facts + citations, fetchall-safe function) must equal b3a0940288166cabcbe1112cbda699468e7b0e8ded1f472295e354df39b695d6, armed from the cluster audit; 4997 has not been touched since the audit. Verification receipt: recomputing the fingerprint from the audit's printed fact and citation values reproduces the armed value exactly (also re-verified inside the harness mock, which carries 4997's exact audited values).
- 4997 person row: every field except notes must equal the audited values (name "William Henry Davis", first_name ".", middle_name "William Henry", maiden_name "", married_last_name "Davis", suffix NULL, birth_info "abt 1768", death_info "unknown", dataset_source "mitsawokett_delaware", source_page "DavisWilliamHenry.htm", evidence_level 3), before and after.
- 10618 gates on exact id sets, NOT on its audit fingerprint: the disentangle changed 10618's fact set after the audit, so the audit fingerprint (8d66859e...) is stale. The gated sets are the ones the disentangle package's gated after-state establishes: facts exactly {8200, 8201, 8202, 26196, 26197}; relationship rows exactly {3768, 3923, 3957, 31856, 31857, 31858, 31859}; person_photos rows exactly 204879 (photo 688, primary) and 206203 (photo 690); persona links exactly {20068, 20069, 20070, 20071, 20072}, each accepted with persona_id equal to link_id. The apply computes 10618's current fingerprint and PRINTS it in its output (and records it in the register) for the record; it does not gate on it.
- 10618 person row: every field except notes must equal the disentangle's gated values, including maiden_name "Gusie" (a spotted name-field artifact this package does not change), before and after.
- Bystanders: 4867 fingerprint must equal be75ae246a8e44911fe1341b2e9be0ea10f63d51c313da72cbd3b1b1195051fb (armed from the cluster audit; untouched since), and 12066 (William A Davis, created by the disentangle) must keep exactly the fact set {8591, 8592, 8593}. Both gated before and after.
- Counts: baseline and post-state are identical; any count drift aborts.

## Explicitly NOT touched

- No merge, no deletion, no fact or citation move: both profiles keep their full layers, including 4997's internally doubled Name/Birth/Death triples and the conflicting father links (4997 child_of 8613; 10618 child_of 10815), which are exactly the conflict the hold records.
- Photos 688 and 690 on 10618 stay attached, gated unchanged; the separate photo ruling is still pending and is not affected by this package.
- 10618's "Gusie" maiden_name artifact stays as is.
