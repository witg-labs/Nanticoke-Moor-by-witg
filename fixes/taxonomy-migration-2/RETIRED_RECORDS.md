# RETIRED RECORDS — taxonomy-migration-2

The human record of every catalog record deleted by taxonomy-migration-2, preserved verbatim from the live database as armed by the migration-2 arming audit (AUDIT_OUTPUT_migration2_arming.txt, post-migration-1 state). Nothing in this register was edited or summarized: each section carries the record's full unified_photo_catalog row, its full photo_catalog row, its person_photos rows, and its auxiliary-table rows (document_records, photo_surnames, face_embeddings, tombstone_cemetery_links), exactly as they stood before the apply.

Dispositions: REMOVED = ruling R1 (2026-12-03, screen captures removed from the catalog). RETIRED BY MERGE = ruling R3 (2026-12-03, duplicate images of the same page merge into one record; the better scan survives and all person links re-point to it). Photos 2903 and 2905 are NOT in this register: ruling M3 (2026-12-04) keeps both.

## Part 1: Removals (ruling R1) — 9 records

### Photo 295 — REMOVED (R1)

Image file (git rm in the migration PR): `assets/archive_media/people/Carney_Seth_Abdul_Hakim_1.jpg`

unified_photo_catalog row:
```json
{
 "approximate_year": "2007",
 "asset_type": "photograph",
 "canonical_photo_id": 295,
 "category": "people",
 "confidence_score": 1.0,
 "contains_face": 1,
 "created_at": "2026-09-02 22:11:52",
 "dataset_source": "mitsawokett",
 "dates_mentioned": "[\"2007\"]",
 "dedup_type": "canonical",
 "document_type": "document_page",
 "duplicate_cluster_id": null,
 "face_context": "embedded_photo",
 "file_size_bytes": 26792,
 "flag_for_human_review": 0,
 "given_names": "Seth Abdul Hakim 1",
 "is_primary_copy": 1,
 "local_image_path": "assets/archive_media/people/Carney_Seth_Abdul_Hakim_1.jpg",
 "mime_type": "image/jpeg",
 "normalized_filename": "Carney_Seth_Abdul_Hakim_1.jpg",
 "original_filename": "mitsawokett_CarneySethAbdulHakim1.jpg",
 "photo_id": 295,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "photos",
 "sha256_hash": "f5cee9a37f311d6d024ef8c9be138677bd2c82fda4893a743595631c0f62c4d1",
 "source_url": "",
 "subject_names": "Seth Abdul Hakim 1 Carney",
 "subtype": "historical_portrait",
 "surname": "Carney",
 "transcription": "Text: \"ISLAMIC HOUSE OF WISDOM / Login | Register / SITE SEARCH / 1995\" (seal text: \"ISLAMIC HOUSE OF WISDOM 1995\", with Arabic script)."
}
```

photo_catalog row:
```json
{
 "approximate_year": "2007",
 "asset_type": "photograph",
 "confidence_score": 1.0,
 "contains_face": 0,
 "dataset_source": "mitsawokett",
 "dates_mentioned": null,
 "document_type": "portrait",
 "extracted_entities": null,
 "face_context": "none",
 "flag_for_human_review": 0,
 "local_image_path": "assets/archive_media/people/Carney_Seth_Abdul_Hakim_1.jpg",
 "location": null,
 "maiden_name": null,
 "married_surname": "Carney",
 "media_type": "photos",
 "photo_id": 295,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "photos",
 "source_url": "",
 "subject_names": "Seth Abdul Hakim 1 Carney",
 "subtype": "historical_portrait",
 "title_or_caption": "Carney_Seth_Abdul_Hakim_1.jpg",
 "transcript": "Text: \"ISLAMIC HOUSE OF WISDOM / Login | Register / SITE SEARCH / 1995\" (seal text: \"ISLAMIC HOUSE OF WISDOM 1995\", with Arabic script).",
 "transcription_confidence": null
}
```

person_photos rows: []

Auxiliary rows (deleted with the record):
```json
{
 "document_records": [],
 "face_embeddings": [
  {
   "engine": "pil_fallback",
   "face_index": 0,
   "id": 278,
   "person_id": null,
   "person_name": "Carney",
   "photo_id": 295
  }
 ],
 "photo_surnames": [
  {
   "is_primary": 1,
   "photo_id": 295,
   "surname": "Carney"
  }
 ],
 "tombstone_cemetery_links": []
}
```

### Photo 296 — REMOVED (R1)

Image file (git rm in the migration PR): `assets/archive_media/people/Carney_Seth_Abdul_Hakim_2.jpg`

unified_photo_catalog row:
```json
{
 "approximate_year": "2007",
 "asset_type": "photograph",
 "canonical_photo_id": 296,
 "category": "people",
 "confidence_score": 1.0,
 "contains_face": 1,
 "created_at": "2026-09-02 22:11:52",
 "dataset_source": "mitsawokett",
 "dates_mentioned": "[\"2007\"]",
 "dedup_type": "canonical",
 "document_type": "document_page",
 "duplicate_cluster_id": null,
 "face_context": "embedded_photo",
 "file_size_bytes": 49111,
 "flag_for_human_review": 0,
 "given_names": "Seth Abdul Hakim 2",
 "is_primary_copy": 1,
 "local_image_path": "assets/archive_media/people/Carney_Seth_Abdul_Hakim_2.jpg",
 "mime_type": "image/jpeg",
 "normalized_filename": "Carney_Seth_Abdul_Hakim_2.jpg",
 "original_filename": "mitsawokett_CarneySethAbdulHakim2.jpg",
 "photo_id": 296,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "photos",
 "sha256_hash": "7e3454237ebe1c9e27ae1ef6708c0efcce93acdd1935ad959c128016e492d710",
 "source_url": "",
 "subject_names": "Seth Abdul Hakim 2 Carney",
 "subtype": "historical_portrait",
 "surname": "Carney",
 "transcription": "Text: \"In the Name of God / Assalamu Alaykum, / A Memorial Service will be held in the honor of our late and beloved, Sheikh Abdul Hakim Carney, on Thursday July 19, 2007 at 8:00pm in the Islamic House of Wisdom. / We ask the Almighty God to bless his soul and welcome him to His Heaven. Amen / Islamic House of Wisdom / 22575 Ann Arbor Trail, Dearborn Heights, MI 48127 / Tel: (313) 359-1221 / www.ihwonline.com\" (the announcement is headed by the IHOW masthead: \"Islamic House of Wisdom — Dearborn Heights, Michigan\")."
}
```

photo_catalog row:
```json
{
 "approximate_year": "2007",
 "asset_type": "photograph",
 "confidence_score": 1.0,
 "contains_face": 0,
 "dataset_source": "mitsawokett",
 "dates_mentioned": null,
 "document_type": "portrait",
 "extracted_entities": null,
 "face_context": "none",
 "flag_for_human_review": 0,
 "local_image_path": "assets/archive_media/people/Carney_Seth_Abdul_Hakim_2.jpg",
 "location": null,
 "maiden_name": null,
 "married_surname": "Carney",
 "media_type": "photos",
 "photo_id": 296,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "photos",
 "source_url": "",
 "subject_names": "Seth Abdul Hakim 2 Carney",
 "subtype": "historical_portrait",
 "title_or_caption": "Carney_Seth_Abdul_Hakim_2.jpg",
 "transcript": "Text: \"In the Name of God / Assalamu Alaykum, / A Memorial Service will be held in the honor of our late and beloved, Sheikh Abdul Hakim Carney, on Thursday July 19, 2007 at 8:00pm in the Islamic House of Wisdom. / We ask the Almighty God to bless his soul and welcome him to His Heaven. Amen / Islamic House of Wisdom / 22575 Ann Arbor Trail, Dearborn Heights, MI 48127 / Tel: (313) 359-1221 / www.ihwonline.com\" (the announcement is headed by the IHOW masthead: \"Islamic House of Wisdom — Dearborn Heights, Michigan\").",
 "transcription_confidence": null
}
```

person_photos rows: []

Auxiliary rows (deleted with the record):
```json
{
 "document_records": [],
 "face_embeddings": [
  {
   "engine": "pil_fallback",
   "face_index": 0,
   "id": 279,
   "person_id": null,
   "person_name": "Carney",
   "photo_id": 296
  }
 ],
 "photo_surnames": [
  {
   "is_primary": 1,
   "photo_id": 296,
   "surname": "Carney"
  }
 ],
 "tombstone_cemetery_links": []
}
```

### Photo 1000 — REMOVED (R1)

Image file (git rm in the migration PR): `assets/archive_media/people/Free_Find_Glendon_Loatman_1.jpg`

unified_photo_catalog row:
```json
{
 "approximate_year": null,
 "asset_type": "photograph",
 "canonical_photo_id": 1000,
 "category": "people",
 "confidence_score": 1.0,
 "contains_face": 0,
 "created_at": "2026-09-02 22:11:52",
 "dataset_source": "mitsawokett",
 "dates_mentioned": "[]",
 "dedup_type": "canonical",
 "document_type": "historical_document",
 "duplicate_cluster_id": null,
 "face_context": "none",
 "file_size_bytes": 55457,
 "flag_for_human_review": 0,
 "given_names": "Find Glendon Loatman 1",
 "is_primary_copy": 1,
 "local_image_path": "assets/archive_media/people/Free_Find_Glendon_Loatman_1.jpg",
 "mime_type": "image/jpeg",
 "normalized_filename": "Free_Find_Glendon_Loatman_1.jpg",
 "original_filename": "mitsawokett_FreeFind--GlendonLoatman1.jpg",
 "photo_id": 1000,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "photos",
 "sha256_hash": "21daf34ee5b4d7e0142089f45c50977dff0a0555ac84acd06f0684b893e54e76",
 "source_url": null,
 "subject_names": "Free Find Glendon Loatman",
 "subtype": "historical_portrait",
 "surname": "Free",
 "transcription": "Search sponsors. add search to your site. Top 10 Web Sites for Information about \"glendonloatman\" — For your convenience, we've gathered hundreds of Web Sites Offering information about \"glendonloatman\" and ranked them according to relevancy. Looking For glendonloatman — Find glendonloatman and more at HotBot Search. HotBot - Search Smarter! glendonloatman in the Free Online Encyclopedia — Read about glendonloatman in the free online encyclopedia and dictionary. Over 600,000 articles on any topic.\nSearch Results powered by FreeFind.com. Did you mean: Glendon. index | site map | search tips | advanced search. << Prev | Next >> [query box:] GLENDONloatman [Search] Match ALL words.\nNo pages were found that match your query. Please check the search tips and try another search."
}
```

photo_catalog row:
```json
{
 "approximate_year": null,
 "asset_type": "photograph",
 "confidence_score": 1.0,
 "contains_face": 0,
 "dataset_source": "mitsawokett",
 "dates_mentioned": null,
 "document_type": "portrait",
 "extracted_entities": null,
 "face_context": "none",
 "flag_for_human_review": 0,
 "local_image_path": "assets/archive_media/people/Free_Find_Glendon_Loatman_1.jpg",
 "location": null,
 "maiden_name": null,
 "married_surname": "Free",
 "media_type": "photos",
 "photo_id": 1000,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "photos",
 "source_url": null,
 "subject_names": "Free Find Glendon Loatman",
 "subtype": "historical_portrait",
 "title_or_caption": "Free_Find_Glendon_Loatman_1.jpg",
 "transcript": "Search sponsors. add search to your site. Top 10 Web Sites for Information about \"glendonloatman\" — For your convenience, we've gathered hundreds of Web Sites Offering information about \"glendonloatman\" and ranked them according to relevancy. Looking For glendonloatman — Find glendonloatman and more at HotBot Search. HotBot - Search Smarter! glendonloatman in the Free Online Encyclopedia — Read about glendonloatman in the free online encyclopedia and dictionary. Over 600,000 articles on any topic.\nSearch Results powered by FreeFind.com. Did you mean: Glendon. index | site map | search tips | advanced search. << Prev | Next >> [query box:] GLENDONloatman [Search] Match ALL words.\nNo pages were found that match your query. Please check the search tips and try another search.",
 "transcription_confidence": null
}
```

person_photos rows: []

Auxiliary rows (deleted with the record):
```json
{
 "document_records": [],
 "face_embeddings": [],
 "photo_surnames": [
  {
   "is_primary": 0,
   "photo_id": 1000,
   "surname": "Loatman"
  }
 ],
 "tombstone_cemetery_links": []
}
```

### Photo 1001 — REMOVED (R1)

Image file (git rm in the migration PR): `assets/archive_media/people/Free_Find_Glendon_Loatman_2.jpg`

unified_photo_catalog row:
```json
{
 "approximate_year": null,
 "asset_type": "photograph",
 "canonical_photo_id": 1001,
 "category": "people",
 "confidence_score": 1.0,
 "contains_face": 0,
 "created_at": "2026-09-02 22:11:52",
 "dataset_source": "mitsawokett",
 "dates_mentioned": "[]",
 "dedup_type": "canonical",
 "document_type": "historical_document",
 "duplicate_cluster_id": null,
 "face_context": "none",
 "file_size_bytes": 122105,
 "flag_for_human_review": 0,
 "given_names": "Find Glendon Loatman 2",
 "is_primary_copy": 1,
 "local_image_path": "assets/archive_media/people/Free_Find_Glendon_Loatman_2.jpg",
 "mime_type": "image/jpeg",
 "normalized_filename": "Free_Find_Glendon_Loatman_2.jpg",
 "original_filename": "mitsawokett_FreeFind--GlendonLoatman2.jpg",
 "photo_id": 1001,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "photos",
 "sha256_hash": "f56c5af0a0027a1f1dbec5e8a3575ec19f2dd80ee4355edbc3f3dd32f4a719bd",
 "source_url": null,
 "subject_names": "Free Find Glendon Loatman",
 "subtype": "historical_portrait",
 "surname": "Free",
 "transcription": "Search Results powered by FreeFind.com. Found 67 items, now showing 1 - 10. index | site map | search tips | advanced search. << Prev | Next >> [query box:] GLENDON loatman [Search] New / Refine / Web.\n1. samloatman - pafg05.htm - Generated by Personal Ancestral File — of Samuel W. Loatman Sr. Fourth Generation 43. Living ... i Living 44. Glendon Loatman (Samuel, James, Samuel W.) was ... Living. 45. Russell Loatman (Oscar, James, Samuel W.) http://www.mitsawokett.com/FamilyHistories/SamuelLoatman_b1828/pafg05.htm\n2. cornhan - pafg09.htm - Generated by Personal Ancestral File — 1) Samuel James Loatman son of James Loatman and Adeline Carney. Samuel was ... 402 M i Glendon Loatman Carolyn married (2) William Mabins ... vii Ernest Glendon Mosley 126. Raymond http://www.mitsawokett.com/FamilyHistories/CorneliusHandsor_bc1804/pafg09.htm\n3. samloatman - pafg03.htm - Generated by Personal Ancestral File — of Samuel W. Loatman Sr. Third Generation 20. Living (... Living 21. Samuel Loatman (James, Samuel W.) died in ... 44 M i Glendon Loatman 22. Oscar Loatman Sr. (James, Samuel W.) was http://www.mitsawokett.com/FamilyHistories/SamuelLoatman_b1828/pafg03.htm\n4. j_sammons - pafg26.htm - Generated by Personal Ancestral File — Living. 706. Living (, John Loatman, Sarah Sammons, John Sammons, John) He ... i Living 707. Glendon Loatman (Samuel Loatman, James Loatman, Sarah Sammons, John Sammons, John http://www.mitsawokett.com/FamilyHistories/JohnSammons_bc1765/pafg26.htm\n5. j_sammons - pafg16.htm - Generated by Personal Ancestral File — i Living 357. Living (John Loatman, Sarah Sammons, John Sammons, John) She had the ... i Living 358. Samuel Loatman (James Loatman, Sarah Sammons, John Sammons, John) died in [remainder cut off at foot of image]"
}
```

