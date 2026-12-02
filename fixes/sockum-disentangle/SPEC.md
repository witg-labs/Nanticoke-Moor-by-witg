# Sockum disentangle package: SPEC

Built 2026-12-02 from the Sockum type-level check audit (branch chore/sockum-type-check). Jequan ruled 2026-12-02: build the type-level check; the audit's finding is that this is a disentangle, not a merge. This package runs AFTER the isaac-harmon-merge package; its baseline is the post-Isaac-merge state.

Finding: profile 5920 Sarah Jane Sockum Harmon (b. 5 Jun 1923, d. 12 Apr 2011) carries the entire family layer of profile 10214 Sarah Jane Sockum (b. 1837, d. 19 Feb 1908), attached wholesale from the Mitsawokett family dossier HarmonIsaacW&SarahSockum.htm. Every one of 5920's 16 relationship rows is generationally impossible for her: she is stored as spouse of Isaac W. Harmon 5921 (b. about 1862, d. 1930; she was 7 when he died) and as mother of children born 1860-1909, including Eunice W. Harmon 5977 (b. 1909), who is impossible under both women (10214 died in Feb 1908, before Eunice was born). The two profiles are two distinct women 86 years apart; nothing merges.

Baseline (gated): persons 3827, facts 25923, citations 35517, relationships 3939, sources 2714, person_photos 3209, person_obituaries 122, personas 23458, person_persona_links 23458.

Post state (gated): persons 3827, facts 25921, citations 35515, relationships 3933, all other counts unchanged.

Fingerprints (gated): 5920 = 32a71112dd9c20701edfb65c6efc360025959b8476a4f4b0b9827d4464e40dc0; 10214 = b6d5792176c862152ec67b31f8fbf2bdf424183504fb5a2b26a1064cfb387947.

Row gates (exact, both profiles, before any write): 5920's relationship rows are exactly ids 30748-30763 (16 rows). 10214's are exactly: 516, 1026, 1028, 1030, 1034, 1036, 1038, 1040, 1044, 1046, 1048, 1050, 1052 (13 rows).

## Operations (one transaction)

1. Relationship rows deleted from 5920 (full content to the register), because 10214 already carries the same link:
   - 30748, 30749: the reciprocal spouse pair to Isaac W. Harmon 5921. The marriage is already stored on 10214 as rel 1026 (5921 -> 10214, GEDCOM Family @F94@ marriage).
   - 30752, 30753: the Levin T. Harmon 5964 child_of/parent_of pair. His link to 10214 already exists as rel 1034; 10214's own fact 13844 citation (source 644) independently names Levin as the son of Isaac Harmon and Sarah Sockum.
   - 30758, 30759: the Eunice W. Harmon 5977 child_of/parent_of pair. Her link to 10214 already exists as rel 1030. (Her 1909 birth is impossible under both women; that date problem is 5977's own, flagged in the audit, and is not fixed here.)
2. Relationship rows re-pointed from 5920 to 10214 (before/after recorded in the register): 30750 (5963 child_of), 30751 (parent_of 5963), 30754 (5971 child_of), 30755 (parent_of 5971), 30756 (5973 child_of), 30757 (parent_of 5973), 30760 (5978 child_of), 30761 (parent_of 5978), 30762 (5979 child_of), 30763 (parent_of 5979). These five children (Thomas W. Harmon 5963, Noah C. Harmon 5971, Lillie Mae Harmon 5973, Nancy Harmon 5978, Ralph B. Harmon 5979) have no other mother rows anywhere; the dossier evidence_text on the rows names the Isaac & Sarah family group, which is 10214's family.
3. Facts detached from 5920 to the register and deleted:
   - Fact 12182 (Burial, cit 15892): dated 1 Aug 1931 at Bethel AME Cemetery, Smyrna, 80 years before her 2011 death, and its FindAGrave memorial (#41176418) is the same memorial her own notes cite for Harmony Cemetery. It does not describe her burial.
   - Fact 14431 (Document Mention, cit 13233): quotes an obituary naming "Mrs. Sarah Harmon of Bridgeton, N.J." as a survivor; a name-match mention belonging to the older Sarah's generation, not to the woman born in 1923.
4. Notes appended (idempotent on the package marker): the disentangle note on 5920 recording where the rows went and why, and the companion note on 10214 recording the five re-pointed children. Exact texts are in the package JSON.

After: 5920 has 0 relationship rows and 7 facts {5148, 5149, 5150, 15435, 21964, 21965, 21966}; 10214 has 23 relationship rows (her 13 plus the 10 re-pointed). No person rows are created or deleted; no persona links move (the two profiles share no personas, and each profile's own source-page personas stay where they are).

## NOT in this package
- Photo 1221, which sits as primary photo on BOTH profiles (person_photos 207176 on 5920, 205275 on 10214). Which woman it pictures is a photo-attribution question, not settled by this audit; it stays on both until the photo work rules on it.
- 5920's Census fact 21964 (dated 1930, carrying both a 1930 and a 1950 citation) and 10214's Census fact 25894 (dated 1840, carrying a 1900 citation): template citation mismatches of the usual kind, spotted follow-ups.
- 10214's child row for Isaac Wilson Harmon 5839 (rel 1036), which makes her a mother at about age 9-10 as dated: that belongs to the Isaac cluster's own review, not this package.
- Eunice W. Harmon 5977's impossible dates under any mother: flagged, not fixed.
