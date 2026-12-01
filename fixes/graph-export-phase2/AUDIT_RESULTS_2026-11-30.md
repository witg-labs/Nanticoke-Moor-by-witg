# Phase 2 graph export: audit results, 2026-11-30

Source: PC run of fixes/graph-export-phase2/audit_graph_phase2.py against the live DB, pasted in the Family Archive chat 2026-11-30. Baseline matched post-Phase-1 exactly (persons 3830, facts 25942, citations 35542, relationships 3943, sources 2714, person_photos 3214, personas 23458, links 23458).

## Raw results (condensed; full output is in the chat transcript)
- Types: child_of 1522, spouse 1159, parent_of 1155, cross_dataset_match 98, spouse_of 8, associated 1.
- Certainty: confirmed 3816, census_confirmed 124, census_and_research 1, inferred_nlp 2. There is NO asserted/tree certainty value.
- evidence_text: NULL 8, empty 0, non-empty 3935 (length 1-39: 1341; 40-200: 2574; >200: 20).
- Content profile of non-empty evidence_text: contains 'gedcom' 2019; a 4-digit year 884; 'marriage' 787; 'will' 156; 'census' 131; 'mitsawokett' 12; 'probate' 12; 'certificate' 3; 'deed' 3; 'obituary' 3; 'death' 3; 'birth' 0; 'numident' 0; 'ssdi' 0; 'draft' 0.
- Samples: two kinds side by side. Genuine record quotations (the Cott bible entries, e.g. relationship 3) and one-line compiled assertions ("Agnes Carter married Aubrey Newlin", relationship 16).
- Pairs: 3,943 rows collapse to 2,626 unique unordered pairs; 1,314 pairs carry >1 row (reciprocals and multi-type).
- Graph shape: 1,875 of 3,830 persons appear in any pair; 1,955 have no relationships. 151 components; largest 1,344.
- Multi-path: enumeration cap not hit (505,350 directed paths counted). 41,117 pairs have >=2 distinct undirected paths of length <=4. Top pairs are dominated by duplicate-profile pairs (see flags below).
- Persona tie-in: 3,821 persons have >=1 accepted persona link; 3,925 of 3,943 relationship rows have both endpoints accepted-linked (12 one-end, 6 neither). A shared-source edge metric is computable for nearly every row.
- Candidate definitions: D1 (evidence non-empty) 3935 documented / 8 asserted; D2 (certainty confirmed) 3816 / 127; D3 (D1 AND D2) 3808 / 135; D4 (D3 minus cross_dataset_match) 3710 / 233.
- Current graph.json: 616,299 bytes; keys edges/nodes; 2,041 edges; 1,200 nodes; edge objects carry from/to/label/type/evidence/certainty. It is a partial legacy subset (vs 2,626 unique pairs and 1,875 connected persons in the live DB), not a full export.

## Analysis (Orbit)
- The proposal's binary documented/asserted split does not map onto certainty (almost everything is 'confirmed') or onto evidence presence (99.8% have text). The discriminating signal is provenance inside evidence_text: 2,019 rows name the GEDCOM (the tree layer; by Jequan's 2026-11-28 ruling, tree/GEDCOM alone does not count as documented). census_confirmed (124) is a real documented class. The remainder mixes genuine record quotations with one-line compiled-page assertions (Mitsawokett-style; secondary, never terminal).
- Per-edge citation count is not stored anywhere: citations hang on facts, not relationships. Honest substitutes: evidence class + certainty + evidence_text on the edge; citation/fact counts on the node; and a shared-source count per edge from the persona layer (sources attesting both endpoints), labeled as what it is.
- cross_dataset_match (98) is an identity link, not kinship; it stays out of the family graph entirely and is listed in the package register.
- Recommended edge sets (three, not two): documented / compiled-source / asserted(tree). Gate redefined accordingly: rows across all sets + cross_dataset_match exclusions reconcile exactly to 3,943 rows and 2,626 unique pairs.
- Spot-check candidates on the documented subgraph (to be re-verified at build time): Agnes Beatrice Wright 9964 <-> Samuel Jackson 10725; Isaac W. Harmon 5921 <-> Lillie White 11872; John W Thompson 8679 <-> Mary Thompson 8837.
- graph.json is left untouched (the site may consume it); Phase 2 emits new files. Paths view proposed as a follow-on package once the export shape is live.