photo_catalog row:
```json
{
 "approximate_year": null,
 "asset_type": "photograph",
 "confidence_score": 1.0,
 "contains_face": 0,
 "dataset_source": "mitsawokett",
 "dates_mentioned": null,
 "document_type": "portrait",
 "extracted_entities": null,
 "face_context": "none",
 "flag_for_human_review": 0,
 "local_image_path": "assets/archive_media/people/Free_Find_Glendon_Loatman_2.jpg",
 "location": null,
 "maiden_name": null,
 "married_surname": "Free",
 "media_type": "photos",
 "photo_id": 1001,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "photos",
 "source_url": null,
 "subject_names": "Free Find Glendon Loatman",
 "subtype": "historical_portrait",
 "title_or_caption": "Free_Find_Glendon_Loatman_2.jpg",
 "transcript": "Search Results powered by FreeFind.com. Found 67 items, now showing 1 - 10. index | site map | search tips | advanced search. << Prev | Next >> [query box:] GLENDON loatman [Search] New / Refine / Web.\n1. samloatman - pafg05.htm - Generated by Personal Ancestral File — of Samuel W. Loatman Sr. Fourth Generation 43. Living ... i Living 44. Glendon Loatman (Samuel, James, Samuel W.) was ... Living. 45. Russell Loatman (Oscar, James, Samuel W.) http://www.mitsawokett.com/FamilyHistories/SamuelLoatman_b1828/pafg05.htm\n2. cornhan - pafg09.htm - Generated by Personal Ancestral File — 1) Samuel James Loatman son of James Loatman and Adeline Carney. Samuel was ... 402 M i Glendon Loatman Carolyn married (2) William Mabins ... vii Ernest Glendon Mosley 126. Raymond http://www.mitsawokett.com/FamilyHistories/CorneliusHandsor_bc1804/pafg09.htm\n3. samloatman - pafg03.htm - Generated by Personal Ancestral File — of Samuel W. Loatman Sr. Third Generation 20. Living (... Living 21. Samuel Loatman (James, Samuel W.) died in ... 44 M i Glendon Loatman 22. Oscar Loatman Sr. (James, Samuel W.) was http://www.mitsawokett.com/FamilyHistories/SamuelLoatman_b1828/pafg03.htm\n4. j_sammons - pafg26.htm - Generated by Personal Ancestral File — Living. 706. Living (, John Loatman, Sarah Sammons, John Sammons, John) He ... i Living 707. Glendon Loatman (Samuel Loatman, James Loatman, Sarah Sammons, John Sammons, John http://www.mitsawokett.com/FamilyHistories/JohnSammons_bc1765/pafg26.htm\n5. j_sammons - pafg16.htm - Generated by Personal Ancestral File — i Living 357. Living (John Loatman, Sarah Sammons, John Sammons, John) She had the ... i Living 358. Samuel Loatman (James Loatman, Sarah Sammons, John Sammons, John) died in [remainder cut off at foot of image]",
 "transcription_confidence": null
}
```

person_photos rows: []

Auxiliary rows (deleted with the record):
```json
{
 "document_records": [],
 "face_embeddings": [],
 "photo_surnames": [
  {
   "is_primary": 0,
   "photo_id": 1001,
   "surname": "Loatman"
  }
 ],
 "tombstone_cemetery_links": []
}
```

### Photo 1002 — REMOVED (R1)

Image file (git rm in the migration PR): `assets/archive_media/people/Free_Find_Glendon_Loatman_3.jpg`

unified_photo_catalog row:
```json
{
 "approximate_year": null,
 "asset_type": "photograph",
 "canonical_photo_id": 1002,
 "category": "people",
 "confidence_score": 1.0,
 "contains_face": 0,
 "created_at": "2026-09-02 22:11:52",
 "dataset_source": "mitsawokett",
 "dates_mentioned": "[]",
 "dedup_type": "canonical",
 "document_type": "historical_document",
 "duplicate_cluster_id": null,
 "face_context": "none",
 "file_size_bytes": 122308,
 "flag_for_human_review": 0,
 "given_names": "Find Glendon Loatman 3",
 "is_primary_copy": 1,
 "local_image_path": "assets/archive_media/people/Free_Find_Glendon_Loatman_3.jpg",
 "mime_type": "image/jpeg",
 "normalized_filename": "Free_Find_Glendon_Loatman_3.jpg",
 "original_filename": "mitsawokett_FreeFind--GlendonLoatman3.jpg",
 "photo_id": 1002,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "photos",
 "sha256_hash": "b3275ed4cbfb6b05780315ccd52a68bb11367b18b3db3309d595317755ec00c2",
 "source_url": null,
 "subject_names": "Free Find Glendon Loatman",
 "subtype": "historical_portrait",
 "surname": "Free",
 "transcription": "Search Results powered by FreeFind.com. Found 16 items, now showing 1 - 10. index | site map | search tips | advanced search. << Prev | Next >> [query box:] \"GLENDON loatman [Search] New / Refine / Web.\n1. samloatman - pafg05.htm - Generated by Personal Ancestral File — W.) He had the following children: 109 F i Living 44. Glendon Loatman (Samuel, James, Samuel W.) was born on 24 Jun 1914. He died in Mar 1983 in Wilmington, New Castle, Delaware http://www.mitsawokett.com/FamilyHistories/SamuelLoatman_b1828/pafg05.htm\n2. cornhan - pafg09.htm - Generated by Personal Ancestral File — Samuel and Carolyn had the following children: + 402 M i Glendon Loatman Carolyn married (2) William Mabins Parrish Sr.. William was born on 27 Jan 1894 in Rougemont, North Carolina http://www.mitsawokett.com/FamilyHistories/CorneliusHandsor_bc1804/pafg09.htm\n3. samloatman - pafg03.htm - Generated by Personal Ancestral File — Notes] Samuel and Carolyn had the following children: + 44 M i Glendon Loatman 22. Oscar Loatman Sr. (James, Samuel W.) was born on 1 Nov 1892 in Delaware. He died on 21 Sep http://www.mitsawokett.com/FamilyHistories/SamuelLoatman_b1828/pafg03.htm\n4. j_sammons - pafg26.htm - Generated by Personal Ancestral File — He had the following children: 1081 F i Living 707. Glendon Loatman (Samuel Loatman, James Loatman, Sarah Sammons, John Sammons, John) was born on 24 Jun 1914. He died in Mar http://www.mitsawokett.com/FamilyHistories/JohnSammons_bc1765/pafg26.htm\n5. j_sammons - pafg16.htm - Generated by Personal Ancestral File — Cumberland, Delaware. They had the following children: + 707 M i Glendon Loatman 359. Oscar Loatman Sr. (James, Samuel W., Sarah Sammons, John Sammons, John) was born on 1 Nov 1892 http://www.mitsawokett.com/FamilyHistories/JohnSammons_bc1765/pafg16.htm"
}
```

photo_catalog row:
```json
{
 "approximate_year": null,
 "asset_type": "photograph",
 "confidence_score": 1.0,
 "contains_face": 0,
 "dataset_source": "mitsawokett",
 "dates_mentioned": null,
 "document_type": "portrait",
 "extracted_entities": null,
 "face_context": "none",
 "flag_for_human_review": 0,
 "local_image_path": "assets/archive_media/people/Free_Find_Glendon_Loatman_3.jpg",
 "location": null,
 "maiden_name": null,
 "married_surname": "Free",
 "media_type": "photos",
 "photo_id": 1002,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "photos",
 "source_url": null,
 "subject_names": "Free Find Glendon Loatman",
 "subtype": "historical_portrait",
 "title_or_caption": "Free_Find_Glendon_Loatman_3.jpg",
 "transcript": "Search Results powered by FreeFind.com. Found 16 items, now showing 1 - 10. index | site map | search tips | advanced search. << Prev | Next >> [query box:] \"GLENDON loatman [Search] New / Refine / Web.\n1. samloatman - pafg05.htm - Generated by Personal Ancestral File — W.) He had the following children: 109 F i Living 44. Glendon Loatman (Samuel, James, Samuel W.) was born on 24 Jun 1914. He died in Mar 1983 in Wilmington, New Castle, Delaware http://www.mitsawokett.com/FamilyHistories/SamuelLoatman_b1828/pafg05.htm\n2. cornhan - pafg09.htm - Generated by Personal Ancestral File — Samuel and Carolyn had the following children: + 402 M i Glendon Loatman Carolyn married (2) William Mabins Parrish Sr.. William was born on 27 Jan 1894 in Rougemont, North Carolina http://www.mitsawokett.com/FamilyHistories/CorneliusHandsor_bc1804/pafg09.htm\n3. samloatman - pafg03.htm - Generated by Personal Ancestral File — Notes] Samuel and Carolyn had the following children: + 44 M i Glendon Loatman 22. Oscar Loatman Sr. (James, Samuel W.) was born on 1 Nov 1892 in Delaware. He died on 21 Sep http://www.mitsawokett.com/FamilyHistories/SamuelLoatman_b1828/pafg03.htm\n4. j_sammons - pafg26.htm - Generated by Personal Ancestral File — He had the following children: 1081 F i Living 707. Glendon Loatman (Samuel Loatman, James Loatman, Sarah Sammons, John Sammons, John) was born on 24 Jun 1914. He died in Mar http://www.mitsawokett.com/FamilyHistories/JohnSammons_bc1765/pafg26.htm\n5. j_sammons - pafg16.htm - Generated by Personal Ancestral File — Cumberland, Delaware. They had the following children: + 707 M i Glendon Loatman 359. Oscar Loatman Sr. (James, Samuel W., Sarah Sammons, John Sammons, John) was born on 1 Nov 1892 http://www.mitsawokett.com/FamilyHistories/JohnSammons_bc1765/pafg16.htm",
 "transcription_confidence": null
}
```

person_photos rows: []

Auxiliary rows (deleted with the record):
```json
{
 "document_records": [],
 "face_embeddings": [],
 "photo_surnames": [
  {
   "is_primary": 0,
   "photo_id": 1002,
   "surname": "Loatman"
  }
 ],
 "tombstone_cemetery_links": []
}
```

### Photo 2014 — REMOVED (R1)

Image file (git rm in the migration PR): `assets/archive_media/people/Pierce_William_Sojourner_Article_2.jpg`

unified_photo_catalog row:
```json
{
 "approximate_year": "",
 "asset_type": "photograph",
 "canonical_photo_id": 2014,
 "category": "people",
 "confidence_score": 1.0,
 "contains_face": 0,
 "created_at": "2026-09-02 22:11:52",
 "dataset_source": "mitsawokett",
 "dates_mentioned": "[]",
 "dedup_type": "canonical",
 "document_type": "newspaper_item",
 "duplicate_cluster_id": null,
 "face_context": "none",
 "file_size_bytes": 31695,
 "flag_for_human_review": 0,
 "given_names": "William Sojourner Article 2",
 "is_primary_copy": 1,
 "local_image_path": "assets/archive_media/people/Pierce_William_Sojourner_Article_2.jpg",
 "mime_type": "image/jpeg",
 "normalized_filename": "Pierce_William_Sojourner_Article_2.jpg",
 "original_filename": "mitsawokett_PierceWilliamSojournerArticle2.jpg",
 "photo_id": 2014,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "photos",
 "sha256_hash": "7037368452c5a370d0741c01c907fbaebc096b50fbc34f2b983fd2305c2fdc0f",
 "source_url": "",
 "subject_names": "William Sojourner Article 2 Pierce",
 "subtype": "historical_portrait",
 "surname": "Pierce",
 "transcription": "The Sojourner's Truth\nAND YE SHALL KNOW THE TRUTH...\nToledo's African-American Newspaper\nNavigation links: HOME / Media Kit / Advertising / Contact Us / About Us"
}
```

photo_catalog row:
```json
{
 "approximate_year": "",
 "asset_type": "photograph",
 "confidence_score": 1.0,
 "contains_face": 0,
 "dataset_source": "mitsawokett",
 "dates_mentioned": null,
 "document_type": "portrait",
 "extracted_entities": null,
 "face_context": "none",
 "flag_for_human_review": 0,
 "local_image_path": "assets/archive_media/people/Pierce_William_Sojourner_Article_2.jpg",
 "location": null,
 "maiden_name": null,
 "married_surname": "Pierce",
 "media_type": "photos",
 "photo_id": 2014,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "photos",
 "source_url": "",
 "subject_names": "William Sojourner Article 2 Pierce",
 "subtype": "historical_portrait",
 "title_or_caption": "Pierce_William_Sojourner_Article_2.jpg",
 "transcript": "The Sojourner's Truth\nAND YE SHALL KNOW THE TRUTH...\nToledo's African-American Newspaper\nNavigation links: HOME / Media Kit / Advertising / Contact Us / About Us",
 "transcription_confidence": null
}
```

person_photos rows: []

Auxiliary rows (deleted with the record):
```json
{
 "document_records": [],
 "face_embeddings": [],
 "photo_surnames": [
  {
   "is_primary": 1,
   "photo_id": 2014,
   "surname": "Pierce"
  },
  {
   "is_primary": 0,
   "photo_id": 2014,
   "surname": "William"
  }
 ],
 "tombstone_cemetery_links": []
}
```

### Photo 2609 — REMOVED (R1)

Image file (git rm in the migration PR): `assets/archive_media/people/Page_Example_1.jpg`

unified_photo_catalog row:
```json
{
 "approximate_year": "",
 "asset_type": "photograph",
 "canonical_photo_id": 2609,
 "category": "people",
 "confidence_score": 1.0,
 "contains_face": 0,
 "created_at": "2026-09-02 22:11:52",
 "dataset_source": "mitsawokett",
 "dates_mentioned": "[]",
 "dedup_type": "canonical",
 "document_type": "historical_document",
 "duplicate_cluster_id": null,
 "face_context": "none",
 "file_size_bytes": 339523,
 "flag_for_human_review": 0,
 "given_names": "Example 1",
 "is_primary_copy": 1,
 "local_image_path": "assets/archive_media/people/Page_Example_1.jpg",
 "mime_type": "image/jpeg",
 "normalized_filename": "Page_Example_1.jpg",
 "original_filename": "mitsawokett_page example 1.jpg",
 "photo_id": 2609,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "photos",
 "sha256_hash": "76dfb4bd227cac68034d2711afbee7489042620505a8692b9ff746760482b014",
 "source_url": "",
 "subject_names": "Page Example",
 "subtype": "historical_portrait",
 "surname": "Page",
 "transcription": "Sarah married Edgar Carol Morris Sr. son of Edward F. Morris and Frances E. Miller. Edgar was born about 26 Sep 1890 in Delaware. He died on 7 Sep 1960 in Rosedale, Millsboro Rfd, Sussex, Delaware. He was buried on 11 Sep 1960 in Harmony United Methodist Church, near Millsboro, Sussex, Delaware.\nThey had the following children:\n760 M i Edgar G. Morris Jr.\n761 M ii Oscar S. Morris was born on 19 Feb 1914 in Millsboro, Sussex, Delaware. He died on 28 Dec 1965 in Millsboro, Sussex, Delaware. He was buried on 30 Dec 1965 in Harmony United Methodist Church Cemetery, Millsboro, Sussex, Delaware. Oscar married Mary Jackson.\n+ 762 M iii Noah Otto Morris\n763 F iv Eunice Ann Morris\n764 F v Ellen G. Morris was born on 14 Oct 1920 in Delaware. She died on 22 Feb 1968 in Beebe Hospital, Lewes, Sussex, Delaware. She was buried on 25 Feb 1968 in Harmony United Methodist Cemetery, near Millsboro, Sussex, Delaware. Ellen married Unknown.\n+ 765 F vi Delema Ray Morris\n766 M vii Preston Lee Morris. Preston married Sylvia Marlene Harmon daughter of John Henson Harmon and Edith May Street.\n+ 767 M viii Granville Kendall Morris\n768 M ix Hoyt Cardonsol Morris\n769 M x Walter D. Morris. Walter married Zadie.\n+ 770 F xi Alberta Marcella Morris"
}
```

