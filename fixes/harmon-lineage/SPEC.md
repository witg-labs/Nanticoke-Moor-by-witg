# Harmon lineage package — SPEC (armed 2026-11-28)

Builds GMike Harmon's documented male line (Delaware Genealogy
Facebook group post, 28 Nov 2026; transcription filed at
~/workspace/genealogy-records/harmon-lineage-gmike/) into the
archive, and rebuilds profile 766 as Isaac Clinton Harmon. The
audit (audit_harmon.py, run on the live DB 2026-11-28) armed every
id below. Harness: 33/33 checks (harness_harmon.py; the harness
re-arms its spec copy from the mock it builds — the shipped JSON
keeps its live-armed ids as the record of the real run).

## Creates (5 new profiles; persons 3814 → 3819)
- Jane Harmon (Wife of William) — William's wife, m. 1666, known
  only from the lineage post. Qualified name: plain "Jane Harmon"
  is held by profile 1686 (b. 1833), a different woman.
- Comfort Harmon — Job's wife, named once in a primary record
  (St. George's register, 1772, via Wright pp. 95, 101 and
  Heinegg Record #45); her surname is blank in the register and
  "Allen" is a later attribution. No child link to Jemima is
  made: her maternity is Heinegg's "probably", not a record.
- Eunice Carmean (b. 1805) — Ephraim's wife. Qualified name:
  plain "Eunice Carmean" is held by profile 11119 (b. 1897).
- Lavina Ann Harmon (b. 20 May 1867) — Isaac Wilson's wife
  "Vina". Profile 5796 "Vina Harmon" may be her; not merged
  without evidence.
- Elizabeth Patience Harmon (b. 29 May 1895, d. 16 Mar 1996) —
  Ephraim Lincoln's wife, Clinton's mother; dates and burial
  from the Indian Mission Church record (source 79). Not the
  Elizabeth Patience Wright of profile 774 (b. abt 1847).
New sources (2): the GMike Harmon lineage post (dataset
"facebook") and Heinegg's Harmon family Record #45 (dataset
"heinegg"). Sources 2708 → 2710.

## Links (16 new relationship rows; 3927 → 3943)
Spouse: William 8862 ↔ Jane; Job 10540 ↔ Comfort; Ephraim 5808 ↔
Eunice; Isaac Wilson 5839 ↔ Lavina; Ephraim Lincoln 790 ↔
Elizabeth. Child_of: Edward I 10546 → Comfort; Emmanuel 9982 →
Edward I 10546 + Agnes 11663; Ephraim 5808 → Emmanuel 9982 +
Rachel Anne 9983; Isaac W. 5921 → Ephraim 5808 + Eunice; Ephraim
Lincoln 790 → Isaac Wilson 5839 + Lavina; Clinton 766 → Ephraim
Lincoln 790 + Elizabeth. With the pre-existing links, the chain
8862 → 2098 → 10540 → 10546 → 9982 → 5808 → 5921 → 5839 → 790 →
766 is walkable end to end.
Agnes Jackson's spouse row 26698 is re-pointed from Edward
Harmon 2098 to Edward I Harmon 10546: its own evidence text is
the 27 Nov 1788 Lewes/Cool Springs marriage, which belongs to
the grandson (b. abt 1758), not the grandfather.

## Edits to existing profiles
- 766: renamed "Clinton Harmon" → "Isaac Clinton Harmon";
  birth_info "23 Oct 1916", death_info "25 Mar 1992"; real
  Birth, Death, and Burial facts added, all cited to the Indian
  Mission Church record (source 79) already quoted on the
  profile; boilerplate facts 17147–17150 detached to the
  register; 6 → 5 facts; notes append records the identification.
- 767 (Patience Galloway): boilerplate facts 17151–17154
  detached; 5 → 1 facts. NO dates are set: the lineage post's
  26 Nov 1923 birth conflicts with a 1952 study passage
  describing a Patience Harmon as aged 57 (b. abt 1895), and
  the notes append flags both until a record decides.
- Notes appends (marker "[Harmon lineage package 2026-11-28]")
  on 766, 767, 11663, 2098, 9982, 5808, 5921, 5839, 790:
  the Agnes re-point and her two-women layering (split review
  queued), the "Robert Emanuel" = "Emmanuel L." flag, Ephraim's
  1804 vs 1806 birth conflict and the Nicey Wright spouse rows
  sitting on 790, Isaac W. 5921's known conflation (his stored
  vitals are his son's generation; second spouse link to 5920;
  WikiTree Harmon-10342 shared with 5839), and Isaac Wilson
  5839's 1863 vs 1847 birth conflict. No vitals on 5921 or 5839
  are changed here; their rebuild is a separate case.

## Gates
Pre-state counts (persons 3814, facts 25961, relationships 3927,
sources 2708, person_photos 3220), a name-collision check on all
five new names, the rename target "Isaac Clinton Harmon" free,
766's exact person row (name "Clinton Harmon", birth/death NULL),
exact fact sets on 766 [1077, 14025, 17147–17150] and 767
[1078, 17151–17154], 766's exact relationship rows (193 spouse →
767; 25366 cross_dataset_match → 1024 — gated because they are
the profile's whole stored set, per the audit; the package
changes neither row), every detach fact on its armed profile,
and the Agnes row 26698 with its exact evidence text.
Post-state: persons 3819, facts 25969, relationships 3943,
sources 2710, person_photos 3220, facts 766 = 5, 767 = 1, plus
read-backs of 766's renamed row, the re-pointed Agnes row, and
each new profile by name. Backup first, single transaction,
rollback on any gate failure, idempotent on the package marker
in Comfort's created notes.
