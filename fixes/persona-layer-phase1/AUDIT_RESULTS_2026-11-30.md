Persona layer Phase 1 audit, run on the PC 2026-11-30 (exit=0), branch feat/persona-layer-phase1.
DB: preservation_output/genealogy_preservation.db (live, post-Hersel).

COUNT persons = 3830
COUNT facts = 25942
COUNT citations = 35542
COUNT relationships = 3943
COUNT sources = 2714
COUNT person_photos = 3214

CITATION CLUSTERS (person, source): 23458
Citations covered by clusters: 35542 of 35542
Citations per cluster: {'1': 16262, '2-5': 7153, '6-20': 43}
Facts per cluster: {'1': 16292, '2-5': 7126, '6-20': 40}
Persons with at least one cluster: 3821
Sources appearing in clusters: 2613
Clusters whose facts include a Name fact: 4000 of 23458
Facts cited by more than one distinct source: 9359 of 25940
Citations with NULL evidence_text: 7423 of 35542

Top sources by citation count: 1270 Delaware vital records 9129 (0 null); 622 Davis GEDCOM 2877 (2521 null); 1281 SSA NUMIDENT 2166; 862 1950 census 2083; 856 1880 census 1184; 1271 colonial vital register 1013; 658 Probate.htm 560 (88 null); 857 1900 census 528; 858 1910 census 427; 860 1930 census 422; 859 1920 census 417; 623 Mitsawokett obituaries 413 (287 null); 861 1940 census 351; 1282 Harmony ME register 289; 855 1870 census 269.

FINGERPRINT SAMPLE (25 profiles) - armed into the apply proof gate:
439 985ca2b4114e9eeb21dee8f244092f309ff7517bb7d61fa26d1285739c370258
3591 a87b3b5f3b9b88e56622c3ada3f8eee722b32180a3406628be1fe667e1b1108e
8158 50d6d038a1e3b7d0c43b0d4680a134fea5a76036d2c8979497e20f0b8882de6e
10097 03a962a734442c0cfb307bc01988b2e420b93e822d7867e5a1510f13a34e5db2
10098 2066d7ae0ca17f49b4e1fa59b09c0ecc600d16d69c99f336033ede6e27827f03
12019 c087d2b210c137a069916f908d872ac116905fc254c80263b3f7ac13b0bb418d
5 7f9ebc2674359379840494cf1d454f4d23cdbb9423b32160088749fe10f6369e
458 966f6cefec0c6252d5577edf41c6210e2e7f2ab491c2c58c0291820bb36ae701
1038 5cf4aad80254ece7a52389cb1370fe4118251b35072414dcaa75fb0a572bfdc3
2260 7c93b7611e101c2baecccbb4f5fd8d20bbc88da6eed363f55f9effde4cda07af
2638 6caa7108dc0b9739216db98e6adc936759f3c613637d8266633b3119c950d3ba
3476 549d50ebb98a962f195a25f7260e2c8ab35ad4dd8cef336b488fb11ae5790299
4104 9fb24e4edee4e8f84631c7a33ebbab47126b2cf9b5fd8e6880ee4ae2780cb76e
4583 6d1d8c83870577c0179e6c27f7c173ec672feff806f1632eeec9df715dcb2ada
5198 3addab095c6e03ee53d7df924714440f53aed8e0cda279347de6fe59c1af8992
5914 3d9ffa1c3d6b20b51c07c44ed6a46353bad12e0ccd1fa9945402ea86e362474d
6425 fad84c5247a1147117ca75b1d3bd4f5d827421cbb019f9b69ab9aa998b246132
6961 71fd6b93ca8601c813398df3a1b53fc2b969c084db883c58e73bd62be26c5db0
7530 29309fb933638be9d7723126f1f335a1b39a8d022d2c6cf84e2f9cfe02aeb8fd
8268 c90fe1df8c3bc3b45a33d6dd8fdc85f25b2abe4335050b02a122ac3720de9237
8863 fa03557c67bd23f86f2fae0730293dfd05718699ee8d520f58dc7d6f86d97655
9651 14fc4908bf99ae146ada9f9c641d763a1d62f7a561347b8348f20e6df88ba914
10252 731ae65f8cd131902fdd79daf82fe0ff7e20d7edaf67da4a4a2538d0a794b5bc
10749 63ae65c0918ad2e290ac68b1199c9238de6810cd5765b0c19086f03022bd6ce3
11054 fab658d2628a66c5918395e80914c67901680a6faf9dbf69be0035dcebbc87dd