photo_catalog row:
```json
{
 "approximate_year": "",
 "asset_type": "photograph",
 "confidence_score": 1.0,
 "contains_face": 0,
 "dataset_source": "mitsawokett",
 "dates_mentioned": null,
 "document_type": "portrait",
 "extracted_entities": null,
 "face_context": "none",
 "flag_for_human_review": 0,
 "local_image_path": "assets/archive_media/people/Page_Example_1.jpg",
 "location": null,
 "maiden_name": null,
 "married_surname": "Page",
 "media_type": "photos",
 "photo_id": 2609,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "photos",
 "source_url": "",
 "subject_names": "Page Example",
 "subtype": "historical_portrait",
 "title_or_caption": "Page_Example_1.jpg",
 "transcript": "Sarah married Edgar Carol Morris Sr. son of Edward F. Morris and Frances E. Miller. Edgar was born about 26 Sep 1890 in Delaware. He died on 7 Sep 1960 in Rosedale, Millsboro Rfd, Sussex, Delaware. He was buried on 11 Sep 1960 in Harmony United Methodist Church, near Millsboro, Sussex, Delaware.\nThey had the following children:\n760 M i Edgar G. Morris Jr.\n761 M ii Oscar S. Morris was born on 19 Feb 1914 in Millsboro, Sussex, Delaware. He died on 28 Dec 1965 in Millsboro, Sussex, Delaware. He was buried on 30 Dec 1965 in Harmony United Methodist Church Cemetery, Millsboro, Sussex, Delaware. Oscar married Mary Jackson.\n+ 762 M iii Noah Otto Morris\n763 F iv Eunice Ann Morris\n764 F v Ellen G. Morris was born on 14 Oct 1920 in Delaware. She died on 22 Feb 1968 in Beebe Hospital, Lewes, Sussex, Delaware. She was buried on 25 Feb 1968 in Harmony United Methodist Cemetery, near Millsboro, Sussex, Delaware. Ellen married Unknown.\n+ 765 F vi Delema Ray Morris\n766 M vii Preston Lee Morris. Preston married Sylvia Marlene Harmon daughter of John Henson Harmon and Edith May Street.\n+ 767 M viii Granville Kendall Morris\n768 M ix Hoyt Cardonsol Morris\n769 M x Walter D. Morris. Walter married Zadie.\n+ 770 F xi Alberta Marcella Morris",
 "transcription_confidence": null
}
```

person_photos rows: []

Auxiliary rows (deleted with the record):
```json
{
 "document_records": [],
 "face_embeddings": [
  {
   "engine": "pil_fallback",
   "face_index": 0,
   "id": 1636,
   "person_id": null,
   "person_name": "E-mail Page",
   "photo_id": 2609
  }
 ],
 "photo_surnames": [],
 "tombstone_cemetery_links": []
}
```

### Photo 2610 — REMOVED (R1)

Image file (git rm in the migration PR): `assets/archive_media/people/Page_Example_2.jpg`

unified_photo_catalog row:
```json
{
 "approximate_year": "",
 "asset_type": "photograph",
 "canonical_photo_id": 2610,
 "category": "people",
 "confidence_score": 1.0,
 "contains_face": 0,
 "created_at": "2026-09-02 22:11:52",
 "dataset_source": "mitsawokett",
 "dates_mentioned": "[]",
 "dedup_type": "canonical",
 "document_type": "historical_document",
 "duplicate_cluster_id": null,
 "face_context": "none",
 "file_size_bytes": 344365,
 "flag_for_human_review": 0,
 "given_names": "Example 2",
 "is_primary_copy": 1,
 "local_image_path": "assets/archive_media/people/Page_Example_2.jpg",
 "mime_type": "image/jpeg",
 "normalized_filename": "Page_Example_2.jpg",
 "original_filename": "mitsawokett_page example 2.jpg",
 "photo_id": 2610,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "photos",
 "sha256_hash": "092254271ca4305f27fcf07e849565d20bbdeef3e79b910721dda01fe1010544",
 "source_url": "",
 "subject_names": "Page Example",
 "subtype": "historical_portrait",
 "surname": "Page",
 "transcription": "Sarah married Edgar Carol Morris Sr. son of Edward F. Morris and Frances E. Miller. Edgar was born about 26 Sep 1890 in Delaware. He died on 7 Sep 1960 in Rosedale, Millsboro Rfd, Sussex, Delaware. He was buried on 11 Sep 1960 in Harmony United Methodist Church, near Millsboro, Sussex, Delaware.\nThey had the following children:\n760 M i Edgar G. Morris Jr.\n761 M ii Oscar S. Morris was born on 19 Feb 1914 in Millsboro, Sussex, Delaware. He died on 28 Dec 1965 in Millsboro, Sussex, Delaware. He was buried on 30 Dec 1965 in Harmony United Methodist Church Cemetery, Millsboro, Sussex, Delaware. Oscar married Mary Jackson.\n+ 762 M iii Noah Otto Morris\n763 F iv Eunice Ann Morris\n764 F v Ellen G. Morris was born on 14 Oct 1920 in Delaware. She died on 22 Feb 1968 in Beebe Hospital, Lewes, Sussex, Delaware. She was buried on 25 Feb 1968 in Harmony United Methodist Cemetery, near Millsboro, Sussex, Delaware. Ellen married Unknown.\n+ 765 F vi Delema Ray Morris\n766 M vii Preston Lee Morris. Preston married Sylvia Marlene Harmon daughter of John Henson Harmon and Edith May Street.\n+ 767 M viii Granville Kendall Morris\n768 M ix Hoyt Cardonsol Morris\n769 M x Walter D. Morris. Walter married Zadie.\n+ 770 F xi Alberta Marcella Morris"
}
```

photo_catalog row:
```json
{
 "approximate_year": "",
 "asset_type": "photograph",
 "confidence_score": 1.0,
 "contains_face": 0,
 "dataset_source": "mitsawokett",
 "dates_mentioned": null,
 "document_type": "portrait",
 "extracted_entities": null,
 "face_context": "none",
 "flag_for_human_review": 0,
 "local_image_path": "assets/archive_media/people/Page_Example_2.jpg",
 "location": null,
 "maiden_name": null,
 "married_surname": "Page",
 "media_type": "photos",
 "photo_id": 2610,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "photos",
 "source_url": "",
 "subject_names": "Page Example",
 "subtype": "historical_portrait",
 "title_or_caption": "Page_Example_2.jpg",
 "transcript": "Sarah married Edgar Carol Morris Sr. son of Edward F. Morris and Frances E. Miller. Edgar was born about 26 Sep 1890 in Delaware. He died on 7 Sep 1960 in Rosedale, Millsboro Rfd, Sussex, Delaware. He was buried on 11 Sep 1960 in Harmony United Methodist Church, near Millsboro, Sussex, Delaware.\nThey had the following children:\n760 M i Edgar G. Morris Jr.\n761 M ii Oscar S. Morris was born on 19 Feb 1914 in Millsboro, Sussex, Delaware. He died on 28 Dec 1965 in Millsboro, Sussex, Delaware. He was buried on 30 Dec 1965 in Harmony United Methodist Church Cemetery, Millsboro, Sussex, Delaware. Oscar married Mary Jackson.\n+ 762 M iii Noah Otto Morris\n763 F iv Eunice Ann Morris\n764 F v Ellen G. Morris was born on 14 Oct 1920 in Delaware. She died on 22 Feb 1968 in Beebe Hospital, Lewes, Sussex, Delaware. She was buried on 25 Feb 1968 in Harmony United Methodist Cemetery, near Millsboro, Sussex, Delaware. Ellen married Unknown.\n+ 765 F vi Delema Ray Morris\n766 M vii Preston Lee Morris. Preston married Sylvia Marlene Harmon daughter of John Henson Harmon and Edith May Street.\n+ 767 M viii Granville Kendall Morris\n768 M ix Hoyt Cardonsol Morris\n769 M x Walter D. Morris. Walter married Zadie.\n+ 770 F xi Alberta Marcella Morris",
 "transcription_confidence": null
}
```

person_photos rows: []

Auxiliary rows (deleted with the record):
```json
{
 "document_records": [],
 "face_embeddings": [
  {
   "engine": "pil_fallback",
   "face_index": 0,
   "id": 1637,
   "person_id": null,
   "person_name": "E-mail Page",
   "photo_id": 2610
  }
 ],
 "photo_surnames": [],
 "tombstone_cemetery_links": []
}
```

### Photo 3069 — REMOVED (R1)

Image file (git rm in the migration PR): `assets/archive_media/people/Pierce_Phillip_Smiths_Child.jpg`

unified_photo_catalog row:
```json
{
 "approximate_year": "2013",
 "asset_type": "photograph",
 "canonical_photo_id": 3069,
 "category": "people",
 "confidence_score": 1.0,
 "contains_face": 0,
 "created_at": "2026-09-02 22:11:52",
 "dataset_source": "mitsawokett",
 "dates_mentioned": "[\"2013\"]",
 "dedup_type": "canonical",
 "document_type": "historical_document",
 "duplicate_cluster_id": null,
 "face_context": "none",
 "file_size_bytes": 45917,
 "flag_for_human_review": 0,
 "given_names": "Phillip Smiths Child",
 "is_primary_copy": 1,
 "local_image_path": "assets/archive_media/people/Pierce_Phillip_Smiths_Child.jpg",
 "mime_type": "image/jpeg",
 "normalized_filename": "Pierce_Phillip_Smiths_Child.jpg",
 "original_filename": "mitsawokett_PiercePhillipSmithsChild.jpg",
 "photo_id": 3069,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "photos",
 "sha256_hash": "a7fde8fd7e19a30caf431b151b01208f903eaa661022c6d34b58e6179f0a40f0",
 "source_url": "",
 "subject_names": "Phillip Smiths Child Pierce",
 "subtype": "historical_portrait",
 "surname": "Pierce",
 "transcription": "[Table rows visible:] Pierce* — Serene or Cerean — d 4/12/1883 — w/o John. Pierce* — Silas — d 10/3/1881 — c/o David & Cynthia. Pierce* — Smith's child — d 8/18/1865, 1 mo — c/o Smith & Susann Pierce. [highlighted] Pierce — Stanley — 1914–1915."
}
```

photo_catalog row:
```json
{
 "approximate_year": "2013",
 "asset_type": "photograph",
 "confidence_score": 1.0,
 "contains_face": 0,
 "dataset_source": "mitsawokett",
 "dates_mentioned": null,
 "document_type": "portrait",
 "extracted_entities": null,
 "face_context": "none",
 "flag_for_human_review": 0,
 "local_image_path": "assets/archive_media/people/Pierce_Phillip_Smiths_Child.jpg",
 "location": null,
 "maiden_name": null,
 "married_surname": "Pierce",
 "media_type": "photos",
 "photo_id": 3069,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "photos",
 "source_url": "",
 "subject_names": "Phillip Smiths Child Pierce",
 "subtype": "historical_portrait",
 "title_or_caption": "Pierce_Phillip_Smiths_Child.jpg",
 "transcript": "[Table rows visible:] Pierce* — Serene or Cerean — d 4/12/1883 — w/o John. Pierce* — Silas — d 10/3/1881 — c/o David & Cynthia. Pierce* — Smith's child — d 8/18/1865, 1 mo — c/o Smith & Susann Pierce. [highlighted] Pierce — Stanley — 1914–1915.",
 "transcription_confidence": null
}
```

person_photos rows: []

Auxiliary rows (deleted with the record):
```json
{
 "document_records": [
  {
   "doc_id": 322,
   "doc_typology": "historical_document",
   "photo_id": 3069,
   "record_date": null,
   "title": "Pierce Phillip Smiths Child.jpg"
  }
 ],
 "face_embeddings": [],
 "photo_surnames": [
  {
   "is_primary": 0,
   "photo_id": 3069,
   "surname": "Pierce"
  }
 ],
 "tombstone_cemetery_links": []
}
```

## Part 2: Retired by merge (ruling R3) — 10 records

### Photo 2638 — RETIRED BY MERGE into photo 3396 (P01, same_scan)

