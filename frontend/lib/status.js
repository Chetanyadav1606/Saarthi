/** Plain-language labels for every status the API returns, in any casing. */
const STATUS = {
  // Admission
  NOT_APPLIED: ['Not applied', 'secondary'],
  APPLIED: ['Applied', 'info'],
  DOCUMENTS_UPLOADED: ['Documents uploaded', 'warning'],
  DOCUMENTS_VERIFIED: ['Documents verified', 'default'],
  APPROVED: ['Approved', 'success'],
  REJECTED: ['Rejected', 'destructive'],
  ENROLLED: ['Enrolled', 'success'],
  // Documents
  UPLOADED: ['Uploaded', 'info'],
  PROCESSING: ['Reading', 'info'],
  EXTRACTION_COMPLETED: ['Waiting for review', 'warning'],
  FAILED: ['Could not read', 'destructive'],
  VERIFIED: ['Verified', 'success'],
  // Tasks
  PENDING: ['To do', 'secondary'],
  IN_PROGRESS: ['In progress', 'info'],
  COMPLETED: ['Done', 'success'],
  OVERDUE: ['Overdue', 'destructive'],
  // Tickets
  OPEN: ['Open', 'warning'],
  ASSIGNED: ['Assigned', 'info'],
  RESOLVED: ['Resolved', 'success'],
  CLOSED: ['Closed', 'secondary'],
  // Ticket priority
  LOW: ['Low', 'secondary'],
  MEDIUM: ['Medium', 'info'],
  HIGH: ['High', 'warning'],
  URGENT: ['Urgent', 'destructive'],
  // Interviews
  SCHEDULED: ['Scheduled', 'info'],
  CANCELLED: ['Cancelled', 'secondary'],
}

export const ADMISSION_STATUSES = [
  'NOT_APPLIED', 'APPLIED', 'DOCUMENTS_UPLOADED', 'DOCUMENTS_VERIFIED', 'APPROVED', 'ENROLLED', 'REJECTED',
]

export function humanize(value) {
  const text = String(value || '').replace(/_/g, ' ').toLowerCase()
  return text.charAt(0).toUpperCase() + text.slice(1)
}

export function statusInfo(value) {
  const key = String(value || '').toUpperCase()
  const [label, variant] = STATUS[key] || [humanize(value) || 'Unknown', 'secondary']
  return { key, label, variant }
}
