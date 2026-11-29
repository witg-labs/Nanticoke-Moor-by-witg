# Wright line package — DRAFT SPEC (UNARMED, pending the live audit)

Status: **UNARMED.** Nothing in this spec is gated or runnable.
audit_wright.py runs on the live DB first; every id, count, and
pre-state below gets armed from its output before a package JSON,
apply script, or harness is written. Prepared 2026-11-29.

## Why this package exists

The Wright line check (2026-11-28; research report:
~/workspace/genealogy-records/harmon-lineage-gmike/
wright-line-check-2026-11-28.md) established a SECOND documented
line between Jequan Davis and Isaac Clinton Harmon (766), through
Clinton's mother Elizabeth Patience (Wright) Harmon (12036,
created by the Harmon lineage package, PR #61). Verdict:
DOCUMENTED at the compiled-source level. No archive relationship
currently encodes any link of this path; 12036 has no parent
links, and Horace E. Wright and Warren Talbert Wright have no
linked profiles. This package encodes the path.

Common ancestors: **David W. Wright (25 May 1846 – 30 Oct 1913)**
and **Emily C. Johnson (6 Nov 1845 – 12 May 1921)** of Millsboro;
above them **Warren Wright (17 Aug 1803 – 25 Oct 1865)** and
**Maria Sockum (1 Mar 1808 – 18 Oct 1881)**; above them
**Nicholas Wright (b. abt 1780)** and **Mary Wright**
(m. 21 Nov 1799).

The two chains, as stated link by link in the Mitsawokett PAF
genealogies (Nicholas Wright PAF, Whittington Johnson PAF,
Aminidab Handsor PAF, which agree with each other):

- Clinton's side: David W. Wright → Warren Talbert Wright →
  Elizabeth Patience Wright (12036) → Isaac Clinton Harmon (766).
