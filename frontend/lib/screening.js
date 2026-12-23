/**
 * W7-02: a coordinator's approve/reject is a recommendation stored in
 * `screening_status`. It never changes `admission_status`.
 */
const REVIEWABLE = new Set(['DOCUMENTS_UPLOADED', 'APPLIED'])

export function needsScreening(student) {
  return REVIEWABLE.has(String(student.admission_status || '').toUpperCase()) && !student.screening_status
}