Orbit notes on the audit:
- Core counts match the post-Hersel baseline exactly (3830 / 25942 / 35542 / 3943 / 2714 / 3214).
- Backfill size: 23,458 personas and 23,458 accepted links. No cluster exceeds 20 citations.
- 9 of 3,830 persons have no citations and get no persona at backfill (expected; personas are per-mention).
- Only 4,000 clusters carry a Name fact; the other 19,458 take name_as_recorded from the concluded profile name, marked "name_from": "profile" in recorded_text, per the design.
- 7,423 citations have NULL evidence_text (2,521 of them the GEDCOM source 622); recorded_text carries the nulls as-is.
- 2 facts (25,942 total vs 25,940 cited) have no citations; personas derive from citations only, so they are untouched by the backfill.
- The 9 persons with no citations at all (queried on the PC 2026-11-30, all nine created by the Whittington Clark split, Package 4 / PR #43): 12008 Lydia Clark (Wife of Whittington), 12009 Nathaniel Clark (Son of Whittington), 12010 Latin Clark, 12011 Unknown Clark (Wife of Eli Mosley), 12012 Unknown Clark (Wife of Bowen Harman), 12013 Unknown Clark (Wife of James Palmer), 12014 Eli Mosley, 12015 James Palmer, 12016 Bowen Harman. Profile 12007 from the same split does carry citations. These nine are relationship scaffolding from the split with no record mention of their own; the persona layer neither creates personas for them nor changes them, and they are named here so the coverage gap is on record by name.
- Null evidence_text fix (Jequan asked 2026-11-30): there is no honest wholesale fix. evidence_text is what a citation says; where it is NULL the import never captured text, and generating text would fabricate evidence. The fix is three-part: (1) no fabrication, ever; (2) going forward, the ingest rule requires citation text at capture; (3) the 7,423 existing nulls shrink only opportunistically, when a later package touches the same record for real work and captures the text then. In the persona layer they stay visible as nulls in recorded_text, so the gap is auditable instead of papered over. The big blocks: GEDCOM source 622 (2,521 nulls; the underlying evidence is Jequan's own tree, so those citations assert tree data rather than quote a record), Probate.htm source 658 (88), Mitsawokett obituaries source 623 (287).
- Correction, 2026-11-30: the first PC apply run aborted on the fingerprint gate for profile 9651. Orbit had mistyped the first three hex characters when hand-copying the fingerprints from the audit output (armed 6fcf4908..., audit value 14fc4908...; the remaining 61 characters matched). The gate caught it before any write; the database was untouched. Spec and this file corrected and re-pushed the same day. The other 24 fingerprints passed the live gate as armed.
- Second correction, 2026-11-30: the re-run with the corrected fingerprint passed every pre-flight gate (counts, all 25 fingerprints, 23,458 clusters) and then crashed in the insert loop at sorted(clusters): the live citations table holds 22 rows with source_id IS NULL, forming (person_id, None) cluster keys inside the audited 23,458, and Python cannot sort None against int. The exception rolled the transaction back; the database was again untouched apart from the fresh backup. The audit's cluster query counted these clusters but never surfaced the NULL source_id shape, and the harness mock had no NULL-source citation, so neither caught it. Fix: the apply sorts cluster keys None-safely and creates personas with source_id NULL for those clusters (a mention whose source was never recorded), and the register now reports the NULL-source cluster and citation counts. The harness mock gained a NULL-source citation shape so the path is exercised. No armed count changed: 23,458 clusters already included them.