## Flags for other queues (not this package)
- Top multi-path pairs expose likely duplicate profiles: Sarah Jane Sockum Harmon 5920 <-> Sarah Jane Sockum 10214 (206 directed paths); Maria Elizabeth Morris 9721 <-> Maria E Hanzer 10709 (136); Agnes Beatrice Wright 9964 <-> Agnes Jackson 11663 (146; 11663 already a known questionable profile). Fodder for the Phase 3.3 duplicate-candidate audit; no action in Phase 2.

## Still needed before the design is final (Stage 1b, one short query block)
- Overlaps: 'gedcom' in evidence_text x certainty x type; among non-GEDCOM non-census rows, how many carry a 4-digit year or record keywords (sizes the documented vs compiled split).
- The 8 NULL-evidence rows identified (id, type, endpoints).
- Samples: cross_dataset_match evidence_text (5), spouse_of (all 8), associated (1).

## Design decisions, approved by Jequan 2026-11-30
1. Three edge sets: documented / compiled-source / asserted (tree). cross_dataset_match excluded from the family graph, listed in the register. Gate: all sets plus exclusions reconcile exactly to 3,943 rows and 2,626 unique pairs.
2. Edge fields: evidence class, certainty, evidence_text verbatim, persona-layer shared-source count (labeled as such). Citation and fact counts live on nodes.
3. Paths view split into a follow-on package; this package ships export files (JSON + GraphML) and the reconciliation register. graph.json untouched.
Stage 1b (classification sizing under the exact precedence rules) runs next; the design doc is written from its counts.

## Stage 1B results, 2026-11-30 (precedence classification, exact)
- Rows: documented 863, compiled 953, asserted 2029, excluded cross_dataset_match 98. Total 3,943. Asserted reconciles exactly: GEDCOM-mentioning 2,019 + inferred_nlp 2 + NULL-evidence 8 = 2,029.
- Documented signals: census certainty 125; 4-digit year in evidence_text 725; record keyword only 13.
- Class x type highlights: documented spouse 684, child_of 157, parent_of 13, spouse_of 8, associated 1. Asserted is mostly child_of 1,059 + parent_of 824 (the tree layer is parentage-heavy). Compiled is evenly spread (spouse 329, parent_of 318, child_of 306).
- Pairs by strongest class: documented 528, compiled 532, asserted 1,469, excluded-only 97. Total 2,626. 58 pairs span >1 class. Family edges for the export: 2,626 - 97 = 2,529. Nodes: 1,875.
- The 8 NULL-evidence rows (ids 25294-25301) are all parent_of rows in the 11248-11252 duplicate-Lydia scaffolding cluster (Sara Ann Thompson 11248, Boen Clark 11249, Ann Clark 11250, Lydia 11251, Nancy Harmon Clark 11252, with James Clark 9336, James H Clark 10421, William Russell Wyniaco Clark 10334, Ferdinand Chief Sea Gull Clark 1687). Classified asserted; named in the export register.
- spouse_of rows (8) are the Whittington Clark 1837 distribution-account links from the Package 4 split; documented via the 1837 year signal. Correct.
- associated row 28853 (John B Hodge 2266 / Fanny Jackson): "Documented together in Probate.htm record"; documented via the probate keyword.
- cross_dataset_match samples confirm identity-match notes ("Cross-dataset entity match (78.8% confidence) between Lynn C. Jackson archive and Moors of Delaware"). Exclusion correct.
- Mitsawokett-mentioning rows: 12, landing 8 compiled / 4 documented.

## Classification limitation, stated for the design
The year signal over-captures: compiled narrative prose that mentions years (samples id 69, 112, 119 in Section 10 of the 1B output) lands in documented alongside genuine record quotations (Cott bible and baptism entries, ids 3, 5, 6, 10, 96, 97). The rule measures evidence-text character, not per-link proof. Mitigation carried into the design: every edge records documented_basis (census_certainty / record_text_year / record_text_keyword) so the subclass is visible, and the export is labeled an evidence-text classification. Tightening the rule further would require reading texts, which is Phase 3.1 (fact-level evidence grades) territory, not this package.
