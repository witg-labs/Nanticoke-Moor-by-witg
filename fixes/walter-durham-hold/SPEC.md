# Walter Durham cluster hold package: SPEC

Built 2026-12-03 from the Walter Durham cluster audit (branch chore/walter-durham-audit, commit 404d2f177c293b5ba958514c9f1a3fe41df2a238, fixes/walter-durham-audit/AUDIT_OUTPUT.txt). Ruling (Jequan, 2026-12-03, Same-Name Sweep Set 3 item 9): all five Walter Durham profiles are HELD flagged as an unresolved cluster, the shared 1840 Racial Classification fact is DETACHED from the three profiles carrying it, and the 1977/1978 Delaware death records are pulled before any further ruling. NO MERGE.

Run order: this package runs THIRD, after minnie-dickerson-fix (net-zero) and mary-lizzie-conaway-creation. Its baseline is armed at the post-Conaway counts: persons 3846, facts 25909, citations 35492, relationships 3920, sources 2720, person_photos 3209, person_obituaries 122, personas 23477, person_persona_links 23477.

Basis: the audit found five relationship-islands. All five profiles (963 Walter Harvey Durham, 2588 Walter Harvey Durham Jr, 2590 Walter Harvey Jr, 5032 Walter Elias Durham Sr, 5101 Walter Elias Durham) carry ZERO relationship rows, so nothing in the archive connects any of them to another, and Dump 2 found zero shared counterparts, within the Harvey group, within the Elias group, or across the divide. 2588 (b. 6 Sep 1888, d. 26 Sep 1977) and 2590 (b. 1 Dec 1946, d. 11 Sep 2001) are anchored, distinct men. 963 carries only a 1978 death; 5032 carries only a 1978 death under a different middle name; 5101 carries no death and an 1880 birth year that rests entirely on generated boilerplate. Photos 513 and 921 are attached to four of the five profiles (963, 2588, 5032, 5101; photo 513 is primary on 2588, 5032, and 5101) and cannot depict all of them. The packet's own verdict stands: the Harvey/Elias split needs records before ruling.

Missing records that would settle it: the Delaware death certificates for the Walter Durhams who died in 1977 and in 1978, which would name their parents, and any primary record of Walter Elias Durham's birth.

## Operations (one transaction)

