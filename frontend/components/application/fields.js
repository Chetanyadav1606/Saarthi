/** The five documents every applicant provides. Keys match the API's document types. */
export const DOCUMENTS = [
  { key: 'aadhaar', label: 'Aadhaar card', hint: 'Front and back in one file. We read your name, date of birth and address.' },
  { key: 'ssc_leaving_certificate', label: 'School leaving certificate', hint: 'From the school where you finished 10th.' },
  { key: 'ssc_marksheet', label: '10th marksheet (SSC)', hint: 'We read your board, seat number and percentage.' },
  { key: 'hsc_leaving_certificate', label: 'College leaving certificate', hint: 'From your junior college.' },
  { key: 'hsc_marksheet', label: '12th marksheet (HSC)', hint: 'We read your board, stream, seat number and percentage.' },
]

const f = (key, label, extra = {}) => ({ key, label, type: 'text', required: true, ...extra })

export const FORM_SECTIONS = [
  {
    title: 'Personal',
    fields: [
      f('full_name', 'Full name', { autoComplete: 'name', hint: 'As printed on your 10th marksheet' }),
      f('date_of_birth', 'Date of birth', { type: 'date', autoComplete: 'bday' }),
      f('gender', 'Gender', { type: 'select', options: ['Male', 'Female', 'Transgender'] }),
      f('nationality', 'Nationality'),
      f('category', 'Category', { type: 'select', options: ['General', 'OBC', 'SC', 'ST', 'NT', 'VJNT', 'SBC', 'EWS', 'Other'] }),
      f('email', 'Email', { type: 'email', autoComplete: 'email' }),
      f('phone', 'Mobile number', { type: 'tel', autoComplete: 'tel', hint: 'Never filled from documents, so please check it' }),
    ],
  },
  {
    title: 'Address',
    fields: [
      f('address_line1', 'Address', { wide: true, autoComplete: 'street-address' }),
      f('city', 'City', { autoComplete: 'address-level2' }),
      f('state', 'State', { autoComplete: 'address-level1' }),
      f('postal_code', 'PIN code', { inputMode: 'numeric', autoComplete: 'postal-code' }),
      f('country', 'Country', { autoComplete: 'country-name' }),
    ],
  },
  {
    title: 'Course and studies',
    fields: [
      f('program_choice', 'Branch you want', { hint: 'For example, Computer Engineering' }),
      f('previous_institution', 'Last college attended'),
      f('board_10', '10th board'),
      f('seat_no_10', '10th seat number'),
      f('passing_year_10', '10th passing year', { inputMode: 'numeric' }),
      f('percentage_10', '10th percentage', { inputMode: 'decimal' }),
      f('board_12', '12th board'),
      f('seat_no_12', '12th seat number'),
      f('passing_year_12', '12th passing year', { inputMode: 'numeric' }),
      f('percentage_12', '12th percentage', { inputMode: 'decimal' }),
      f('stream', '12th stream'),
    ],
  },
  {
    title: 'Parent or guardian',
    fields: [
      f('guardian_name', 'Name'),
      f('guardian_phone', 'Mobile number', { type: 'tel' }),
    ],
  },
  {
    title: 'About you',
    fields: [
      f('extracurriculars', 'Activities and achievements', { type: 'textarea', required: false, wide: true, maxLength: 2000 }),
      f('statement_of_purpose', 'Why do you want to join this course?', { type: 'textarea', required: false, wide: true, maxLength: 4000 }),
    ],
  },
]

export const ALL_FIELDS = FORM_SECTIONS.flatMap((s) => s.fields)

const filled = (value) => value != null && String(value).trim() !== ''

export function missingFields(application) {
  return ALL_FIELDS.filter((field) => field.required && !filled(application?.[field.key]))
}

export const REQUIRED_COUNT = ALL_FIELDS.filter((field) => field.required).length

/** Statuses in which the text of a document has been read. */
export const isRead = (doc) => ['extraction_completed', 'ocr_completed', 'verified'].includes(doc?.status)

/** Documents that need the student to act. */
export const needsAttention = (doc) => ['failed', 'rejected'].includes(doc?.status)

/**
 * Flattens extracted fields (nested or flat) to { label, value, warning } rows.
 * Leaves are plain values or { value, warning, conflict_flag }.
 */
export function readValues(extracted) {
  if (!extracted || typeof extracted !== 'object') return []
  const root = extracted.fields && typeof extracted.fields === 'object' ? extracted.fields : extracted
  const rows = []
  // An Aadhaar number is never shown in full.
  const shown = (key, value) => (/aadhaa?r|virtualid/i.test(key.replace(/_/g, '')) && /\d{4}\D*$/.test(value) ? `XXXX-XXXX-${value.replace(/\D/g, '').slice(-4)}` : value)
  const walk = (node, key) => {
    if (node == null || node === '') return
    if (typeof node !== 'object') {
      if (String(node).trim()) rows.push({ key, value: shown(key, String(node)) })
    } else if (Array.isArray(node)) {
      node.forEach((item, i) => walk(item, `${key} ${i + 1}`))
    } else if ('value' in node) {
      if (node.value != null && node.value !== '') {
        rows.push({ key, value: shown(key, String(node.value)), warning: node.warning || (node.conflict_flag ? 'Differs from another document' : null) })
      }
    } else {
      Object.entries(node).forEach(([k, v]) => walk(v, k))
    }
  }
  Object.entries(root).forEach(([k, v]) => walk(v, k))
  return rows.map((r, i) => ({
    ...r,
    id: i,
    label: r.key.replace(/[_.]/g, ' ').replace(/([a-z])([A-Z])/g, '$1 $2').toLowerCase().replace(/^./, (c) => c.toUpperCase()),
  }))
}