TEXT-CARRY MERGE: the survivor's transcription is replaced by this retired record's fuller verified text (2,223 chars; PAIR_READS.md Pair A: same 1930 census page, Sheet 11-B, ED 3-36; the survivor's own 288-char text covers only the first household). Both texts are printed in full below.

Image file of the retired record (file stays in the repo; only the 9 R1 removal files are git rm'd): `assets/archive_media/documents/X_Indian_Harmons_Census_1930.jpg`

unified_photo_catalog row (retired):
```json
{
 "approximate_year": "1881",
 "asset_type": "document",
 "canonical_photo_id": 2638,
 "category": "documents",
 "confidence_score": 0.7646363636363638,
 "contains_face": 0,
 "created_at": "2026-09-02 22:11:52",
 "dataset_source": "mitsawokett",
 "dates_mentioned": "[\"1930\", \"1881\"]",
 "dedup_type": "canonical",
 "document_type": "census_sheet",
 "duplicate_cluster_id": null,
 "face_context": "none",
 "file_size_bytes": 649390,
 "flag_for_human_review": 0,
 "given_names": "",
 "is_primary_copy": 1,
 "local_image_path": "assets/archive_media/documents/X_Indian_Harmons_Census_1930.jpg",
 "mime_type": "image/jpeg",
 "normalized_filename": "X_Indian_Harmons_Census_1930.jpg",
 "original_filename": "mitsawokett_1930 census-X-Indian-Harmons.jpg",
 "photo_id": 2638,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "documents",
 "sha256_hash": "7333db89693ff11a31c13a49c957066803ffecff1918f4b07567fb8af1d864cf",
 "source_url": "",
 "subject_names": "X. Indian Harmons Census (Historical Document)",
 "subtype": "census_sheet",
 "surname": "",
 "transcription": "Dwelling 234, family 237 (head on the preceding page): Winnie M. Davis, Wife-H, F, In, 26, married; Charles L. P. Davis, Son, 9; Taylor S. Davis, Son, 8; Clarence D. Davis, Son, 4; Walter A. Davis, Son, infant (age in months).\nDwelling 235, family 238: Isaac W. Harmon, Head, M, In, 67, married; Alva A. Harmon, Wife-H, F, In, 62, married; Helen H. Harmon, Stepdaughter, F, In, 18, single; Anna D. Harmon, [relationship illegible], F, In, 14, single; Richard H. Wright, Boarder, M, In, 19, single.\nDwelling 236, family 239: Garrison L. Harmon, Head, M, In, 38, married; Elizabeth P. Harmon, Wife-H, F, In, 34, married; Jake B. Harmon, Son, 12; Fannie E. Harmon, Daughter, 9; Thelma E. Harmon, Daughter, 6; Ephraim L. E. Harmon, Son, 4; Miquitta E. Harmon, Daughter, 2.\nDwelling 237, family 240: Samuel H. Jackson, Head, M, In, 39, married; Mary E. Jackson, Wife-H, F, In, 39, married (father b. Pennsylvania); Hersel E. Jackson, Son, 19; Helen A. Jackson, Daughter, 14; Samuel H. E. Jackson, Son, 9; Ariel H. Jackson, Daughter, 7; Preston L. Jackson, Son, 6; Garner H. Jackson, Son, 3.\nDwelling 238, family 241: J. Asbury Thompson, Head, M, In, 48, married; William D. H. Pierce, Boarder, M, In, 28, married; Othuna M. Pierce, Boarder, F, In, 24, married; Edison E. Pierce, Boarder, 3; Arzeal E. Pierce, Boarder, 1.\nDwelling 239, family 242: Ferdinand Clark, Head, M, In, 32, single; Florence A. Clark, Mother, F, In, 68, widowed; Leathur Clark, Brother, M, In, 31, single; Mabel J. Drummond, Servant, F, In, 24, married; Robert W. [Drummond?], Boarder, 5.\nDwelling 240, family 243: John T. Rogers, Head, M, In, 20, married; Mahle J. Rogers, Wife-H, F, In, 20, married; John T. B. Rogers, Son, 1.\nDwelling 241, family 244: Theodore Harmon, Head, M, In, 53, married; Annie W. Harmon, Wife-H, F, In, 42, married; Robert B. Harmon, Son, 17; Thelma A. Harmon, Daughter, 9; Frederick Harmon, Brother, M, In, 47.\nDwelling 242, family 245: Isaac T. Harmon, Head, M, In, 51, married; Sarah E. Harmon, Wife-H, F, In, 47, married, b. Pennsylvania; Raymond J. Harmon, Son, 22; Stacy H. Harmon, Son, 17; Clarice V. Harmon, Daughter, 12; Phoebe E. Harmon, Daughter, 9.\nDwelling 243, family 246: William Mosley, Head, M, In, 47, married."
}
```

photo_catalog row (retired):
```json
{
 "approximate_year": "1881",
 "asset_type": "document",
 "confidence_score": 1.0,
 "contains_face": 0,
 "dataset_source": "mitsawokett",
 "dates_mentioned": null,
 "document_type": "census_sheet",
 "extracted_entities": null,
 "face_context": "none",
 "flag_for_human_review": 0,
 "local_image_path": "assets/archive_media/documents/X_Indian_Harmons_Census_1930.jpg",
 "location": null,
 "maiden_name": null,
 "married_surname": "",
 "media_type": "documents",
 "photo_id": 2638,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "documents",
 "source_url": "",
 "subject_names": "X. Indian Harmons Census (Historical Document)",
 "subtype": "census_sheet",
 "title_or_caption": "X_Indian_Harmons_Census_1930.jpg",
 "transcript": "Dwelling 234, family 237 (head on the preceding page): Winnie M. Davis, Wife-H, F, In, 26, married; Charles L. P. Davis, Son, 9; Taylor S. Davis, Son, 8; Clarence D. Davis, Son, 4; Walter A. Davis, Son, infant (age in months).\nDwelling 235, family 238: Isaac W. Harmon, Head, M, In, 67, married; Alva A. Harmon, Wife-H, F, In, 62, married; Helen H. Harmon, Stepdaughter, F, In, 18, single; Anna D. Harmon, [relationship illegible], F, In, 14, single; Richard H. Wright, Boarder, M, In, 19, single.\nDwelling 236, family 239: Garrison L. Harmon, Head, M, In, 38, married; Elizabeth P. Harmon, Wife-H, F, In, 34, married; Jake B. Harmon, Son, 12; Fannie E. Harmon, Daughter, 9; Thelma E. Harmon, Daughter, 6; Ephraim L. E. Harmon, Son, 4; Miquitta E. Harmon, Daughter, 2.\nDwelling 237, family 240: Samuel H. Jackson, Head, M, In, 39, married; Mary E. Jackson, Wife-H, F, In, 39, married (father b. Pennsylvania); Hersel E. Jackson, Son, 19; Helen A. Jackson, Daughter, 14; Samuel H. E. Jackson, Son, 9; Ariel H. Jackson, Daughter, 7; Preston L. Jackson, Son, 6; Garner H. Jackson, Son, 3.\nDwelling 238, family 241: J. Asbury Thompson, Head, M, In, 48, married; William D. H. Pierce, Boarder, M, In, 28, married; Othuna M. Pierce, Boarder, F, In, 24, married; Edison E. Pierce, Boarder, 3; Arzeal E. Pierce, Boarder, 1.\nDwelling 239, family 242: Ferdinand Clark, Head, M, In, 32, single; Florence A. Clark, Mother, F, In, 68, widowed; Leathur Clark, Brother, M, In, 31, single; Mabel J. Drummond, Servant, F, In, 24, married; Robert W. [Drummond?], Boarder, 5.\nDwelling 240, family 243: John T. Rogers, Head, M, In, 20, married; Mahle J. Rogers, Wife-H, F, In, 20, married; John T. B. Rogers, Son, 1.\nDwelling 241, family 244: Theodore Harmon, Head, M, In, 53, married; Annie W. Harmon, Wife-H, F, In, 42, married; Robert B. Harmon, Son, 17; Thelma A. Harmon, Daughter, 9; Frederick Harmon, Brother, M, In, 47.\nDwelling 242, family 245: Isaac T. Harmon, Head, M, In, 51, married; Sarah E. Harmon, Wife-H, F, In, 47, married, b. Pennsylvania; Raymond J. Harmon, Son, 22; Stacy H. Harmon, Son, 17; Clarice V. Harmon, Daughter, 12; Phoebe E. Harmon, Daughter, 9.\nDwelling 243, family 246: William Mosley, Head, M, In, 47, married.",
 "transcription_confidence": 0.7646363636363638
}
```

person_photos rows on the retired record: []

Link actions: []

Auxiliary rows on the retired record (deleted with it; the survivor's own auxiliary rows are untouched):
```json
{
 "document_records": [
  {
   "doc_id": 512,
   "doc_typology": "census_record",
   "photo_id": 2638,
   "record_date": "Preserved Record",
   "title": "X. Indian Harmons Census (Historical Document)"
  }
 ],
 "face_embeddings": [],
 "photo_surnames": []
}
```

Retired record's transcription (full, from unified_photo_catalog):

```
Dwelling 234, family 237 (head on the preceding page): Winnie M. Davis, Wife-H, F, In, 26, married; Charles L. P. Davis, Son, 9; Taylor S. Davis, Son, 8; Clarence D. Davis, Son, 4; Walter A. Davis, Son, infant (age in months).
Dwelling 235, family 238: Isaac W. Harmon, Head, M, In, 67, married; Alva A. Harmon, Wife-H, F, In, 62, married; Helen H. Harmon, Stepdaughter, F, In, 18, single; Anna D. Harmon, [relationship illegible], F, In, 14, single; Richard H. Wright, Boarder, M, In, 19, single.
Dwelling 236, family 239: Garrison L. Harmon, Head, M, In, 38, married; Elizabeth P. Harmon, Wife-H, F, In, 34, married; Jake B. Harmon, Son, 12; Fannie E. Harmon, Daughter, 9; Thelma E. Harmon, Daughter, 6; Ephraim L. E. Harmon, Son, 4; Miquitta E. Harmon, Daughter, 2.
Dwelling 237, family 240: Samuel H. Jackson, Head, M, In, 39, married; Mary E. Jackson, Wife-H, F, In, 39, married (father b. Pennsylvania); Hersel E. Jackson, Son, 19; Helen A. Jackson, Daughter, 14; Samuel H. E. Jackson, Son, 9; Ariel H. Jackson, Daughter, 7; Preston L. Jackson, Son, 6; Garner H. Jackson, Son, 3.
Dwelling 238, family 241: J. Asbury Thompson, Head, M, In, 48, married; William D. H. Pierce, Boarder, M, In, 28, married; Othuna M. Pierce, Boarder, F, In, 24, married; Edison E. Pierce, Boarder, 3; Arzeal E. Pierce, Boarder, 1.
Dwelling 239, family 242: Ferdinand Clark, Head, M, In, 32, single; Florence A. Clark, Mother, F, In, 68, widowed; Leathur Clark, Brother, M, In, 31, single; Mabel J. Drummond, Servant, F, In, 24, married; Robert W. [Drummond?], Boarder, 5.
Dwelling 240, family 243: John T. Rogers, Head, M, In, 20, married; Mahle J. Rogers, Wife-H, F, In, 20, married; John T. B. Rogers, Son, 1.
Dwelling 241, family 244: Theodore Harmon, Head, M, In, 53, married; Annie W. Harmon, Wife-H, F, In, 42, married; Robert B. Harmon, Son, 17; Thelma A. Harmon, Daughter, 9; Frederick Harmon, Brother, M, In, 47.
Dwelling 242, family 245: Isaac T. Harmon, Head, M, In, 51, married; Sarah E. Harmon, Wife-H, F, In, 47, married, b. Pennsylvania; Raymond J. Harmon, Son, 22; Stacy H. Harmon, Son, 17; Clarice V. Harmon, Daughter, 12; Phoebe E. Harmon, Daughter, 9.
Dwelling 243, family 246: William Mosley, Head, M, In, 47, married.
```

Survivor photo 3396's transcription (full, as it stands after the merge):

```
Dwelling 234, family 237 (head on the preceding page): Winnie M. Davis, Wife-H, F, In, 26, married; Charles L. P. Davis, Son, 9; Taylor S. Davis, Son, 8; Clarence D. Davis, Son, 4; Walter A. Davis, Son, infant (age in months).
Dwelling 235, family 238: Isaac W. Harmon, Head, M, In, 67, married; Alva A. Harmon, Wife-H, F, In, 62, married; Helen H. Harmon, Stepdaughter, F, In, 18, single; Anna D. Harmon, [relationship illegible], F, In, 14, single; Richard H. Wright, Boarder, M, In, 19, single.
Dwelling 236, family 239: Garrison L. Harmon, Head, M, In, 38, married; Elizabeth P. Harmon, Wife-H, F, In, 34, married; Jake B. Harmon, Son, 12; Fannie E. Harmon, Daughter, 9; Thelma E. Harmon, Daughter, 6; Ephraim L. E. Harmon, Son, 4; Miquitta E. Harmon, Daughter, 2.
Dwelling 237, family 240: Samuel H. Jackson, Head, M, In, 39, married; Mary E. Jackson, Wife-H, F, In, 39, married (father b. Pennsylvania); Hersel E. Jackson, Son, 19; Helen A. Jackson, Daughter, 14; Samuel H. E. Jackson, Son, 9; Ariel H. Jackson, Daughter, 7; Preston L. Jackson, Son, 6; Garner H. Jackson, Son, 3.
Dwelling 238, family 241: J. Asbury Thompson, Head, M, In, 48, married; William D. H. Pierce, Boarder, M, In, 28, married; Othuna M. Pierce, Boarder, F, In, 24, married; Edison E. Pierce, Boarder, 3; Arzeal E. Pierce, Boarder, 1.
Dwelling 239, family 242: Ferdinand Clark, Head, M, In, 32, single; Florence A. Clark, Mother, F, In, 68, widowed; Leathur Clark, Brother, M, In, 31, single; Mabel J. Drummond, Servant, F, In, 24, married; Robert W. [Drummond?], Boarder, 5.
Dwelling 240, family 243: John T. Rogers, Head, M, In, 20, married; Mahle J. Rogers, Wife-H, F, In, 20, married; John T. B. Rogers, Son, 1.
Dwelling 241, family 244: Theodore Harmon, Head, M, In, 53, married; Annie W. Harmon, Wife-H, F, In, 42, married; Robert B. Harmon, Son, 17; Thelma A. Harmon, Daughter, 9; Frederick Harmon, Brother, M, In, 47.
Dwelling 242, family 245: Isaac T. Harmon, Head, M, In, 51, married; Sarah E. Harmon, Wife-H, F, In, 47, married, b. Pennsylvania; Raymond J. Harmon, Son, 22; Stacy H. Harmon, Son, 17; Clarice V. Harmon, Daughter, 12; Phoebe E. Harmon, Daughter, 9.
Dwelling 243, family 246: William Mosley, Head, M, In, 47, married.
```

Survivor's replaced 288-char text (the text the carry displaces, preserved here):

```
Winnie M. Davis, Wife-H, F, In, 26, married, b. Delaware.
Charles L. P. Davis, Son, M, In, 9, single, b. Delaware.
Taylor S. Davis, Son, M, In, 8, single, b. Delaware.
Clarence D. Davis, Son, M, In, 4, single, b. Delaware.
Walter A. Davis, Son, M, In, infant (age in months), b. Delaware.
```

### Photo 2995 — RETIRED BY MERGE into photo 2997 (P02, same_scan)

Survivor is the larger scan; the survivor keeps its own text. The retired text is preserved here.

Image file of the retired record (file stays in the repo; only the 9 R1 removal files are git rm'd): `assets/archive_media/documents/Munce_Cork_1_MC_New_Jersey_MarriageCertificate_1862.jpg`

unified_photo_catalog row (retired):
```json
{
 "approximate_year": "1862",
 "asset_type": "document",
 "canonical_photo_id": 2995,
 "category": "documents",
 "confidence_score": 0.4934285714285714,
 "contains_face": 0,
 "created_at": "2026-09-02 22:11:52",
 "dataset_source": "mitsawokett",
 "dates_mentioned": "[\"1862\"]",
 "dedup_type": "canonical",
 "document_type": "marriage_register_page",
 "duplicate_cluster_id": "cluster_2e57d6f97343",
 "face_context": "none",
 "file_size_bytes": 310650,
 "flag_for_human_review": 0,
 "given_names": "Cork 1 MC New Jersey MarriageCertificate",
 "is_primary_copy": 1,
 "local_image_path": "assets/archive_media/documents/Munce_Cork_1_MC_New_Jersey_MarriageCertificate_1862.jpg",
 "mime_type": "image/jpeg",
 "normalized_filename": "Munce_Cork_1_MC_New_Jersey_MarriageCertificate_1862.jpg",
 "original_filename": "mitsawokett_Munce-Cork-1-MC-1862 New Jersey.jpg",
 "photo_id": 2995,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "documents",
 "sha256_hash": "2e57d6f97343a208ae9496331b13f2a7046820c9340d0c78100fa8c3337d3d5d",
 "source_url": "",
 "subject_names": "Cork 1 MC New Jersey MarriageCertificate Munce (1862)",
 "subtype": "marriage_register_page",
 "surname": "Munce",
 "transcription": "[Register of Marriages, p. 26] FULL NAME OF HUSBAND: James H. Munce / OCCUPATION: Farmer / RESIDENCE: Kent Co. / NATION: Amer. / AGE: 25 / BIRTH PLACE: Kent Co. / FULL NAME OF WIFE: Hester A. Cork / RESIDENCE: Kent Co. / BIRTHPLACE: Kent Co. / AGE: 22 / WHEN MARRIED: Oct 14, 1862 / PARENTS OF PARTIES: Robert & Jemina [Munce]; Perry & Hannah [Cork] / NATION: Amer. / RACE: white / BY WHOM MARRIED: Wm Bishop, Methodist Episcopal / WHERE CEREMONY: Smyrna / DATE OF CERT.: Oct 16, 1862 / DATE OF REGISTRATION: Mar 3, 1863"
}
```

photo_catalog row (retired):
```json
{
 "approximate_year": "1862",
 "asset_type": "document",
 "confidence_score": 1.0,
 "contains_face": 0,
 "dataset_source": "mitsawokett",
 "dates_mentioned": null,
 "document_type": "marriage_register_page",
 "extracted_entities": null,
 "face_context": "none",
 "flag_for_human_review": 0,
 "local_image_path": "assets/archive_media/documents/Munce_Cork_1_MC_New_Jersey_MarriageCertificate_1862.jpg",
 "location": null,
 "maiden_name": null,
 "married_surname": "Munce",
 "media_type": "documents",
 "photo_id": 2995,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "documents",
 "source_url": "",
 "subject_names": "Cork 1 MC New Jersey MarriageCertificate Munce (1862)",
 "subtype": "marriage_register_page",
 "title_or_caption": "Munce_Cork_1_MC_New_Jersey_MarriageCertificate_1862.jpg",
 "transcript": "[Register of Marriages, p. 26] FULL NAME OF HUSBAND: James H. Munce / OCCUPATION: Farmer / RESIDENCE: Kent Co. / NATION: Amer. / AGE: 25 / BIRTH PLACE: Kent Co. / FULL NAME OF WIFE: Hester A. Cork / RESIDENCE: Kent Co. / BIRTHPLACE: Kent Co. / AGE: 22 / WHEN MARRIED: Oct 14, 1862 / PARENTS OF PARTIES: Robert & Jemina [Munce]; Perry & Hannah [Cork] / NATION: Amer. / RACE: white / BY WHOM MARRIED: Wm Bishop, Methodist Episcopal / WHERE CEREMONY: Smyrna / DATE OF CERT.: Oct 16, 1862 / DATE OF REGISTRATION: Mar 3, 1863",
 "transcription_confidence": 0.4934285714285714
}
```

person_photos rows on the retired record: []

Link actions: []

Auxiliary rows on the retired record (deleted with it; the survivor's own auxiliary rows are untouched):
```json
{
 "document_records": [
  {
   "doc_id": 618,
   "doc_typology": "marriage_certificate",
   "photo_id": 2995,
   "record_date": "Preserved Record",
   "title": "Cork 1 MC New Jersey MarriageCertificate Munce (1862)"
  }
 ],
 "face_embeddings": [],
 "photo_surnames": [
  {
   "is_primary": 0,
   "photo_id": 2995,
   "surname": "Cork"
  },
  {
   "is_primary": 0,
   "photo_id": 2995,
   "surname": "Munce"
  },
  {
   "is_primary": 0,
   "photo_id": 2995,
   "surname": "Sarah"
  }
 ]
}
```

Retired record's transcription (full, from unified_photo_catalog):

```
[Register of Marriages, p. 26] FULL NAME OF HUSBAND: James H. Munce / OCCUPATION: Farmer / RESIDENCE: Kent Co. / NATION: Amer. / AGE: 25 / BIRTH PLACE: Kent Co. / FULL NAME OF WIFE: Hester A. Cork / RESIDENCE: Kent Co. / BIRTHPLACE: Kent Co. / AGE: 22 / WHEN MARRIED: Oct 14, 1862 / PARENTS OF PARTIES: Robert & Jemina [Munce]; Perry & Hannah [Cork] / NATION: Amer. / RACE: white / BY WHOM MARRIED: Wm Bishop, Methodist Episcopal / WHERE CEREMONY: Smyrna / DATE OF CERT.: Oct 16, 1862 / DATE OF REGISTRATION: Mar 3, 1863
```

Survivor photo 2997's transcription (full, as it stands after the merge):

```
Same register row as photo 2995 (see that section for the full row). The annotation strip reads: "Husband / Occ / Resident / Nation / Age / Birthplace / Wife / Resident / Birthplace / Age / When Married — James H. Munce, farmer, Kent Co., Amer., 25, Kent Co. — Hester A. Cork, Kent Co., Kent Co., 22 — Oct 14, 1862 — Parents: Robert & Jemina; Perry & Hannah — Nation Amer. — Race white — By Whom Married: Wm Bishop, Methodist Episcopal — Where: Smyrna — Date of Cert. Oct 16, 1862 — Date of Registration Mar 3, 1863."
```

### Photo 3536 — RETIRED BY MERGE into photo 3542 (P03, same_scan)

Both records carry the identical transcription; the survivor keeps it. The retired row's copy is preserved here.

Image file of the retired record (file stays in the repo; only the 9 R1 removal files are git rm'd): `assets/archive_media/documents/TH-266-12525-9576-7.jpg`

unified_photo_catalog row (retired):
```json
{
 "approximate_year": "Marriage",
 "asset_type": "document",
 "canonical_photo_id": null,
 "category": "documents",
 "confidence_score": 1.0,
 "contains_face": 0,
 "created_at": "2026-09-08 00:59:42",
 "dataset_source": "Ancestry.com Delaware Census Records",
 "dates_mentioned": "Marriage",
 "dedup_type": "canonical",
 "document_type": "marriage_certificate",
 "duplicate_cluster_id": null,
 "face_context": "none",
 "file_size_bytes": 315280,
 "flag_for_human_review": 0,
 "given_names": "Amanda Jackson",
 "is_primary_copy": 1,
 "local_image_path": "assets/archive_media/documents/TH-266-12525-9576-7.jpg",
 "mime_type": "image/jpeg",
 "normalized_filename": "TH-266-12525-9576-7.jpg",
 "original_filename": "TH-266-12525-9576-7.jpg",
 "photo_id": 3536,
 "primary_person_id": null,
 "primary_person_name": "Amanda Jackson",
 "routing_target": "documents",
 "sha256_hash": "42487d3ab5978eb5f70a09eee23124445f2b9323b11731cf7ab7233d1b40bb64",
 "source_url": "https://www.ancestry.com/discoveryui-content/view/900018681:61368",
 "subject_names": "Marriage Federal Census - Amanda Jackson Household",
 "subtype": "marriage_certificate",
 "surname": "Davis",
 "transcription": "STATE OF DELAWARE, BUREAU OF VITAL STATISTICS, CERTIFICATE OF MARRIAGE. Registered No. 36. / 1 DATE AND PLACE OF MARRIAGE: August 14, 1922, 8 P.M., Lewes, Lewes & Rehoboth Hundred, Sussex County, Del. / GROOM — 2 FULL NAME: Augustus Waples / 3 PRESENT RESIDENCE: Rehoboth, Sussex, Del. / 4 AGE AT LAST BIRTHDAY: 21 / 5 COLOR OR RACE: Col / 6 OCCUPATION: Labor / 7 NATIVITY: Delaware / 8 SINGLE: Single / 9 GROOM'S FATHER: George Waples, NATIVITY Delaware / 10 GROOM'S MOTHER: Emma Waples, NATIVITY Delaware / 11 NUMBER OF GROOM'S MARRIAGE: one / BRIDE — 12 FULL NAME: Amanda Jackson / 13 PRESENT RESIDENCE: Rehoboth, Sussex, Del. / 14 AGE AT LAST BIRTHDAY: 18 / 15 COLOR OR RACE: Col / 16 NATIVITY: Delaware / 17 SINGLE: Single / 18 BRIDE'S MAIDEN NAME: Amanda Jackson / 19 BRIDE'S FATHER: Harry Jackson, NATIVITY Delaware / 20 BRIDE'S MOTHER: Ebbett Jackson [as written], NATIVITY Delaware / 21 NUMBER OF BRIDE'S MARRIAGE: one / 22 [certification] Rev. J. M. Holland (Person performing ceremony) / 23 Residence: Lewes, Sussex, Del. / 25 Witness: John [surname partly illegible], Residence Lewes, Delaware / Filed August 15, 1922 / Local Registrar: [signature illegible] / Dist. No. 3, Sussex Co."
}
```

photo_catalog row (retired):
```json
{
 "approximate_year": "Marriage",
 "asset_type": "document",
 "confidence_score": 1.0,
 "contains_face": 0,
 "dataset_source": "Ancestry.com Delaware Census Records",
 "dates_mentioned": "Marriage",
 "document_type": "marriage_certificate",
 "extracted_entities": null,
 "face_context": "none",
 "flag_for_human_review": 0,
 "local_image_path": "assets/archive_media/documents/TH-266-12525-9576-7.jpg",
 "location": "Sussex County, Delaware",
 "maiden_name": null,
 "married_surname": null,
 "media_type": "documents",
 "photo_id": 3536,
 "primary_person_id": null,
 "primary_person_name": "Amanda Jackson",
 "routing_target": "documents",
 "source_url": "https://www.ancestry.com/discoveryui-content/view/900018681:61368",
 "subject_names": "Marriage Federal Census - Amanda Jackson Household",
 "subtype": "marriage_certificate",
 "title_or_caption": "Marriage Federal Census - Amanda Jackson Household",
 "transcript": "STATE OF DELAWARE, BUREAU OF VITAL STATISTICS, CERTIFICATE OF MARRIAGE. Registered No. 36. / 1 DATE AND PLACE OF MARRIAGE: August 14, 1922, 8 P.M., Lewes, Lewes & Rehoboth Hundred, Sussex County, Del. / GROOM — 2 FULL NAME: Augustus Waples / 3 PRESENT RESIDENCE: Rehoboth, Sussex, Del. / 4 AGE AT LAST BIRTHDAY: 21 / 5 COLOR OR RACE: Col / 6 OCCUPATION: Labor / 7 NATIVITY: Delaware / 8 SINGLE: Single / 9 GROOM'S FATHER: George Waples, NATIVITY Delaware / 10 GROOM'S MOTHER: Emma Waples, NATIVITY Delaware / 11 NUMBER OF GROOM'S MARRIAGE: one / BRIDE — 12 FULL NAME: Amanda Jackson / 13 PRESENT RESIDENCE: Rehoboth, Sussex, Del. / 14 AGE AT LAST BIRTHDAY: 18 / 15 COLOR OR RACE: Col / 16 NATIVITY: Delaware / 17 SINGLE: Single / 18 BRIDE'S MAIDEN NAME: Amanda Jackson / 19 BRIDE'S FATHER: Harry Jackson, NATIVITY Delaware / 20 BRIDE'S MOTHER: Ebbett Jackson [as written], NATIVITY Delaware / 21 NUMBER OF BRIDE'S MARRIAGE: one / 22 [certification] Rev. J. M. Holland (Person performing ceremony) / 23 Residence: Lewes, Sussex, Del. / 25 Witness: John [surname partly illegible], Residence Lewes, Delaware / Filed August 15, 1922 / Local Registrar: [signature illegible] / Dist. No. 3, Sussex Co.",
 "transcription_confidence": null
}
```

person_photos rows on the retired record: []

Link actions: []

Auxiliary rows on the retired record (deleted with it; the survivor's own auxiliary rows are untouched):
```json
{
 "document_records": [],
 "face_embeddings": [],
 "photo_surnames": [
  {
   "is_primary": 1,
   "photo_id": 3536,
   "surname": "Davis"
  }
 ]
}
```

### Photo 3434 — RETIRED BY MERGE into photo 3704 (P04, same_scan)

Both records carry the identical transcription; the survivor keeps it. The retired row's copy is preserved here.

Image file of the retired record (file stays in the repo; only the 9 R1 removal files are git rm'd): `assets/archive_media/documents/TH-266-12314-8855-84.jpg`

unified_photo_catalog row (retired):
```json
{
 "approximate_year": "Marriage",
 "asset_type": "document",
 "canonical_photo_id": null,
 "category": "documents",
 "confidence_score": 1.0,
 "contains_face": 0,
 "created_at": "2026-09-08 00:06:49",
 "dataset_source": "Ancestry.com Delaware Census Records",
 "dates_mentioned": "Marriage",
 "dedup_type": "canonical",
 "document_type": "marriage_certificate",
 "duplicate_cluster_id": null,
 "face_context": "none",
 "file_size_bytes": 266932,
 "flag_for_human_review": 0,
 "given_names": "Hersel",
 "is_primary_copy": 1,
 "local_image_path": "assets/archive_media/documents/TH-266-12314-8855-84.jpg",
 "mime_type": "image/jpeg",
 "normalized_filename": "TH-266-12314-8855-84.jpg",
 "original_filename": "TH-266-12314-8855-84.jpg",
 "photo_id": 3434,
 "primary_person_id": 8158,
 "primary_person_name": "Hersel R. Davis",
 "routing_target": "documents",
 "sha256_hash": "3378ba3667a932bb1ffa0dfebd581e5d27208d6aaa618048645bce8f662092c0",
 "source_url": "https://www.ancestry.com/discoveryui-content/view/1050108763:61368",
 "subject_names": "Marriage Federal Census - Hersel Davis Household",
 "subtype": "marriage_certificate",
 "surname": "Davis",
 "transcription": "CERTIFICATE OF MARRIAGE, STATE OF DELAWARE, BOARD OF HEALTH. FILE NO. 2382. / 1. PLACE OF MARRIAGE: (A) COUNTY Kent; (B) CITY OR TOWN Harrington; (C) HUNDRED Mispillion / 2. DATE OF MARRIAGE: August 8, 1952, A.M. 9:00 / GROOM — 3. FULL NAME: Maurice Allen Mosley / 4. RESIDENCE: State Delaware, County Sussex, City or Town Millsboro / 5. COLOR OR RACE: Negro / 6. AGE LAST BIRTHDAY: 18 / 7. BIRTH DATE: August 15 [year not entered legibly] / 8. PREVIOUS MARITAL STATUS: Single / 10. BIRTHPLACE: Millsboro, Delaware / 12. INDUSTRY OR BUSINESS: Labor / FATHER — 13. NAME: Hersel Davis / 14. NATIVITY: Delaware / MOTHER — 15. NAME: Myrtle Davis / 16. NATIVITY: Delaware / BRIDE — 17. MAIDEN NAME: Ardith P. Harmon / 18. RESIDENCE: State Delaware, County Sussex, City or Town Millsboro / 19. COLOR OR RACE: Negro / 20. AGE LAST BIRTHDAY: 18 / 21. BIRTH DATE: July 22 [year not entered legibly] / 22. PREVIOUS MARITAL STATUS: Single / 23. NUMBER OF THIS MARRIAGE: 1 / 24. BIRTHPLACE: Millsboro, Delaware / 26. INDUSTRY OR BUSINESS: House wife / FATHER — 27. NAME: Oscar P. Harmon / 28. NATIVITY: Delaware / MOTHER — 29. NAME: Lillian Harmon / 30. NATIVITY: Delaware / 31. [certification] Thaddeus Hackett, Minister (Person performing ceremony) / 33. RESIDENCE: Harrington, Kent County, Del. / 34. WITNESSES: Naomi Cornish [reading uncertain]; Esther Hackett — RESIDENCE: Harrington / Local Registrar: Helen A. Moon [as written] / DIST. NO. 4, Kent Co. / FILED Aug 20, 1952 / [stamp:] STATE BOARD OF HEALTH, VITAL STATISTICS DEPARTMENT, NOV 6 — 1952"
}
```

photo_catalog row (retired):
```json
{
 "approximate_year": "Marriage",
 "asset_type": "document",
 "confidence_score": 1.0,
 "contains_face": 0,
 "dataset_source": "Ancestry.com Delaware Census Records",
 "dates_mentioned": "Marriage",
 "document_type": "marriage_certificate",
 "extracted_entities": null,
 "face_context": "none",
 "flag_for_human_review": 0,
 "local_image_path": "assets/archive_media/documents/TH-266-12314-8855-84.jpg",
 "location": "Sussex County, Delaware",
 "maiden_name": null,
 "married_surname": null,
 "media_type": "documents",
 "photo_id": 3434,
 "primary_person_id": 8158,
 "primary_person_name": "Hersel R. Davis",
 "routing_target": "documents",
 "source_url": "https://www.ancestry.com/discoveryui-content/view/1050108763:61368",
 "subject_names": "Marriage Federal Census - Hersel Davis Household",
 "subtype": "marriage_certificate",
 "title_or_caption": "Marriage Federal Census - Hersel Davis Household",
 "transcript": "CERTIFICATE OF MARRIAGE, STATE OF DELAWARE, BOARD OF HEALTH. FILE NO. 2382. / 1. PLACE OF MARRIAGE: (A) COUNTY Kent; (B) CITY OR TOWN Harrington; (C) HUNDRED Mispillion / 2. DATE OF MARRIAGE: August 8, 1952, A.M. 9:00 / GROOM — 3. FULL NAME: Maurice Allen Mosley / 4. RESIDENCE: State Delaware, County Sussex, City or Town Millsboro / 5. COLOR OR RACE: Negro / 6. AGE LAST BIRTHDAY: 18 / 7. BIRTH DATE: August 15 [year not entered legibly] / 8. PREVIOUS MARITAL STATUS: Single / 10. BIRTHPLACE: Millsboro, Delaware / 12. INDUSTRY OR BUSINESS: Labor / FATHER — 13. NAME: Hersel Davis / 14. NATIVITY: Delaware / MOTHER — 15. NAME: Myrtle Davis / 16. NATIVITY: Delaware / BRIDE — 17. MAIDEN NAME: Ardith P. Harmon / 18. RESIDENCE: State Delaware, County Sussex, City or Town Millsboro / 19. COLOR OR RACE: Negro / 20. AGE LAST BIRTHDAY: 18 / 21. BIRTH DATE: July 22 [year not entered legibly] / 22. PREVIOUS MARITAL STATUS: Single / 23. NUMBER OF THIS MARRIAGE: 1 / 24. BIRTHPLACE: Millsboro, Delaware / 26. INDUSTRY OR BUSINESS: House wife / FATHER — 27. NAME: Oscar P. Harmon / 28. NATIVITY: Delaware / MOTHER — 29. NAME: Lillian Harmon / 30. NATIVITY: Delaware / 31. [certification] Thaddeus Hackett, Minister (Person performing ceremony) / 33. RESIDENCE: Harrington, Kent County, Del. / 34. WITNESSES: Naomi Cornish [reading uncertain]; Esther Hackett — RESIDENCE: Harrington / Local Registrar: Helen A. Moon [as written] / DIST. NO. 4, Kent Co. / FILED Aug 20, 1952 / [stamp:] STATE BOARD OF HEALTH, VITAL STATISTICS DEPARTMENT, NOV 6 — 1952",
 "transcription_confidence": null
}
```

person_photos rows on the retired record: [{"row_id": 208167, "person_id": 8158, "person_name": "Hersel R. Davis", "is_primary": 0, "confidence_score": 1.0}]

Link actions: [{"row_id": 208167, "person_id": 8158, "person_name": "Hersel R. Davis", "action": "move"}]

Auxiliary rows on the retired record (deleted with it; the survivor's own auxiliary rows are untouched):
```json
{
 "document_records": [],
 "face_embeddings": [
  {
   "engine": "onnx_mobilefacenet",
   "face_index": 0,
   "id": 2863,
   "person_id": 8158,
   "person_name": "Hersel R. Davis",
   "photo_id": 3434
  }
 ],
 "photo_surnames": [
  {
   "is_primary": 1,
   "photo_id": 3434,
   "surname": "Davis"
  }
 ]
}
```

### Photo 2822 — RETIRED BY MERGE into photo 2823 (P05, same_scan)

Both records carry the identical transcription; the survivor keeps it. The retired row's copy is preserved here.

Image file of the retired record (file stays in the repo; only the 9 R1 removal files are git rm'd): `assets/archive_media/people/Ebony_Page_42.jpg`

unified_photo_catalog row (retired):
```json
{
 "approximate_year": "1952",
 "asset_type": "photograph",
 "canonical_photo_id": 2822,
 "category": "documents",
 "confidence_score": 1.0,
 "contains_face": 1,
 "created_at": "2026-09-02 22:11:52",
 "dataset_source": "mitsawokett",
 "dates_mentioned": "[\"1952\"]",
 "dedup_type": "canonical",
 "document_type": "magazine_page",
 "duplicate_cluster_id": null,
 "face_context": "embedded_photo",
 "file_size_bytes": 146866,
 "flag_for_human_review": 0,
 "given_names": "",
 "is_primary_copy": 1,
 "local_image_path": "assets/archive_media/people/Ebony_Page_42.jpg",
 "mime_type": "image/jpeg",
 "normalized_filename": "Ebony_Page_42.jpg",
 "original_filename": "mitsawokett_EbonyPage42 copy.jpg",
 "photo_id": 2822,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "photos",
 "sha256_hash": "1845c823c21f51a95e0184b8981d619d66f8004e845f10093253fa2f7275ee17",
 "source_url": "",
 "subject_names": "Ebony Page",
 "subtype": "magazine_page",
 "surname": "",
 "transcription": "Headline and photo captions verbatim: \"AMERICA'S OLDEST NEGRO COMMUNITY / Gouldtown traces its history back 250 years, began with an interracial marriage / Deserted log cabin built in colonial times is mute reminder of early history of storied New Jersey community, now a 250-year-old settlement whose 3,000 inhabitants are light-skinned descendants of original settlers. / Modern five-room house is home of textile worker Nelson Gould, his wife and daughter, Matilda, three of 800 living descendants of Gould, the 'black coachman' for whom the settlement was named. According to legend, most Goulds in U. S. had origin in town. / Garageman Clayton R. Gould also farms 15-acre plot, leaves village only to take vacations. / Oldest citizen Mrs. Emma Gould Durrisoe, 82, has never left settlement, spends much of time on veranda in 200-year-old rocker. / Foundry moulder Fenwick Wright bears name after Gouldtown founder John Fenwick, who arrived in America in 1675. / Model Bernice Herrod commutes to Philadelphia where she is employed at Temple University School of Fine Art.\" Body text (in-copyright magazine article; full-substance summary): Gouldtown, N.J., a farm community 40 miles from Philadelphia, is presented as possibly the oldest colored settlement in America; the land was bought by founder John Fenwick in 1675, and the community took its name from a Black man named Gould who married Elizabeth Fenwick, the wealthy colonist's granddaughter — a union that caused a scandal; over 800 Goulds still live in the five square miles, with 1,000 Pierces, 300 Murrays, 200 Cuffs, and 100 Wrights (the five principal family names); the town reared a Methodist bishop, one of the first colored chaplains in the U.S. Army, and Seneca Bishop, probably the first colored postmaster in the country."
}
```

photo_catalog row (retired):
```json
{
 "approximate_year": "1952",
 "asset_type": "photograph",
 "confidence_score": 1.0,
 "contains_face": 0,
 "dataset_source": "mitsawokett",
 "dates_mentioned": null,
 "document_type": "magazine_page",
 "extracted_entities": null,
 "face_context": "none",
 "flag_for_human_review": 0,
 "local_image_path": "assets/archive_media/people/Ebony_Page_42.jpg",
 "location": null,
 "maiden_name": null,
 "married_surname": "",
 "media_type": "photos",
 "photo_id": 2822,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "photos",
 "source_url": "",
 "subject_names": "Ebony Page",
 "subtype": "magazine_page",
 "title_or_caption": "Ebony_Page_42.jpg",
 "transcript": "Headline and photo captions verbatim: \"AMERICA'S OLDEST NEGRO COMMUNITY / Gouldtown traces its history back 250 years, began with an interracial marriage / Deserted log cabin built in colonial times is mute reminder of early history of storied New Jersey community, now a 250-year-old settlement whose 3,000 inhabitants are light-skinned descendants of original settlers. / Modern five-room house is home of textile worker Nelson Gould, his wife and daughter, Matilda, three of 800 living descendants of Gould, the 'black coachman' for whom the settlement was named. According to legend, most Goulds in U. S. had origin in town. / Garageman Clayton R. Gould also farms 15-acre plot, leaves village only to take vacations. / Oldest citizen Mrs. Emma Gould Durrisoe, 82, has never left settlement, spends much of time on veranda in 200-year-old rocker. / Foundry moulder Fenwick Wright bears name after Gouldtown founder John Fenwick, who arrived in America in 1675. / Model Bernice Herrod commutes to Philadelphia where she is employed at Temple University School of Fine Art.\" Body text (in-copyright magazine article; full-substance summary): Gouldtown, N.J., a farm community 40 miles from Philadelphia, is presented as possibly the oldest colored settlement in America; the land was bought by founder John Fenwick in 1675, and the community took its name from a Black man named Gould who married Elizabeth Fenwick, the wealthy colonist's granddaughter — a union that caused a scandal; over 800 Goulds still live in the five square miles, with 1,000 Pierces, 300 Murrays, 200 Cuffs, and 100 Wrights (the five principal family names); the town reared a Methodist bishop, one of the first colored chaplains in the U.S. Army, and Seneca Bishop, probably the first colored postmaster in the country.",
 "transcription_confidence": null
}
```

person_photos rows on the retired record: []

Link actions: []

Auxiliary rows on the retired record (deleted with it; the survivor's own auxiliary rows are untouched):
```json
{
 "document_records": [
  {
   "doc_id": 137,
   "doc_typology": "historical_document",
   "photo_id": 2822,
   "record_date": null,
   "title": "Ebony Page 42.jpg"
  }
 ],
 "face_embeddings": [],
 "photo_surnames": []
}
```

### Photo 3078 — RETIRED BY MERGE into photo 3064 (P06, same_scan)

PAIR_READS.md Pair B: the retired record is a cropped enlargement of a single entry (entry 98, Pierce/Carey) out of the survivor's full Boston marriage register page. The survivor keeps its full-page text; the retired strip text is preserved here.

Image file of the retired record (file stays in the repo; only the 9 R1 removal files are git rm'd): `assets/archive_media/people/Pierce_Phillip_Stub_2.jpg`

unified_photo_catalog row (retired):
```json
{
 "approximate_year": "2013",
 "asset_type": "photograph",
 "canonical_photo_id": 3078,
 "category": "documents",
 "confidence_score": 1.0,
 "contains_face": 0,
 "created_at": "2026-09-02 22:11:52",
 "dataset_source": "mitsawokett",
 "dates_mentioned": "[\"2013\"]",
 "dedup_type": "canonical",
 "document_type": "marriage_register_page",
 "duplicate_cluster_id": null,
 "face_context": "none",
 "file_size_bytes": 387394,
 "flag_for_human_review": 0,
 "given_names": "Phillip Stub 2",
 "is_primary_copy": 1,
 "local_image_path": "assets/archive_media/people/Pierce_Phillip_Stub_2.jpg",
 "mime_type": "image/jpeg",
 "normalized_filename": "Pierce_Phillip_Stub_2.jpg",
 "original_filename": "mitsawokett_Pierce_Phillip_stub2.jpg",
 "photo_id": 3078,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "photos",
 "sha256_hash": "5f7d4ed761476b9b8e8bd62f89873d2596d4ec97a7b441ff3bca7318e1bfe432",
 "source_url": "",
 "subject_names": "Phillip Stub 2 Pierce",
 "subtype": "marriage_register_page",
 "surname": "Pierce",
 "transcription": "98 / July 2nd / Philip Pierce (Col'd.) — Margaret Carey (White) / Residence: Boston — [bride] \" [ditto] / Ages: 28 — 24 / Occupation: Teamster / Place of Birth: Princeton, N.J. — England / Names of Parents: Richard — Permelia / Dennis — Ellen / What Marriage: 1st — \" [ditto]"
}
```

photo_catalog row (retired):
```json
{
 "approximate_year": "2013",
 "asset_type": "photograph",
 "confidence_score": 1.0,
 "contains_face": 0,
 "dataset_source": "mitsawokett",
 "dates_mentioned": null,
 "document_type": "marriage_register_page",
 "extracted_entities": null,
 "face_context": "none",
 "flag_for_human_review": 0,
 "local_image_path": "assets/archive_media/people/Pierce_Phillip_Stub_2.jpg",
 "location": null,
 "maiden_name": null,
 "married_surname": "Pierce",
 "media_type": "photos",
 "photo_id": 3078,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "photos",
 "source_url": "",
 "subject_names": "Phillip Stub 2 Pierce",
 "subtype": "marriage_register_page",
 "title_or_caption": "Pierce_Phillip_Stub_2.jpg",
 "transcript": "98 / July 2nd / Philip Pierce (Col'd.) — Margaret Carey (White) / Residence: Boston — [bride] \" [ditto] / Ages: 28 — 24 / Occupation: Teamster / Place of Birth: Princeton, N.J. — England / Names of Parents: Richard — Permelia / Dennis — Ellen / What Marriage: 1st — \" [ditto]",
 "transcription_confidence": null
}
```

person_photos rows on the retired record: []

Link actions: []

Auxiliary rows on the retired record (deleted with it; the survivor's own auxiliary rows are untouched):
```json
{
 "document_records": [
  {
   "doc_id": 330,
   "doc_typology": "historical_document",
   "photo_id": 3078,
   "record_date": null,
   "title": "Pierce Phillip Stub 2.jpg"
  }
 ],
 "face_embeddings": [],
 "photo_surnames": [
  {
   "is_primary": 0,
   "photo_id": 3078,
   "surname": "Pierce"
  }
 ]
}
```

Retired record's transcription (full, from unified_photo_catalog):

```
98 / July 2nd / Philip Pierce (Col'd.) — Margaret Carey (White) / Residence: Boston — [bride] " [ditto] / Ages: 28 — 24 / Occupation: Teamster / Place of Birth: Princeton, N.J. — England / Names of Parents: Richard — Permelia / Dennis — Ellen / What Marriage: 1st — " [ditto]
```

Survivor photo 3064's transcription (full, as it stands after the merge):

```
Columns: No. / Date of Marriage / Names, Surnames, and Color of Groom and Bride / Residence of Each at Time of Marriage / Age of Each in Years / Occupation of Each / Place of Birth of Each / Names of Parents / What Marriage, Whether 1st, 2d, 3d, &c. / Name and Official Station of Person by Whom Married.
83 — June 26th — Patrick Goode (Woburn, 28, Currier, b. Ireland, s. of William & Mary) — Bridget Glynn (Boston, 26, b. Ireland, d. of Patrick & Bridget) — 1st / 1st — Rev. P. O'Beirne, Boston
84 — May 6th — Franklin Butterfield (Boston, 45, Police Officer, b. Goffstown, N.H., s. of Stephen & Mary) — Mary Lander (Boston, 28, b. [illegible] N.Y., d. of James & Nancy) — 2nd / 1st — Charles Y. [surname illegible], Boston
85 — March 5th — William M. Fraser (Exeter, N.H., 24, Carriage-builder, b. St. John, N.B., s. of Robert & Mary) — Mary Jane Armstrong (Boston, 23, b. St. John, N.B., d. of James & Isabel) — 1st / 1st — Edward A. [surname illegible], Boston
86 — March 21st — Joseph T. Crowell (Boston, 22, Printer, b. Provincetown, s. of Anson [?] & Rebecca) — Lavinia Wentworth (Boston, 17, b. Boston, d. of John & Louisa) — 1st / 1st — [ditto]
87 — March 25th — William H. Spear (Boston, 32, Police Officer, b. Bedford, N.Y., s. of William A. [?] & Sarah) — Elizabeth A. Ottignon [as written] (Boston, 24, b. Boston, d. of William & Mary) — 2nd / 1st — [ditto]
88 — April 3d — Charles P. Harding (Boston, 23, Merchant, b. Boston, s. of William B. & Elizabeth H.) — Effie E. Wentworth (Boston, 19, b. Boston, d. of John & Eliza L.) — 1st / 1st — [ditto]
89 — April 3d — Orville Woodsum (Boston, 28, Teamster, b. Waterboro, Me., s. of Peter & Lucretia) — Eunice Chadbourne (Waterboro, Me., 22, b. Waterboro, Me., d. of Joseph C. & Mary A.) — 1st / 1st — [ditto]
90 — April 27th — James C. Chadwick (Boston, 28, Tailor, b. Sandwich, s. of Joshua T. & Elizabeth) — Anna E. Safford (Boston, 24, b. Enosburgh, Vt., d. of Warner & Eliza) — 1st / 1st — [ditto]
91 — July 14th — Edmund Roach (Boston, 46, Laborer, b. Ireland, s. of David & Mary) — Margaret Mann (Boston, 40, b. Ireland, d. of Daniel & Mary Sullivan) — 2nd / [ditto] — N. A. Apollonio [as written], Justice of the Peace
92 — April 7th — Henry B. Evert (Boston, 35, Musician, b. Boston, s. of Henry W. & Wilhelmine) — Ada B. Sladen (Boston, 20, b. Concord, N.H., d. of Byron & Allie) — 2nd / 1st — Rev. Geo. L. Chaney [as written], Boston
93 — May 8th — George F. Stetson (Somerville, 35, Carpenter, b. Hanover, s. of Roger & Susan) — Harriet E. Roby (Boston, 20, b. Nashua, N.H., d. of David T. & Harriet H.) — 1st / 1st — [ditto]
94 — July 10th — Edwin R. Nichols (Boston, 28, Clerk, b. Westminster, Vt., s. of Reba [as written] & Elizabeth B.) — A. Eliza Cooke (Boston, 23, b. Boston, d. of Handy & Priscilla) — 1st / 1st — [ditto]
95 — June 30th — John Markley [as written] (Cambridgeport, 21, Butcher, b. Halifax, N.S., s. of John & Joanna) — Honora McBarrow (Boston, 27, b. Ireland, d. of John & Mary) — 1st / 1st — W. J. Daly, Boston
96 — July 1st — Patrick J. Kerwin (Portland, Me., 24, Moulder, b. St. Andrews, N.B., s. of Patrick & Elizabeth) — Delia Campion (Boston, 20, b. Ireland, d. of James & Ellen) — 1st / 1st — [ditto]
97 — July 1st — John Vogel (Quincy, 26, Granite Worker, b. E. Cambridge, s. of Adam & Catharine) — Mary Lyons (Boston, 21, b. Prince Edward Island, d. of Dennis & Margaret) — 1st / 1st — [ditto]
98 — July 2nd — Philip Pierce (Col'd.) (Boston, 28, Teamster, b. Princeton, N.J., s. of Richard & Permelia) — Margaret Carey (White) (Boston, 24, b. England, d. of Dennis & Ellen) — 1st / 1st — [ditto]
99 — July 3d — John Minahan (Boston, 27, Laborer, b. Ireland, s. of John & Honora) — Margaret King (Boston, 28, b. Ireland, d. of John & Julia) — 1st / 1st — [ditto]
100 — July 3d — John Burke (Boston, 26, Teamster, b. Ireland, s. of Thomas & Bridget) — Hannah Duffy (Boston, 28, b. Ireland, d. of Matthew & Mary) — 1st / 1st — [ditto]
[Attestation:] I hereby certify that the above return is correct, according to the best of my knowledge and belief. [—] Clerk.
```

### Photo 3574 — RETIRED BY MERGE into photo 3442 (P07, stub_vs_image)

Stub-vs-image pair: the survivor is the image record. The stub's card text does NOT carry over; it is preserved here in full.

Image file of the retired record (file stays in the repo; only the 9 R1 removal files are git rm'd): `assets/archive_media/documents/Record_Ethel_Clark_992553817.json`

unified_photo_catalog row (retired):
```json
{
 "approximate_year": "Record",
 "asset_type": "document",
 "canonical_photo_id": null,
 "category": "documents",
 "confidence_score": 1.0,
 "contains_face": 0,
 "created_at": "2026-09-08 01:08:56",
 "dataset_source": "Ancestry.com Delaware Census Records",
 "dates_mentioned": "Record",
 "dedup_type": "canonical",
 "document_type": "no_image_index_stub",
 "duplicate_cluster_id": null,
 "face_context": "none",
 "file_size_bytes": 0,
 "flag_for_human_review": 0,
 "given_names": "Ethel Clark",
 "is_primary_copy": 1,
 "local_image_path": "assets/archive_media/documents/Record_Ethel_Clark_992553817.json",
 "mime_type": "application/json",
 "normalized_filename": "Record_Ethel_Clark_992553817.json",
 "original_filename": "Record_Ethel_Clark_992553817.json",
 "photo_id": 3574,
 "primary_person_id": 8192,
 "primary_person_name": "Ethel Gwendolyn Clark",
 "routing_target": "documents",
 "sha256_hash": "",
 "source_url": "https://www.ancestry.com/discoveryui-content/view/992553817:61253",
 "subject_names": "Record Federal Census - Ethel Clark Household",
 "subtype": "no_image_index_stub",
 "surname": "Davis",
 "transcription": "## Record United States Federal Census - Ethel Clark Household\n**Jurisdiction**: Sussex County, Delaware\n**Archival Citation**: New Jersey State Archives; Trenton, New Jersey; Marriage Indexes; Index Type: Bride; Year Range: 1938; Surname Range: A - Z; Reel Number: 36\n\n### Individual Classification\n- **Primary Name**: Ethel Clark\n- **Age in Record**: N/A\n- **Birthplace**: Delaware\n- **Racial Designation**: `Not Specified`\n- **Marital Status**: N/A\n- **Relation to Head of House**: N/A\n\n---\n*Source: Ancestry.com Delaware Federal Census Archive & NARA Microfilm Scans.*"
}
```

photo_catalog row (retired):
```json
{
 "approximate_year": "Record",
 "asset_type": "document",
 "confidence_score": 1.0,
 "contains_face": 0,
 "dataset_source": "Ancestry.com Delaware Census Records",
 "dates_mentioned": "Record",
 "document_type": "no_image_index_stub",
 "extracted_entities": null,
 "face_context": "none",
 "flag_for_human_review": 0,
 "local_image_path": "assets/archive_media/documents/Record_Ethel_Clark_992553817.json",
 "location": "Sussex County, Delaware",
 "maiden_name": null,
 "married_surname": null,
 "media_type": "documents",
 "photo_id": 3574,
 "primary_person_id": 8192,
 "primary_person_name": "Ethel Gwendolyn Clark",
 "routing_target": "documents",
 "source_url": "https://www.ancestry.com/discoveryui-content/view/992553817:61253",
 "subject_names": "Record Federal Census - Ethel Clark Household",
 "subtype": "no_image_index_stub",
 "title_or_caption": "New Jersey Marriage Index - Ethel Clark & Harry Davis (1938)",
 "transcript": "## Record United States Federal Census - Ethel Clark Household\n**Jurisdiction**: Sussex County, Delaware\n**Archival Citation**: New Jersey State Archives; Trenton, New Jersey; Marriage Indexes; Index Type: Bride; Year Range: 1938; Surname Range: A - Z; Reel Number: 36\n\n### Individual Classification\n- **Primary Name**: Ethel Clark\n- **Age in Record**: N/A\n- **Birthplace**: Delaware\n- **Racial Designation**: `Not Specified`\n- **Marital Status**: N/A\n- **Relation to Head of House**: N/A\n\n---\n*Source: Ancestry.com Delaware Federal Census Archive & NARA Microfilm Scans.*",
 "transcription_confidence": null
}
```

person_photos rows on the retired record: [{"row_id": 208304, "person_id": 8192, "person_name": "Ethel Gwendolyn Clark", "is_primary": 0, "confidence_score": 1.0}]

Link actions: [{"row_id": 208304, "person_id": 8192, "person_name": "Ethel Gwendolyn Clark", "action": "move"}]

Auxiliary rows on the retired record (deleted with it; the survivor's own auxiliary rows are untouched):
```json
{
 "document_records": [],
 "face_embeddings": [],
 "photo_surnames": [
  {
   "is_primary": 1,
   "photo_id": 3574,
   "surname": "Davis"
  }
 ]
}
```

Retired record's transcription (full, from unified_photo_catalog):

```
## Record United States Federal Census - Ethel Clark Household
**Jurisdiction**: Sussex County, Delaware
**Archival Citation**: New Jersey State Archives; Trenton, New Jersey; Marriage Indexes; Index Type: Bride; Year Range: 1938; Surname Range: A - Z; Reel Number: 36

### Individual Classification
- **Primary Name**: Ethel Clark
- **Age in Record**: N/A
- **Birthplace**: Delaware
- **Racial Designation**: `Not Specified`
- **Marital Status**: N/A
- **Relation to Head of House**: N/A

---
*Source: Ancestry.com Delaware Federal Census Archive & NARA Microfilm Scans.*
```

Survivor photo 3442's transcription (full, as it stands after the merge):

```
INDEX OF MARRIAGES IN NEW JERSEY — 1938. [Columns:] SURNAME OF WIFE BEFORE MARRIAGE | CHRISTIAN NAME | SURNAME OF HUSBAND | CHRISTIAN NAME.
Left page, first rows: Cilurso, Teresa — VanGorder, Samuel Jr; Ciluzzi, Helen — DeGirolamo, James H; Cimbala, Anna — Poli, Lawrence L; Ciminale, Anna — Vettese, Anthony P; Ciminello, Yolanda — Pecoraro, Carl; Cimirro, Rose — Giordano, Alfred; Cimitile, Agnes — Wedra, Charles; Cimmello, Marie — D'Apolito, Alfonso F; Cimochowski, Sophie — Tulko, Walter. [The page continues through the Ci– surnames to Clapp, Clare, and the Clark brides.]
Clark brides (verified block; a blank Christian-name cell repeats the name above it): Dorothy — Jeffers, Richard J; [Dorothy] — Rambo, William S. Jr; Elizabeth — Davison, Lawrence; [Elizabeth] — Emann, William F; Elva — Scruggs, Samuel T; Esther — Seiferman, Albert; Ethel — Brower, John A; **[Ethel] — Davis, Harry**; Eugenia — McCoy, Fletcher J. Jr; **Evelyn — Davis, Clarence**; [Evelyn] — Miller, John V; Frances — Spaulding, Edwin T; [Frances] — VanAntwerpen, William; Gwendolyn — Jones, Herman E; Grace — Bogert, Eugene C; Hallie — Turner, Edward; Helen — Gibbins, William A.
Right page, first rows: Clark, Jean — Kane, Joseph C; Katherine — Munyan, Benjamin F; Lillian — Godfrey, Norman L; Loretta — Greco, Michael; Lucille — Wade, Horace J; Margaret — Geary, Robert T; [Clark] — Hyman, Richard; [Clark] — Kernan, Harry F. [No husband surnamed Davis appears anywhere else on either page; both husband-surname columns were scanned in full.]
```

### Photo 3642 — RETIRED BY MERGE into photo 3640 (P08, stub_vs_image)

Stub-vs-image pair: the survivor is the image record. The stub's card text does NOT carry over; it is preserved here in full.

Image file of the retired record (file stays in the repo; only the 9 R1 removal files are git rm'd): `assets/archive_media/documents/Record_Charles_Marshall_Coursey_104134.json`

unified_photo_catalog row (retired):
```json
{
 "approximate_year": "Record",
 "asset_type": "document",
 "canonical_photo_id": null,
 "category": "documents",
 "confidence_score": 1.0,
 "contains_face": 0,
 "created_at": "2026-09-08 01:30:46",
 "dataset_source": "Ancestry.com Delaware Census Records",
 "dates_mentioned": "Record",
 "dedup_type": "canonical",
 "document_type": "no_image_index_stub",
 "duplicate_cluster_id": null,
 "face_context": "none",
 "file_size_bytes": 0,
 "flag_for_human_review": 0,
 "given_names": "Charles Marshall Coursey",
 "is_primary_copy": 1,
 "local_image_path": "assets/archive_media/documents/Record_Charles_Marshall_Coursey_104134.json",
 "mime_type": "application/json",
 "normalized_filename": "Record_Charles_Marshall_Coursey_104134.json",
 "original_filename": "Record_Charles_Marshall_Coursey_104134.json",
 "photo_id": 3642,
 "primary_person_id": 8575,
 "primary_person_name": "Charles Davis Jr",
 "routing_target": "documents",
 "sha256_hash": "",
 "source_url": "https://www.ancestry.com/discoveryui-content/view/104134:1672",
 "subject_names": "Record Federal Census - Charles Marshall Coursey Household",
 "subtype": "no_image_index_stub",
 "surname": "Davis",
 "transcription": "## Record United States Federal Census - Charles Marshall Coursey Household\n**Jurisdiction**: Sussex County, Delaware\n**Archival Citation**: Delaware Public Archives; Dover, Delaware; Collection Number: Birth Certificates - Delayed - 11; Roll Number: 100\n\n### Individual Classification\n- **Primary Name**: Charles Marshall Coursey\n- **Age in Record**: N/A\n- **Birthplace**: Delaware\n- **Racial Designation**: `Not Specified`\n- **Marital Status**: N/A\n- **Relation to Head of House**: N/A\n\n---\n*Source: Ancestry.com Delaware Federal Census Archive & NARA Microfilm Scans.*"
}
```

photo_catalog row (retired):
```json
{
 "approximate_year": "Record",
 "asset_type": "document",
 "confidence_score": 1.0,
 "contains_face": 0,
 "dataset_source": "Ancestry.com Delaware Census Records",
 "dates_mentioned": "Record",
 "document_type": "no_image_index_stub",
 "extracted_entities": null,
 "face_context": "none",
 "flag_for_human_review": 0,
 "local_image_path": "assets/archive_media/documents/Record_Charles_Marshall_Coursey_104134.json",
 "location": "Sussex County, Delaware",
 "maiden_name": null,
 "married_surname": null,
 "media_type": "documents",
 "photo_id": 3642,
 "primary_person_id": 8575,
 "primary_person_name": "Charles Davis Jr",
 "routing_target": "documents",
 "source_url": "https://www.ancestry.com/discoveryui-content/view/104134:1672",
 "subject_names": "Record Federal Census - Charles Marshall Coursey Household",
 "subtype": "no_image_index_stub",
 "title_or_caption": "Delaware Delayed Birth Certificate Index - Charles Marshall Coursey (b. 6 Aug 1902)",
 "transcript": "## Record United States Federal Census - Charles Marshall Coursey Household\n**Jurisdiction**: Sussex County, Delaware\n**Archival Citation**: Delaware Public Archives; Dover, Delaware; Collection Number: Birth Certificates - Delayed - 11; Roll Number: 100\n\n### Individual Classification\n- **Primary Name**: Charles Marshall Coursey\n- **Age in Record**: N/A\n- **Birthplace**: Delaware\n- **Racial Designation**: `Not Specified`\n- **Marital Status**: N/A\n- **Relation to Head of House**: N/A\n\n---\n*Source: Ancestry.com Delaware Federal Census Archive & NARA Microfilm Scans.*",
 "transcription_confidence": null
}
```

person_photos rows on the retired record: [{"row_id": 208288, "person_id": 8575, "person_name": "Charles Davis Jr", "is_primary": 0, "confidence_score": 1.0}]

Link actions: [{"row_id": 208288, "person_id": 8575, "person_name": "Charles Davis Jr", "action": "delete_duplicate", "survivor_row_id": 208286}]

Auxiliary rows on the retired record (deleted with it; the survivor's own auxiliary rows are untouched):
```json
{
 "document_records": [],
 "face_embeddings": [],
 "photo_surnames": [
  {
   "is_primary": 1,
   "photo_id": 3642,
   "surname": "Davis"
  }
 ]
}
```

Retired record's transcription (full, from unified_photo_catalog):

```
## Record United States Federal Census - Charles Marshall Coursey Household
**Jurisdiction**: Sussex County, Delaware
**Archival Citation**: Delaware Public Archives; Dover, Delaware; Collection Number: Birth Certificates - Delayed - 11; Roll Number: 100

### Individual Classification
- **Primary Name**: Charles Marshall Coursey
- **Age in Record**: N/A
- **Birthplace**: Delaware
- **Racial Designation**: `Not Specified`
- **Marital Status**: N/A
- **Relation to Head of House**: N/A

---
*Source: Ancestry.com Delaware Federal Census Archive & NARA Microfilm Scans.*
```

Survivor photo 3640's transcription (full, as it stands after the merge):

```
CERTIFICATE OF DELAYED BIRTH REGISTRATION — STATE OF DELAWARE, BOARD OF HEALTH, BUREAU OF VITAL STATISTICS. No. 19710.
1. PLACE OF BIRTH: County Sussex; Hundred Indian River; City or Village nr. Millsboro; State of Delaware. 2. FULL NAME OF CHILD: Charles Marshall Coursey. 3. SEX: Male. 6. WAS MOTHER MARRIED TO FATHER OF THIS CHILD? Yes. 7. DATE OF BIRTH: Aug. 6, 1902.
FATHER — 8. FULL NAME: Charles L. Coursey. 9. PLACE OF RESIDENCE AT TIME OF THIS BIRTH: nr. Millsboro, Delaware. 10. COLOR OR RACE: Moor. 11. AGE WHEN CHILD WAS BORN: 32 (years). 12. BIRTHPLACE: Delaware [Sussex County, in pencil]. 13. OCCUPATION: Farmer [in pencil].
MOTHER — 14. FULL MAIDEN NAME: Carrie Wright. 15. PLACE OF RESIDENCE AT TIME OF THIS BIRTH: nr. Millsboro, Delaware. 16. COLOR OR RACE: Moor. 17. AGE WHEN CHILD WAS BORN: 31 (years). 18. BIRTHPLACE: Delaware [Sussex County, in pencil]. 19. OCCUPATION: Housewife.
20. NUMBER OF CHILDREN OF THIS MOTHER (at time of this birth and including this child): 2. NUMBER OF OTHER CHILDREN LIVING WHEN THIS BIRTH OCCURRED: 1. NUMBER OF CHILDREN DEAD WHEN THIS BIRTH OCCURRED: 0.
AFFIDAVIT: I, Charles Marshall Coursey, being first duly sworn on oath, testify that the facts concerning my birth set forth above are true and correct. [Signed] Charles Marshall Coursey. I certify that the above person appeared before me and testified as set forth above and affixed his signature thereto and in my presence, this 26th day of April 1960. [Signature of Notary Public, partly legible: Wilson S. Boyer]; My commission expires 4/7/62; [Address: Millsboro, Delaware]. [Margin note: "office 4/7/60."]
ABSTRACT OF EVIDENCE: 1. United States Coast Guard Identification card in the name of Charles Marshall Coursey, issued June 18, 1942, date of birth August 6, 1902, place of birth Millsboro, Delaware. 2. Statement from the Department of Elections, Sussex County, Georgetown, Delaware, shows that Charles M. Coursey of Millsboro, Delaware, Registered Oct. 18, 1952, and gave his age as 50 yrs. and birthplace, Delaware. Evidence reviewed in Bureau of Vital Statistics. [signed] Floyd J. Hudson, M.D., State Registrar. FILED May 9, 1960.
```

### Photo 2615 — RETIRED BY MERGE into photo 2864 (P09, gould_bible)

GOULD BIBLE VARIANT READINGS: PAIR_READS.md established the two records are two scans of the SAME page whose transcriptions are two different readings of it (the page itself records several entries twice, with variant readings). The survivor (the color full-page photograph) keeps its own reading; the retired record's reading is preserved here in full and remains a citable variant.

Image file of the retired record (file stays in the repo; only the 9 R1 removal files are git rm'd): `assets/archive_media/documents/1_Gould_Bible_Births_BibleRecord.jpg`

unified_photo_catalog row (retired):
```json
{
 "approximate_year": "2011",
 "asset_type": "document",
 "canonical_photo_id": 2615,
 "category": "documents",
 "confidence_score": 0.3455,
 "contains_face": 0,
 "created_at": "2026-09-02 22:11:52",
 "dataset_source": "mitsawokett",
 "dates_mentioned": "[\"2011\"]",
 "dedup_type": "canonical",
 "document_type": "bible_record_page",
 "duplicate_cluster_id": null,
 "face_context": "none",
 "file_size_bytes": 953390,
 "flag_for_human_review": 0,
 "given_names": "",
 "is_primary_copy": 1,
 "local_image_path": "assets/archive_media/documents/1_Gould_Bible_Births_BibleRecord.jpg",
 "mime_type": "image/jpeg",
 "normalized_filename": "1_Gould_Bible_Births_BibleRecord.jpg",
 "original_filename": "mitsawokett_1 Gould Bible Births.JPG",
 "photo_id": 2615,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "documents",
 "sha256_hash": "c8ac3cb6a33f232fdeebc951ed839da56b66e72ef3c2b91dfc590d3507c8450a",
 "source_url": "",
 "subject_names": "Bible Births Bible Record Gould (Historical Document)",
 "subtype": "bible_record_page",
 "surname": "",
 "transcription": "[Left column, crossed out:] Eva E Gould was Borned Aug 6th [date overwritten, illegible] / [word crossed out:] Carlton / J. Everett Carlton Gould was Born Jan 8th 1887 / S. Jane Ursaela Gould was Borne Apr 27th 1889 / Edward Benjamin Gould was Born Jan 8th 18[illegible] / June Gould was Borned Sept 28 1930 / [three lines washed/erased, illegible] / Bernard Gould Jr Borned May 8. 1951 / [illegible] Gould Borned June 3. 1933 Atlantic City Hospital\n[Right column:] George W Gould was Borne Aug 13 1833 / Nancy J Gould was Born Feb 20th [year cut off at page edge] / Eva E Gould was Born Aug [illegible]th 1879 / J Everett Carlton Gould was Born Jan 8th 188[illegible] / S Jane Ursula Gould was Borne Apr 27th [year cut off at page edge] / Edward Benjamin Gould was Borne Feb 8th [year illegible, blotted] / Benjamin Gould Born April 11th 1893 / Milford W Gould Born Aug 11th 1891 / Bernard Gould was Born Oct [illegible]th 19[illegible] / Clarissa Gould was born Aug 31 1914\nCONFLICT FLAG: Edward Benjamin Gould's birth is given as Jan 8th in the (cancelled) left column and Feb 8th in the right column; Eva E Gould's August 1879 day differs/is overwritten between columns."
}
```

photo_catalog row (retired):
```json
{
 "approximate_year": "2011",
 "asset_type": "document",
 "confidence_score": 1.0,
 "contains_face": 0,
 "dataset_source": "mitsawokett",
 "dates_mentioned": null,
 "document_type": "bible_record_page",
 "extracted_entities": null,
 "face_context": "none",
 "flag_for_human_review": 0,
 "local_image_path": "assets/archive_media/documents/1_Gould_Bible_Births_BibleRecord.jpg",
 "location": null,
 "maiden_name": null,
 "married_surname": "",
 "media_type": "documents",
 "photo_id": 2615,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "documents",
 "source_url": "",
 "subject_names": "Bible Births Bible Record Gould (Historical Document)",
 "subtype": "bible_record_page",
 "title_or_caption": "1_Gould_Bible_Births_BibleRecord.jpg",
 "transcript": "[Left column, crossed out:] Eva E Gould was Borned Aug 6th [date overwritten, illegible] / [word crossed out:] Carlton / J. Everett Carlton Gould was Born Jan 8th 1887 / S. Jane Ursaela Gould was Borne Apr 27th 1889 / Edward Benjamin Gould was Born Jan 8th 18[illegible] / June Gould was Borned Sept 28 1930 / [three lines washed/erased, illegible] / Bernard Gould Jr Borned May 8. 1951 / [illegible] Gould Borned June 3. 1933 Atlantic City Hospital\n[Right column:] George W Gould was Borne Aug 13 1833 / Nancy J Gould was Born Feb 20th [year cut off at page edge] / Eva E Gould was Born Aug [illegible]th 1879 / J Everett Carlton Gould was Born Jan 8th 188[illegible] / S Jane Ursula Gould was Borne Apr 27th [year cut off at page edge] / Edward Benjamin Gould was Borne Feb 8th [year illegible, blotted] / Benjamin Gould Born April 11th 1893 / Milford W Gould Born Aug 11th 1891 / Bernard Gould was Born Oct [illegible]th 19[illegible] / Clarissa Gould was born Aug 31 1914\nCONFLICT FLAG: Edward Benjamin Gould's birth is given as Jan 8th in the (cancelled) left column and Feb 8th in the right column; Eva E Gould's August 1879 day differs/is overwritten between columns.",
 "transcription_confidence": 0.3455
}
```

person_photos rows on the retired record: []

Link actions: []

Auxiliary rows on the retired record (deleted with it; the survivor's own auxiliary rows are untouched):
```json
{
 "document_records": [
  {
   "doc_id": 496,
   "doc_typology": "vital_certificate",
   "photo_id": 2615,
   "record_date": "Preserved Record",
   "title": "Bible Births Bible Record Gould (Historical Document)"
  }
 ],
 "face_embeddings": [],
 "photo_surnames": [
  {
   "is_primary": 0,
   "photo_id": 2615,
   "surname": "Gould"
  }
 ]
}
```

Retired record's transcription (full, from unified_photo_catalog):

```
[Left column, crossed out:] Eva E Gould was Borned Aug 6th [date overwritten, illegible] / [word crossed out:] Carlton / J. Everett Carlton Gould was Born Jan 8th 1887 / S. Jane Ursaela Gould was Borne Apr 27th 1889 / Edward Benjamin Gould was Born Jan 8th 18[illegible] / June Gould was Borned Sept 28 1930 / [three lines washed/erased, illegible] / Bernard Gould Jr Borned May 8. 1951 / [illegible] Gould Borned June 3. 1933 Atlantic City Hospital
[Right column:] George W Gould was Borne Aug 13 1833 / Nancy J Gould was Born Feb 20th [year cut off at page edge] / Eva E Gould was Born Aug [illegible]th 1879 / J Everett Carlton Gould was Born Jan 8th 188[illegible] / S Jane Ursula Gould was Borne Apr 27th [year cut off at page edge] / Edward Benjamin Gould was Borne Feb 8th [year illegible, blotted] / Benjamin Gould Born April 11th 1893 / Milford W Gould Born Aug 11th 1891 / Bernard Gould was Born Oct [illegible]th 19[illegible] / Clarissa Gould was born Aug 31 1914
CONFLICT FLAG: Edward Benjamin Gould's birth is given as Jan 8th in the (cancelled) left column and Feb 8th in the right column; Eva E Gould's August 1879 day differs/is overwritten between columns.
```

Survivor photo 2864's transcription (full, as it stands after the merge):

```
[Left column, crossed out:] Eva E Gould was Borned Aug 6th [year overwritten, illegible] / [word crossed out:] Carlton / J. Everett Carlton Gould was Born Jan 8th 1887 / S. Jane Ursaela Gould was Borne Apr 27th 1889 / Edward Benjamin Gould was Born Jan 8th 18[illegible] / June Gould was Borned Sept 28 1930 / [three lines washed/erased, illegible] / Bernard Gould Jr Borned May 8. 1951 / Tear Gould Borned June 3. 1933 Atlantic City Hospital [first name read "Tear" in this color photo; illegible in the B/W scan — flagged]
[Right column:] George W Gould was Borne Aug 13 1833 / Nancy J Gould was Born Feb 20th [year torn away at page edge] / Eva E Gould was Born Aug 6th 1879 [day read as 6th here; overwritten/unclear in the B/W scan] / J Everett Carlton Gould was Born Jan 8th 188[illegible] / S Jane Ursula Gould was Borne Apr 27th [year torn away] / Edward Benjamin Gould was Borne Feb 8th [year blotted, illegible] / Benjamin Gould Born April 11th 1893 / Milford W Gould Born Aug 11th 1891 / Bernard Gould was Born Oct [illegible]th 19[illegible] / Clarissa Gould was born Aug 31 1904 [B/W scan 2615 read the year 1914 — VARIANCE]
```

### Photo 2617 — RETIRED BY MERGE into photo 2865 (P10, gould_bible)

GOULD BIBLE VARIANT READINGS: PAIR_READS.md established the two records are two scans of the SAME page whose transcriptions are two different readings of it (the page itself records several entries twice, with variant readings). The survivor (the color full-page photograph) keeps its own reading; the retired record's reading is preserved here in full and remains a citable variant.

Image file of the retired record (file stays in the repo; only the 9 R1 removal files are git rm'd): `assets/archive_media/documents/1_Gould_Bible_Marriages_BibleRecord.jpg`

unified_photo_catalog row (retired):
```json
{
 "approximate_year": "2011",
 "asset_type": "document",
 "canonical_photo_id": 2617,
 "category": "documents",
 "confidence_score": 0.657,
 "contains_face": 0,
 "created_at": "2026-09-02 22:11:52",
 "dataset_source": "mitsawokett",
 "dates_mentioned": "[\"2011\"]",
 "dedup_type": "canonical",
 "document_type": "bible_record_page",
 "duplicate_cluster_id": null,
 "face_context": "none",
 "file_size_bytes": 950945,
 "flag_for_human_review": 0,
 "given_names": "",
 "is_primary_copy": 1,
 "local_image_path": "assets/archive_media/documents/1_Gould_Bible_Marriages_BibleRecord.jpg",
 "mime_type": "image/jpeg",
 "normalized_filename": "1_Gould_Bible_Marriages_BibleRecord.jpg",
 "original_filename": "mitsawokett_1 Gould Bible Marriages.JPG",
 "photo_id": 2617,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "documents",
 "sha256_hash": "69a90353d6ebf6b907fd760bc2200c8b9a62540460aa00305b00e81ffcedbce9",
 "source_url": "",
 "subject_names": "Bible Marriages Bible Record Gould (Historical Document)",
 "subtype": "bible_record_page",
 "surname": "",
 "transcription": "[Left column:] Geo & Nancy Gould Married Dec 25. 1878 / Edward Short & Eva E Gould was married May 9 1907 / Carlton J Gould & [illegible]annie B Hickman was married Aug 23 1908\n[Right column:] Milford W Gould & Marion Goodman was married March 23-1913 / Benjamin F Gould & [illegible] M Lee was married April 27. 1916"
}
```

photo_catalog row (retired):
```json
{
 "approximate_year": "2011",
 "asset_type": "document",
 "confidence_score": 1.0,
 "contains_face": 0,
 "dataset_source": "mitsawokett",
 "dates_mentioned": null,
 "document_type": "bible_record_page",
 "extracted_entities": null,
 "face_context": "none",
 "flag_for_human_review": 0,
 "local_image_path": "assets/archive_media/documents/1_Gould_Bible_Marriages_BibleRecord.jpg",
 "location": null,
 "maiden_name": null,
 "married_surname": "",
 "media_type": "documents",
 "photo_id": 2617,
 "primary_person_id": null,
 "primary_person_name": null,
 "routing_target": "documents",
 "source_url": "",
 "subject_names": "Bible Marriages Bible Record Gould (Historical Document)",
 "subtype": "bible_record_page",
 "title_or_caption": "1_Gould_Bible_Marriages_BibleRecord.jpg",
 "transcript": "[Left column:] Geo & Nancy Gould Married Dec 25. 1878 / Edward Short & Eva E Gould was married May 9 1907 / Carlton J Gould & [illegible]annie B Hickman was married Aug 23 1908\n[Right column:] Milford W Gould & Marion Goodman was married March 23-1913 / Benjamin F Gould & [illegible] M Lee was married April 27. 1916",
 "transcription_confidence": 0.657
}
```

person_photos rows on the retired record: []

Link actions: []

Auxiliary rows on the retired record (deleted with it; the survivor's own auxiliary rows are untouched):
```json
{
 "document_records": [
  {
   "doc_id": 498,
   "doc_typology": "vital_certificate",
   "photo_id": 2617,
   "record_date": "Preserved Record",
   "title": "Bible Marriages Bible Record Gould (Historical Document)"
  }
 ],
 "face_embeddings": [],
 "photo_surnames": [
  {
   "is_primary": 0,
   "photo_id": 2617,
   "surname": "Gould"
  }
 ]
}
```

Retired record's transcription (full, from unified_photo_catalog):

```
[Left column:] Geo & Nancy Gould Married Dec 25. 1878 / Edward Short & Eva E Gould was married May 9 1907 / Carlton J Gould & [illegible]annie B Hickman was married Aug 23 1908
[Right column:] Milford W Gould & Marion Goodman was married March 23-1913 / Benjamin F Gould & [illegible] M Lee was married April 27. 1916
```

Survivor photo 2865's transcription (full, as it stands after the merge):

```
[Left column:] Geo & Nancy Gould Married Dec 25. 1878 / Edward Short & Eva E Gould was married May 9 1907 / Carlton J Gould & Nannie B Hickman was married Aug 23 1908 [the bride's name is clear in this color photograph: "Nannie", resolving the overwritten first letter in the B/W scan]
[Right column:] Milford W Gould & Marion Goodman was married March 23-1913 / Benjamin F Gould & [illegible] M Lee was married April 27. 1916 [bride's first name too faint in both images]
```