1. Append the unresolved-cluster hold note (marker "Unresolved-cluster hold, ruled 2026-12-03") to persons.notes on each of the five subjects, following the standard note-append separator convention (the note text carries its leading space; a profile with empty notes would take the text lstripped; all five profiles' notes are non-empty). Each note names the five-profile cluster, the zero-relationship-rows finding, the photos 513/921 contamination, the missing records above, and the per-profile open question:
   - 963: the senior to 2588's Jr, the same man as 2588 with a rounded death year (1978 against 26 Sep 1977), or the same man as 5032 (same death year, different middle name).
   - 2588: whether 963 is his father, himself, or another man.
   - 2590: held as a distinct man (b. 1946, d. 2001); his open question is his surname, Durham per his source page's list, while his own name fields carry Harvey.
   - 5032: the same man as 5101 (same source page, lean duplicate) or as 963 (same death year 1978).
   - 5101: the same man as 5032; his 1880 birth year is unproven.
   The notes on 963, 2588, and 5032 also record the 1840 fact detach (operation 2).
2. Detach to the register: fact 15923 (on 963) with citation 14725, fact 15924 (on 2588) with citation 14726, fact 15925 (on 5032) with citation 14727. The citation rows and fact rows are deleted; their full contents are recorded in the register with the reason: the fact describes a Walter Durham enumerated as 'M' (Mulatto), age 33, in 1840 in Kenton Hundred, Kent County, Delaware (born about 1807), a generation above every profile it sat on and impossible on 2588 (born 1888); the 1840 census named only heads of household and recorded no ages; the citation text (source 686) is garbled, and the identical fact was machine-attached to three profiles.

Post state (gated): persons 3846, facts 25906, citations 35489, relationships 3920, sources 2720, person_photos 3209, person_obituaries 122, personas 23477, person_persona_links 23477. The only writes are the five note appends and the three fact/citation deletions.

## Gates

- All five subject fingerprints (the walter-durham audit's own function: person row + facts + citations + fact_quality_flags, None rendered as "NULL", parts joined with \x1f; taken from audit_walter_durham.py, not from any sibling package) must equal the values armed from the audit output, mechanically cross-checked against AUDIT_OUTPUT.txt: 963 = 8957da0fe1788ccfdca9442d4297d5443614e6ba38099c0456dcb885bb0d2bc4; 2588 = a94acc54f5f777cca544cc806cfb10a9fb019fedc04bc1e5321b572787d73a84; 2590 = 2d87d7fe6596b7cceb688ed660424e0e23399151c5110ce3ac3ffc20eb613508; 5032 = 240ac7f0dc770c86546a537d33c646afd3ac0ef9c88551bcd3a231034555eb0a; 5101 = 5a9f4897fcfc2073f34506a11be92a94acac5d1f7b0f192629e41d7e2dd18228. Gated before the writes. Because the fingerprint covers the person row, every subject's fingerprint changes with the note append; post fingerprints are computed and recorded in the register, not gated.
- Person rows: every field except notes must equal the audited values for all five subjects, before and after (including 5101's first_name "(Walter" artifact, which this package does not change; see follow-ups).
- Shapes, before and after: each subject's persona link id set exactly as audited (963: 3063-3067; 2588: 5811-5817; 2590: 5818-5822; 5032: 10118-10122; 5101: 10274-10278), each link accepted with persona_id equal to link_id; each subject's person_photos rows exactly as audited (963: 206830/513 primary, 207110/921; 2588: 206151/921, 206866/513 primary, 208119/3325; 2590: none; 5032: 205388/513 primary, 205657/921; 5101: 206397/921, 207089/513 primary); and zero relationship rows touching any subject.
- Detach arms: each detached fact's row (person_id, fact_type, date_string, place_string, value_string) and its exact citation set must match the armed audit values before deletion.
- Fact sets after the writes: exactly the pre sets minus each subject's detached fact.
- Bystander: 5995 Walter Durham (b. 1903, d. 22 Feb 1951), the adjacent sixth Walter the audit's name search found outside the packet five, gated unchanged on name, birth_info, death_info, and dataset_source (the audit printed no fingerprint for it).
- Counts: baseline and post-state gated exactly; any drift aborts.
- Idempotency: a second run reports ALREADY APPLIED and exits 0; a partial state (any marker present, or any detach fact missing, at baseline counts; or post counts with an inconsistent package state) aborts with nothing written.

## Harness verification notes

The harness mock carries the audit's printed values for all five subjects. The audit fingerprint also covers facts.place_id and fact_quality_flags rows, which the audit print does not carry. Profile 5101's mock fingerprint reproduces the shipped live-armed value exactly from the printed values, which verifies that the harness and apply implement the audit's function identically and that the mock is faithful. The other four cannot be reproduced from the print alone: 963, 2588, and 2590 carry long source-page citation texts the audit print truncates with ellipses, and 5032's mismatch isolates to its unprinted inputs (a place_id or a quality-flag row). For those four, the harness re-arms the fingerprint in its temp copy of the spec from its own mock DB (the davis-hold harness's bystander precedent); the shipped JSON is never rewritten and keeps the live-armed values, and the apply gates on those. The harness also runs two negative tests: a tampered fingerprint aborts with no writes, and a pre-present hold marker at baseline counts aborts as inconsistent with no writes.

## Explicitly NOT touched

- No merge, no name edits, no photo changes, no relationship changes. Photos 513, 921, and 3325 stay attached exactly as audited; identifying them is research, not part of this package.
- 5101's first_name "(Walter" artifact and its Name fact value "(Walter Elias Durham" are recorded here as spotted follow-ups, untouched.
- 2590's surname question (Durham per his source page's list against Harvey in his own name fields) is recorded in his hold note, not settled.
- 2588's and 2590's profile notes carry FindAGrave URLs whose slugs name other people (george-gardner, william-tieste) while their Burial facts cite memorials 23324846 and 5962574; spotted in the audit, untouched.
- Bystander 5995 Walter Durham is gated only; whether he belongs in the cluster is a future ruling.
