# ARMING REPORT: photo-detach-1

Armed read-only (`mode=ro`) from `preservation_output/genealogy_preservation.db`.

## 1. Baseline Counts
- `persons`: 3846
- `facts`: 25906
- `citations`: 35489
- `relationships`: 3920
- `sources`: 2720
- `person_photos`: 3209
- `unified_photo_catalog`: 2886
- `upc_transcription_nonempty`: 891

## 2. Armed Pointer Clears (2 rows in `unified_photo_catalog`)
- photo_id=2560: `primary_person_id=9292` (`primary_person_name='Sarah Wright'`) -> `NULL`
- photo_id=1166: `primary_person_id=5887` (`primary_person_name='Amos Hall'`) -> `NULL`

## 3. Armed `person_photos` Links to Detach (44 rows)

| # | row_id | person_id | photo_id | is_primary | confidence_score | ruling_source |
|---|---:|---:|---:|---:|---:|---|
| 1 | 207642 | 2418 | 106 | 1 | 1.0 | packet 1 2026-12-04 |
| 2 | 206786 | 4646 | 631 | 0 | 1.0 | packet 1 2026-12-04 |
| 3 | 207054 | 3247 | 919 | 0 | 1.0 | packet 1 2026-12-04 |
| 4 | 207456 | 4885 | 919 | 0 | 1.0 | packet 1 2026-12-04 |
| 5 | 205613 | 787 | 1356 | 1 | 1.0 | packet 1 2026-12-04 |
| 6 | 207635 | 3722 | 1413 | 1 | 1.0 | packet 1 2026-12-04 |
| 7 | 206679 | 7062 | 2084 | 0 | 1.0 | packet 1 2026-12-04 |
| 8 | 206729 | 2350 | 2261 | 1 | 1.0 | packet 1 2026-12-04 |
| 9 | 205415 | 9292 | 2560 | 0 | 1.0 | packet 1 2026-12-04 |
| 10 | 207407 | 4682 | 721 | 0 | 1.0 | packet 1 2026-12-04 |
| 11 | 205370 | 2638 | 797 | 1 | 1.0 | packet 1 2026-12-04 |
| 12 | 206319 | 10690 | 839 | 0 | 1.0 | packet 1 2026-12-04 |
| 13 | 205786 | 11219 | 1754 | 1 | 1.0 | packet 1 2026-12-04 |
| 14 | 206308 | 11223 | 2084 | 0 | 1.0 | packet 1 2026-12-04 |
| 15 | 206383 | 6686 | 1834 | 0 | 1.0 | packet 1 2026-12-04 |
| 16 | 207270 | 4960 | 629 | 1 | 1.0 | packet 1 2026-12-04 |
| 17 | 207543 | 8632 | 629 | 1 | 1.0 | packet 1 2026-12-04 |
| 18 | 204939 | 10619 | 643 | 0 | 1.0 | packet 1 2026-12-04 |
| 19 | 205389 | 6096 | 643 | 0 | 1.0 | packet 1 2026-12-04 |
| 20 | 207304 | 8519 | 643 | 0 | 1.0 | packet 1 2026-12-04 |
| 21 | 207668 | 4680 | 721 | 0 | 1.0 | packet 1 2026-12-04 |
| 22 | 205197 | 5525 | 880 | 0 | 1.0 | packet 1 2026-12-04 |
| 23 | 207537 | 5405 | 880 | 0 | 1.0 | packet 1 2026-12-04 |
| 24 | 206041 | 5534 | 904 | 0 | 1.0 | packet 1 2026-12-04 |
| 25 | 206526 | 6580 | 1099 | 1 | 1.0 | packet 1 2026-12-04 |
| 26 | 207239 | 5699 | 1099 | 1 | 1.0 | packet 1 2026-12-04 |
| 27 | 206381 | 8913 | 1166 | 1 | 1.0 | packet 1 2026-12-04 |
| 28 | 206693 | 8914 | 1166 | 1 | 1.0 | packet 1 2026-12-04 |
| 29 | 206900 | 5887 | 1166 | 0 | 1.0 | packet 1 2026-12-04 |
| 30 | 205979 | 5921 | 1211 | 0 | 1.0 | packet 1 2026-12-04 |
| 31 | 206614 | 5839 | 1211 | 0 | 1.0 | packet 1 2026-12-04 |
| 32 | 206941 | 9726 | 1211 | 0 | 1.0 | packet 1 2026-12-04 |
| 33 | 205921 | 5921 | 1221 | 0 | 1.0 | packet 1 2026-12-04 |
| 34 | 206563 | 5839 | 1221 | 0 | 1.0 | packet 1 2026-12-04 |
| 35 | 206895 | 9726 | 1221 | 0 | 1.0 | packet 1 2026-12-04 |
| 36 | 205886 | 6117 | 1263 | 0 | 1.0 | packet 1 2026-12-04 |
| 37 | 205360 | 4861 | 1292 | 0 | 1.0 | packet 1 2026-12-04 |
| 38 | 205383 | 9967 | 1324 | 1 | 1.0 | packet 1 2026-12-04 |
| 39 | 205611 | 6130 | 1324 | 1 | 1.0 | packet 1 2026-12-04 |
| 40 | 208319 | 6156 | 1329 | 1 | 1.0 | packet 1 2026-12-04 |
| 41 | 205841 | 8609 | 688 | 1 | 1.0 | ruled 2026-12-02 |
| 42 | 207232 | 8609 | 690 | 0 | 1.0 | ruled 2026-12-02 |
| 43 | 206775 | 132 | 366 | 1 | 1.0 | ruled 2026-12-03 |
| 44 | 207434 | 132 | 367 | 0 | 1.0 | ruled 2026-12-03 |

