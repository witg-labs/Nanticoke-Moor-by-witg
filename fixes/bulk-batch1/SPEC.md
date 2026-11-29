# Bulk Phase 2 Batch 1 split package — SPEC (armed 2026-11-29)

Five conflation splits from the Bulk Accuracy Ruling Sheet,
Section 1 (profiles 135, 2470, 4906, 7356, 14), plus the
Section 3 combined ruling for the "Burt Schroeder" marriage
artifact on 135. Jequan Davis approved the whole ruling sheet
as recommended on 2026-11-28, including the TENTATIVE 4906
line. Case files: BULK_ACCURACY_PHASE1_CASES.md. The audit
(audit_bulk1.py) re-dumps the full live state; every id in the
package JSON was armed from the live-DB audit excerpts of
2026-11-29 (post-Ep9 counts: persons 3819, facts 25972,
citations 35587, relationships 3943, sources 2712,
person_photos 3220). Harness: harness_bulk1.py (the harness
re-arms its spec copy from the mock it builds — the shipped
JSON keeps its live-armed ids as the record of the real run).

Prevention rule binds throughout: no fact stays on or moves
to a profile unless a citation on it quotes text matching
that profile's own life. Boilerplate citations quoting neither
life are marked SUPERSEDED in place or detached to the
register with their fact, per the case files.

## The five splits (persons 3819 → 3824)

- **135 Donald Coker** keeps the 1924–2015 man (m. Harriett
  Morgan, spouse row 34): facts 247, 248, 249, 12870, 16360,
  16361, 16362 and both photos (480 primary, 482). The
  1950–2021 man (facts 3314, 3315, 3316, from the Cheswold
  School page, source 222, no quoted evidence on any
  citation) becomes **Donald Coker (1950-2021)**. Qualified
  name: plain "Donald Coker" stays with 135.
- **2470 Mary C. Simmons Wright** keeps the 1792–1888 woman:
  the triplicated fact sets 1998–2000, 2011–2013, 2384–2386
  (deduplication is a separate matter, not this package),
  marriage 11933, burial 18507, census 18508, the GEDCOM
  child_of rows 2853/2854 (unassignable between the women;
  they stay with the retained profile), and photos 2651
  (primary) and 2652, the 1843 indenture pages. The
  1950–2000 woman (facts 7343, 7344, 7345, Wright Brothers
  Ontario page, source 610, no quoted evidence) becomes
  **Mary Wright** (plain name free in the archive; the
  "Simmons" maiden name is not carried — it belongs to the
  earlier woman's identity).
- **4906 Donald Marvin Durham** keeps the 1933–2006 man:
  facts 4238, 4239, 4240, 20925, 20926, 20927 and photo 790.
  The 1914–1987 set (facts 4664, 4665, 4666, from the
  DurhamWilliamT&Mamie page, source 315) becomes **Donald
  Marvin Durham (1914-1987)**. TENTATIVE line, approved as
  recommended: the case file's caution (both sets claim
  death at age 72; the second set may be a garbled duplicate)
  is recorded verbatim in the new profile's notes.
- **7356 Frederick Seeney** keeps Frederick H. Seeney,
  husband of Hester Dean (spouse row 28852): facts 959 and
  6811 (the two Name facts), the Document Mentions 13213,
  13549, 14079 (which quote the adult Forest Grove founder),
  and photo 2260. The 1972–2006 man (facts 6763, 6764, 6765
  plus burial 23656, SS-5 23657, marriage 23658) becomes
  **Frederick Seeney (1972-2006)**. The husband's own birth
  and death dates are documented nowhere on the profile, so
  the person-row update sets birth_info and death_info to
  "unknown" (and repairs the parser-fragment name parts
  "Front:"/"Frederick"). The "spouse" rows 30994/30995 to
  Harold Seeney (7357) were reviewed under the ruling as a
  likely relationship-type error and are left in place,
  flagged in 7356's notes append, pending a separate ruling.
- **14 Obediah Cott** keeps the 1845–1915 man (the life the
  person row carries): facts 19, 20, 21, burial 16178,
  census 16179, marriage 16180. The boy who died 25 Jul 1848
  becomes **Obediah Cott (1831-1848)**, taking Name fact
  11237, Document Mention 13075 (its citation lists him
  among John D. Cott's children as b. 5 Jan 1831,
  d. 25 Jul 1848 — the source of his birth date), Death
  fact 15961 (quotes the Bible directly), and the child_of
  link to John Wesley Cott (12): relationship row 6 is
  re-pointed (person_a_id) and its stored reciprocal
  parent_of row 29559 with it (person_b_id).

