// Pedigree/family-tree chart images (document_type 'pedigree_chart') are kept in
// the data and stay reachable by direct record access, but they are never
// surfaced in public photo views: galleries, surname portals, profile photo
// sections, photo counts, and search results. (Ruling 2026-12-03; migrated to document_type.)
export function isHiddenTreePhoto(photo) {
  return !!photo && photo.document_type === 'pedigree_chart';
}

export function visiblePhotos(photos) {
  return (photos || []).filter(p => !isHiddenTreePhoto(p));
}