## 4. Affected Profiles (39 profiles; 7 left with 0 photos: [132, 2350, 2638, 3722, 8609, 8913, 8914])

Ordering for `photos[0]`: exporter tier (`studio_portrait`/`individual_portrait` -> `photograph` -> `contains_face=1` -> other), then `is_primary DESC`, then `photo_id ASC`.

| person_id | name | bio_fingerprint | remaining_photos_ordered | post_photos_0 | primary_detached |
|---:|---|---|---|---|---|
| 132 | Lethia Harriett Coker | `e861eb0e06fe2104...` | ZERO PHOTOS (none) | NONE (0 photos) | True |
| 787 | Ann Wright | `fbf37686b228f32b...` | 1357, 1434, 2543 | 1357 | True |
| 2350 | Hester Dean | `afcaf3f544623731...` | ZERO PHOTOS (none) | NONE (0 photos) | True |
| 2418 | Elizabeth Wright | `0e491d3b59306776...` | 3275, 3276 | 3275 | True |
| 2638 | Elsie M Durham | `13b677e64ea61dcd...` | ZERO PHOTOS (none) | NONE (0 photos) | True |
| 3247 | William McKinley Durham | `7f6c557497c58cdb...` | 776, 879, 925, 926, 928, 2164 | 776 | False |
| 3722 | Franklin Johnson | `b1689942019eca78...` | ZERO PHOTOS (none) | NONE (0 photos) | True |
| 4646 | Libby Davis | `d25a86a8ec16c62a...` | 629, 649, 651, 660 | 629 | False |
| 4680 | Almira Wilson Dean | `61dd8c7ba71d121e...` | 672, 710, 723, 724, 797, 1258 | 672 | False |
| 4682 | Robert Bernard Jack Dean | `6c066b842c52b2a6...` | 720, 3239, 3240 | 720 | False |
| 4861 | Hunter Davis | `cdbecdc457398e1e...` | 1290 | 1290 | False |
| 4885 | William Anthony Janice Durham | `006e0064d2d04865...` | 776, 879, 925, 926, 928, 2164 | 776 | False |
| 4960 | Robert Nehemiah Davis Sr | `a4dc2b2ff4334947...` | 648, 649, 651, 653, 655, 658, 659, 660, 663, 699 | 648 | True |
| 5405 | Gertrude Ridgeway Durham | `c2a36eddc1349efc...` | 831, 833, 835, 862, 1075 | 831 | False |
| 5525 | Gertrude Gertie Durham | `37605a53254667c2...` | 831, 833, 835, 862, 1075 | 831 | False |
| 5534 | Allen Durham | `419fa6d9800b4de0...` | 772, 794, 900, 902, 867 | 772 | False |
| 5699 | Jean Mosley Hall | `0e7ec483dacaa6d0...` | 1100, 1101, 1103 | 1100 | True |
| 5839 | Isaac Wilson Harmon | `0cc22a1e4a5e5e3f...` | 1185, 1188, 1197 | 1185 | False |
| 5887 | Amos Hall | `bf0f42bd9913dd06...` | 1094, 1096, 1102, 1390, 1639 | 1094 | False |
| 5921 | Isaac Wilson Willie Harmon | `d6b7d7eabf554c58...` | 1185, 1188, 1197 | 1185 | False |
| 6096 | Edward Davis | `c1d4613fff36ff22...` | 638, 642, 676, 690 | 638 | False |
| 6117 | Donald Hitchens | `f219c069521accc8...` | 1260, 1261, 1960, 1262 | 1260 | False |
| 6130 | Gladys Harmon Jackson | `4448ded536c0f829...` | 1341, 1352, 1856 | 1341 | True |
| 6156 | Ellen Perkins Jackson | `0cf08f8c2ff2d3e5...` | 1333, 1856 | 1333 | True |
| 6580 | Clara Jean Hall | `b3f55acad38ddfe8...` | 1100, 1101, 1103 | 1100 | True |
| 6686 | Lulu Durham Mosley | `05325ba24d41d628...` | 1665, 1679, 1719, 1721, 1784, 1786, 1790, 1793, 1827 | 1665 | False |
| 7062 | William Thomas Reed | `16ac1f149a073abc...` | 2083 | 2083 | False |
| 8519 | JAMES Davis | `615e0483456a0d3f...` | 638, 640, 642, 676, 690, 3406 | 638 | False |
| 8609 | William Wesley Davis Sr | `3ed79a819b7f9ccf...` | ZERO PHOTOS (none) | NONE (0 photos) | True |
| 8632 | Robert Henry Davis | `46a0de636de0a060...` | 648, 649, 651, 653, 655, 658, 659, 660, 663, 699 | 648 | True |
| 8913 | Amos Edward Harmon Sr | `61fd191f59621c1b...` | ZERO PHOTOS (none) | NONE (0 photos) | True |
| 8914 | Amos E Harmon Jr | `b178fc0583b4a0e0...` | ZERO PHOTOS (none) | NONE (0 photos) | True |
| 9292 | Sarah Wright | `c7ba410f5e867192...` | 2536, 3172 | 2536 | False |
| 9726 | Isaac Willis Harmon | `ede59b54e8e321b1...` | 1185, 1188, 1197 | 1185 | False |
| 9967 | Gladys Mae Jackson | `f64aee48f71196aa...` | 1341, 1352, 1856 | 1341 | True |
| 10619 | James Edward Ned Davis | `8c199b9ec6642c9a...` | 638, 640, 642, 676, 690 | 638 | False |
| 10690 | James Durham | `4cdd56238fa996bd...` | 382, 837 | 382 | False |
| 11219 | Mae Mosley | `afa78958f58aeda2...` | 1765 | 1765 | True |
| 11223 | William H. Reed | `b342527a3682c584...` | 2083 | 2083 | False |