## Detached to the unassigned-evidence register

Recorded in full (rows + citations) in
unassigned_evidence_register.json at run time; deleted from
the live tables only after recording.

- Fact 11700 (135) and spouse rows 28888/28889 (135 ↔ Burt
  Schroeder 11873) — Section 3 combined ruling: the value
  text is a Carter/Hopewell page snippet dated 30 Oct 1967;
  it fits neither Donald Coker.
- Fact 12112 (4906) and spouse rows 29168/29169 (4906 ↔
  Sarah V. Durham 2372) — the value text quotes an "Elmira"
  death in Cheswold on 18 Jan 1922; it fits neither Donald
  Marvin Durham.
- Facts 960, 961, 6812, 6813 (7356) — the duplicated 1880
  birth / 1889 death pairs describe a child who died aged
  8–9 and cannot be Hester Dean's husband. Their chart
  citations quote the adult couple's caption; the
  vital-records citations on 960/961 are mismatched
  boilerplate stating the 1972 man's dates.
- Photo 3171 (person_photos row 208065, from 2470) — a 1943
  Philadelphia death certificate fitting neither Mary
  (d. 1888; d. 2000). The person_photos row is deleted and
  both catalog rows are recorded; if
  unified_photo_catalog.primary_person_id points at 2470 it
  is cleared to NULL (the apply checks the column's
  nullability before changing anything and aborts if it
  cannot be cleared).

Facts 25972 → 25966 (−6), citations 35587 → 35577 (−10, the
detached facts' citations), relationships 3943 → 3939 (−4),
person_photos 3220 → 3219 (−1), sources unchanged at 2712.

## Marked SUPERSEDED in place

Citations 20 and 21 (on 14's Birth fact 20 and Death fact
21): the quoted Bible passage records the 1848 boy's death,
not the 1845–1915 man's birth or death. Each gains the
marker "[Marked SUPERSEDED by bulk-batch1 package
2026-11-29: …]" appended to its evidence_text. The
vital-records citations on the same facts, which state this
man's own dates, are untouched. Citation 19 (Name fact) is
not marked: the name itself is common to both boys.

## Gates

Pre-state: global counts (3819 / 25972 / 35587 / 3943 / 2712
/ 3220); name-collision check on all five new names; each
split profile's exact person row (name, birth_info,
death_info), exact fact set, exact relationship rows (ids,
endpoints, types — read from the live audit, both directions,
because storage is not uniform: 135's Burt Schroeder link is a
reciprocal pair, 4906's Sarah link is a reciprocal pair,
2470's child_of rows are single, 14's parent link carries a
stored parent_of reciprocal), and exact person_photos rows;
every detach fact on its armed profile; every detach,
repoint, supersede and photo-detach target by id.
Post-state: global counts (3824 / 25966 / 35577 / 3939 /
2712 / 3219); each retained profile's fact set equals its
keep set and each new profile's equals its move set; each
new profile read back by name; profile 14 has zero
relationship rows left and the new Cott profile holds
exactly the re-pointed child_of/parent_of pair; relationship
row counts on 135 (1), 2470 (2), 4906 (0), 7356 (3); the
SUPERSEDED markers present on citations 20/21; 7356's person
row reads ("Frederick Seeney", "unknown", "unknown");
PRAGMA integrity_check. Backup first, single transaction,
rollback on any gate failure, idempotent on the
created-by marker in the new profiles' notes (a partial
application aborts rather than resuming). The apply then
runs the pipeline export (export_static_build_for_vercel.py
at the repo root, or pipeline/export/…).

## Disagreements between the audit excerpts and the case files

None on fact assignment. Two places where the case file and
the ruling sheet refine the bare audit data are recorded in
the package: (1) 7356's fact 6811 (Name, "Frederick H.
Seeney") is not part of the detached birth/death pairs and
stays with the husband; (2) 14's Document Mention 13075 is
assigned to the 1831–1848 boy, whose birth date it alone
documents.