- Jequan's side: David W. Wright → Agnes V. Wright →
  Horace E. Wright (17 Nov 1892 – 1994; son of Harvey Morris and
  Agnes V., carried his mother's surname; NO archive profile) →
  Agnes Beatrice Wright (9964) → William Edward Jackson Sr
  (12019) → Jequan's Jackson line.

## Evidence standard (binding on every item below)

- Every link rests on the Mitsawokett PAF genealogies: a
  secondary compiled source, credited as its own source, never
  merged with Lynn C. Jackson's research or Jequan's own
  primary-record research, and never a terminal citation.
- Every relationship's evidence_text quotes the PAF statement it
  rests on, and every touched profile carries a notes flag that
  the link is compiled-level, not primary-record proof.
- The prevention rule applies in full: no fact or link attaches
  to a profile unless its citation quotes text matching that
  profile's own life.
- Settling records, named here as future closers (NOT pulled by
  this package): Horace E. Wright's 1994 Delaware death
  certificate; Warren Talbert Wright's death certificate;
  David W. Wright's 1880 census household; Warren Talbert
  Wright's 1900/1910 census households; Agnes V. (Wright)
  Morris's death record; the 26 Feb 1913 Sussex County marriage
  record of Horace E. Wright and Arabella B. Morris.

## Planned scope (ALL items gated on the audit)

### 1. New profiles — create only those the audit shows absent
Candidates, with the dates the compilation gives:
- David W. Wright (25 May 1846 – 30 Oct 1913), if no sound
  profile exists. The audit must rule on two traps first:
  profile 493 "David Wright Emily Johnson" is a garbled merge
  (its Find a Grave link is a David Johnson) and is NOT this
  man; nothing attaches to 493 on this package's say-so.
- Emily C. Johnson (6 Nov 1845 – 12 May 1921). Candidate already
  in the archive: 7941 "Emily C. Johnson Wright," unlinked and
  carrying conflicting junk facts (a 12 Jun 1904 marriage that
  belongs elsewhere; death Jul 1922 vs the compilation's
  12 May 1921). If the audit confirms 7941 is her, the package
  links her as-is; cleaning her facts is NOT in this package
  unless separately ruled.
- Warren Talbert Wright (dates not given in the research
  report). Candidate: 7989 "Talbert Wright" (d. 1965), unlinked.
  The audit's dump of 7989 decides whether he is linked as
  Warren Talbert or a new profile is created; the identification
  is not asserted in advance.
- Agnes V. Wright (dates not given in the research report).
  Candidate: 10538 "Agnes V Wright" (b. Feb 1876, m. George
  Harvey Morris), which the report calls plausible but unlinked
  and unproven. Same rule as 7989: the audit decides, nothing is
  asserted in advance.
- Horace E. Wright (17 Nov 1892 – 1994). The report states no
  archive profile exists; the audit's name searches confirm.
- Anchor profiles, only if absent AND needed to carry the
  chain above David W.: Warren Wright (17 Aug 1803 –
  25 Oct 1865), Maria Sockum (1 Mar 1808 – 18 Oct 1881),
  Nicholas Wright (b. abt 1780), Mary Wright. If the audit shows
  sound profiles already present, link to them instead.

### 2. child_of links (single rows, person_a = child)
- 12036 → Warren Talbert Wright; and → his wife, ONLY if she is
  identified (see Open items: the research report does not name
  her, so the maternal link waits).
- Warren Talbert Wright → David W. Wright + Emily C. Johnson.
- Agnes V. Wright → David W. Wright + Emily C. Johnson.
- Horace E. Wright → Agnes V. Wright; and → Harvey Morris, if
  the audit shows a sound Harvey Morris profile exists.
- 9964 → Horace E. Wright + 9963, only if the audit shows those
  links absent (9964 is currently child_of 9963 with no father
  recorded).
- Anchor links if section 1 creates or identifies them:
  David W. Wright → Warren Wright + Maria Sockum;
  Warren Wright → Nicholas Wright + Mary Wright.

### 3. spouse links
- David W. Wright ↔ Emily C. Johnson.
- Warren Talbert Wright ↔ his wife, only if identified.
- Horace E. Wright ↔ 9963 (Arabella), if the audit shows the
  link absent.
- Anchor spouses if section 1 applies: Warren Wright ↔ Maria
  Sockum; Nicholas Wright ↔ Mary Wright.

### 4. SEPARATE GATED ITEM — the 9963 Arabella correction
**Not part of the link work above. Do not arm without Jequan's
ruling on the name treatment.**
Profile 9963 names her "Arabella B. Wright" and treats Wright as
her birth name. On the compiled pages she was born **Arabella B.
Morris** ("Arrie," b. 1894 – 1976), daughter of John Wingate
Morris and Sarah Adeline Hanzer; Wright is her married name
(m. Horace E. Wright, 26 Feb 1913). The correction (maiden_name
Morris, display-name treatment, and child_of links to her
parents) needs Jequan's ruling first because it renames a
profile his Jackson line hangs from. The audit dumps 9963 in
full and must establish who 9936 is (the report ties 9936 to
this family; whether 9936 is Sarah Adeline Hanzer herself is
one of the things the audit settles).

### 5. Notes flags
Each profile created or linked by sections 1–3 gets an
append-only, marker-idempotent notes flag: the link rests on the
Mitsawokett PAF genealogies (compiled level), the settling
records are named, and the flag carries the package marker and
date, following the Harmon lineage package's pattern.

## Open items the research report leaves unresolved
- Warren Talbert Wright's wife is not named in the report, so
  12036's maternal link and the Warren Talbert spouse link wait
  on identifying her.
- Warren Talbert Wright's and Agnes V. Wright's dates are not
  given in the report at all; any new profile for them carries
  only what a cited source states.
- The identifications 7989 = Warren Talbert Wright and
  10538 = Agnes V. Wright are candidates, not findings; the
  audit dumps decide, and a mismatch means a new profile, never
  a forced fit.
- 7941's conflicting facts (death Jul 1922 vs 12 May 1921; the
  stray 1904 marriage) stay untouched unless separately ruled.
- 493's garbled merge is its own case, not this package's.
- Emily C. Johnson's own parentage (Whittington Johnson and
  Ann Rust Norwood, per the report) is out of scope here; this
  package's chains start at David W. + Emily and anchor upward
  only on the Wright side.
- Lydia Ann Wright (410) is NOT part of this family (report:
  NOT FOUND) and is not touched.

## Audit (audit_wright.py, read-only)
Dumps: counts for persons, facts, citations, relationships,
sources, person_photos, plus max person_id and max source_id;
schema NOT NULL/defaults for persons, facts, citations, sources,
relationships; full person row + all facts with citations + all
relationships (both directions) for 12036, 9964, 9963, 10725,
12019, 9936, 766, 790, plus the report's candidates 10538, 7989,
7941, 493, 774; name searches for '%David%Wright%',
'%Warren%Wright%', '%Talbert%', '%Horace%Wright%',
'%Agnes%Wright%', '%Emily%Johnson%', '%Emily%Wright%',
'%Nicholas%Wright%', '%Maria%Sockum%', '%Harvey%Morris%',
'%Arabella%', '%John Wingate Morris%'; a relationships dump for
every additional person those searches surface; candidate source
searches for '%wright%', '%Wright%', '%paf%', '%PAF%',
'%Nicholas%', '%Whittington%', '%Handsor%'.

## Process after the audit returns
Arm this spec from the audit output (exact pre-state rows, fact
sets, and relationship rows for every touched profile; expected
post-state counts derived from the audited pre-state), then
build the package JSON, apply script, and harness on the
Harmon/Carney pattern: backup first, single transaction,
stop-on-surprise gates, harness named harness_wright.py with
its mock expectations re-armed from the mock. PC run, verify
from origin, PR with all check runs green, merge, live verify.
