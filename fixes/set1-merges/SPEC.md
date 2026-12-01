# Set 1 merges package: SPEC

Built 2026-11-30 from the Set 1 combined audit (branch chore/set1-merge-audits, head 6f90df9e2). Jequan ruled 2026-11-30: build the Set 1 merge packages. The audit's fact-level check cleared two of the three pairs as merges. Pair 3 (James Clark 9336 / James H Clark 10421) FAILED that check and is not in this package; see the ruling note at the end.

Baseline (gated): persons 3830, facts 25942, citations 35542, relationships 3943, sources 2714, person_photos 3214, person_obituaries 122, personas 23458, person_persona_links 23458. Citations with source_id NULL in the whole DB: 22 (none of them on rows this package deletes; the harness mock still carries a NULL-source shape per the standing lesson).

Post state (gated): persons 3828, facts 25932, citations 35528, relationships 3939, all other counts unchanged.

## Merge 1: 10709 Maria E Hanzer into 9721 Maria Elizabeth Morris
Evidence: identical death (4 Aug 1949, Milton), same spouse (William E Hanzer 10503), overlapping children, parallel fact sets under maiden and married names. Survivor fingerprint (audit): e7411373cda07824d593b2be1ef459bb9b133fed5a8aca691982a04b5abed127. Loser fingerprint: bea8372764ad1abe3a1f480a3941661820d87495b16ec1e7f93243a3369f3d84.
- Survivor name fields: maiden_name "" -> "Morris"; married_last_name "Morris" -> "Hanzer" (the merge's whole point: Morris is her maiden name, Hanzer her married name).
- Fact 10095 (Name, "Maria E Hanzer", citation 10089) MOVES to the survivor as the married-name form.
- Facts deleted (full content to the register): 10096 Birth 1880 (conflicts with survivor's 1877; the 1880 derives from the census template, same pattern as Merge 2's loser), 10097 Death (duplicate in substance), 26297 Census, 26298 Social Security Application, 26299 Marriage (template duplicates of survivor facts 25482/25483/25484). Citations deleted with them: 10090, 10091, 34449, 34450, 34451, 34452, 34453, 34454.
- Relationship rows re-pointed to the survivor (10): 1361, 1363, 1365, 1367, 1369, 1371, 1373 (child_of rows from Lenis 10710, William O 10508, James Walter 9722, Ernest Everett 10509, Weldon Lyston 10713, Lester Melvin 10512, Charles Harold 10714), 31279, 31282, 31284 (parent_of rows to 10710, 10713, 10714).
- Relationship rows deleted as exact duplicates of survivor rows (full content to the register): 1359 (spouse from 10503; duplicates 31531), 31280 (parent_of 10508; duplicates 31539), 31281 (parent_of 10509; duplicates 31541), 31283 (parent_of 10512; duplicates 31543).
- Persona links re-pointed (5): 20298, 20299, 20300, 20301, 20302 (personas 20298-20302, sources 622, 856, 861, 1270, 1281; distinct personas from the survivor's own five, no collision).
- Survivor notes gain the merge note. Loser person row deleted.
- Survivor after: 7 facts {9037, 9038, 9039, 25482, 25483, 25484, 10095}, 24 relationship rows, 10 persona links.
- Surfaced by this merge, NOT in this package: the two child sets contain probable duplicate children (Weldon Hanzer 10511 vs Weldon Lyston Hanzer 10713; Charles Harold hanzer Sr 10513 vs Charles Harold Hanzer 10714). Follow-on packet for the sweep queue.

## Merge 2: 4984 Robert Nehemiah Davis into 4960 Robert Nehemiah Davis Sr
Evidence: identical full name including middle name, same source page (DavisWilliamHenry.htm), survivor carries the full life (11 facts, 21 citations, 11 photos, a parent link), loser is a bare shell (no relationships, no photos, no person-row dates). Survivor fingerprint: 17192799feef8d7b7567c5b29d592426424dc93ba4b0b4feefcd384a2a4574c9. Loser fingerprint: abd9d6e8ecbd9dd7f3d1f58e9d36d12fd2c5362418ebc70dde3fc3b3d646f09f.
- Facts deleted (full content to the register): 4322 Name (value is the artifact ". Robert Nehemiah Davis"), 21024 Birth 1880 (census-template year; survivor's birth is 1874), 21025 Census, 21026 Social Security Application, 21027 Marriage. Citations deleted: 4316, 24502, 24503, 24504, 24505, 24506.
- Persona links re-pointed (5): 10021, 10022, 10023, 10024, 10025 (personas 10021-10025, sources 297, 856, 862, 1270, 1281; the 862 persona is new to the survivor).
- Survivor notes gain the merge note (appended after the existing DavisWilliamHenry.htm / FindAGrave text, which is gated by fingerprint of the notes prefix in the spec). Loser person row deleted.
- Survivor after: 11 facts unchanged, 1 relationship row (2175) unchanged, 14 persona links.
- NOT in this package: the survivor's own internal issues (Name fact 4695 "Robert H. Davis" from source 319; Death fact 4302 dated "unknown" beside fact 12120's real date). Spotted follow-ups only.

## Pair 3 ruling note (not built)
9336 James Clark / 10421 James H Clark is not a duplicate pair. 10421's own notes call him the grandson of 9336; both profiles carry the same birth (22 Jan 1831), the same WikiTree ID (Clark-93419), and the identical 1900 Cassius Mosley marriage fact, which is cross-contamination, not identity. 9336 (d. 1834 as dated, aged 3) is simultaneously spouse of Lydia E Norwood 9334, parent of Boen Clark 11249, and (row 31158) child of 9334 herself. This is a multi-generation Clark-line tangle in Jequan's direct line and goes back to him as a disentangle ruling packet, the same treatment as Set 2.
