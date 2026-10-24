import useSWR, { mutate } from 'swr'

export { useSWR, mutate }

export const API_BASE = process.env.NEXT_PUBLIC_API_URL || '/api/v1'

class ApiError extends Error {
  constructor(message, status, data) {
    super(message)
    this.status = status
    this.data = data
  }
}

let isRefreshing = false
let refreshPromise = null
const inFlightGets = new Map()

async function refreshTokens() {
  const refreshToken = typeof window !== 'undefined' ? localStorage.getItem('refresh_token') : null
  if (!refreshToken) throw new Error('No refresh token')

  const res = await fetch(`${API_BASE}/auth/refresh`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh_token: refreshToken }),
  })

  if (!res.ok) {
    localStorage.removeItem('token')
    localStorage.removeItem('refresh_token')
    localStorage.removeItem('user')
    throw new Error('Refresh failed')
  }

  const data = await res.json()
  localStorage.setItem('token', data.access_token)
  localStorage.setItem('refresh_token', data.refresh_token)
  return data.access_token
}

async function getToken() {
  if (typeof window === 'undefined') return null
  return localStorage.getItem('token')
}

async function executeRequest(endpoint, options = {}) {
  const token = await getToken()

  const config = {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(token && { Authorization: `Bearer ${token}` }),
      ...options.headers,
    },
  }

  let res
  try {
    res = await fetch(`${API_BASE}${endpoint}`, config)
  } catch {
    throw new ApiError('Network error — backend may be offline', 0)
  }


  // On 401, try refresh once
  if (res.status === 401 && typeof window !== 'undefined') {
    if (!isRefreshing) {
      isRefreshing = true
      refreshPromise = refreshTokens().catch(() => {
        localStorage.removeItem('token')
        localStorage.removeItem('refresh_token')
        localStorage.removeItem('user')
        window.location.href = '/login'
        throw new ApiError('Session expired', 401)
      }).finally(() => {
        isRefreshing = false
        refreshPromise = null
      })
    }

    if (refreshPromise) {
      const newToken = await refreshPromise
      config.headers['Authorization'] = `Bearer ${newToken}`
      res = await fetch(`${API_BASE}${endpoint}`, config)
    }
  }

  if (!res.ok) {
    const data = await res.json().catch(() => ({}))
    const detail = data.detail
    const message =
      typeof detail === 'string'
        ? detail
        : Array.isArray(detail)
          ? detail.map((d) => d.msg || JSON.stringify(d)).join('; ')
          : 'Something went wrong'
    throw new ApiError(message, res.status, data)
  }

  if (res.status === 204) return null
  return res.json()
}

async function request(endpoint, options = {}) {
  const isGet = !options.method || options.method === 'GET'
  if (isGet) {
    if (inFlightGets.has(endpoint)) {
      return inFlightGets.get(endpoint)
    }
    const promise = executeRequest(endpoint, options).finally(() => {
      inFlightGets.delete(endpoint)
    })
    inFlightGets.set(endpoint, promise)
    return promise
  }
  return executeRequest(endpoint, options)
}

/** Default fetcher for SWR hooks using authenticated api.get() */
export const fetcher = (endpoint) => api.get(endpoint)

/**
 * Custom SWR hook wrapping authenticated API requests with deduplication and caching.
 * @param {string|null} endpoint - The API endpoint to fetch, or null to skip fetching.
 * @param {object} options - SWR configuration options.
 */
export function useApi(endpoint, options = {}) {
  return useSWR(endpoint, fetcher, {
    revalidateOnFocus: false,
    shouldRetryOnError: false,
    dedupingInterval: 2000,
    ...options,
  })
}

/** Standard cache keys across the application for SWR caching and mutation. */
export const CACHE_KEYS = {
  me: '/auth/me',
  adminDashboard: '/admin/dashboard',
  adminApplications: (params = {}) => {
    const q = new URLSearchParams()
    if (params.status) q.set('status', params.status)
    if (params.search) q.set('search', params.search)
    const qs = q.toString()
    return `/admin/applications${qs ? `?${qs}` : ''}`
  },
  allDocuments: (status = '') => `/admin/all-documents${status ? `?status=${status}` : ''}`,
  myDocuments: '/documents/my-documents',
  checklist: '/documents/checklist',
  myTasks: '/tasks/my-tasks',
  myTickets: '/tickets/my-tickets',
  mentorStats: '/mentor/stats',
  mentorStudents: '/mentor/students',
  coordinatorDashboard: '/coordinator/dashboard',
  coordinatorStudents: (status = '') => `/coordinator/students${status ? `?status=${encodeURIComponent(status)}` : ''}`,
  conversations: '/messages/conversations',
  unreadMessagesCount: '/messages/unread-count',
  notifications: (params = {}) => {
    const q = new URLSearchParams()
    if (params.page) q.set('page', params.page)
    if (params.pageSize) q.set('page_size', params.pageSize)
    if (params.unread !== undefined) q.set('unread', params.unread)
    const qs = q.toString()
    return `/notifications${qs ? `?${qs}` : ''}`
  },
  unreadNotificationsCount: '/notifications/unread-count',
  feeStatus: '/payments/fees',
}

/** Authenticated binary download (documents, exports). Returns a Blob. */
export async function getBlob(endpoint) {

  const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null
  const headers = {}
  if (token) headers['Authorization'] = `Bearer ${token}`

  let res
  try {
    res = await fetch(`${API_BASE}${endpoint}`, { headers })
  } catch {
    throw new ApiError('Network error — backend may be offline', 0)
  }

  if (!res.ok) throw new ApiError('File not available on server', res.status)
  return res.blob()
}

export const api = {
  get: (endpoint) => request(endpoint),
  post: (endpoint, body) => request(endpoint, { method: 'POST', body: JSON.stringify(body) }),
  patch: (endpoint, body) => request(endpoint, { method: 'PATCH', body: JSON.stringify(body) }),
  delete: (endpoint) => request(endpoint, { method: 'DELETE' }),
}

export const auth = {
  googleLogin: (idToken) => api.post('/auth/google', { token: idToken }),
  emailRegister: (email, password, name, role = 'student') => api.post('/auth/register', { email, password, name, role }),
  emailLogin: (email, password) => api.post('/auth/login', { email, password }),
  forgotPassword: (email) => api.post('/auth/forgot-password', { email }),
  resetPassword: (token, password) => api.post('/auth/reset-password', { token, password }),
  me: () => api.get('/auth/me'),
  refresh: (refreshToken) => api.post('/auth/refresh', { refresh_token: refreshToken }),
}

export const chat = {
  send: (message, category = null, conversationId = null) =>
    api.post('/chat/', { message, category, conversation_id: conversationId }),
  search: (query, category = null, n_results = 10) =>
    api.post('/chat/search', { query, category, n_results }),
  health: () => api.get('/chat/health'),
}

export const tasks = {
  list: () => api.get('/tasks/my-tasks'),
  update: (taskId, data) => api.patch(`/tasks/my-tasks/${taskId}`, data),
  progress: () => api.get('/tasks/my-progress'),
}

export const tickets = {
  create: (data) => api.post('/tickets/', data),
  myTickets: () => api.get('/tickets/my-tickets'),
  listAll: () => api.get('/tickets'),
  myAssigned: () => api.get('/tickets/assigned-to-me'),
  update: (id, data) => api.patch(`/tickets/${id}`, data),
  remove: (id) => api.delete(`/tickets/${id}`),
}

/** Multipart upload (do not set Content-Type — browser sets boundary). */
export async function uploadMultipart(endpoint, formData) {
  const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null
  let headers = {}
  if (token) headers['Authorization'] = `Bearer ${token}`

  let res = await fetch(`${API_BASE}${endpoint}`, {
    method: 'POST',
    headers,
    body: formData,
  })

  if (res.status === 401 && typeof window !== 'undefined') {
    if (!isRefreshing) {
      isRefreshing = true
      refreshPromise = refreshTokens().catch(() => {
        localStorage.removeItem('token')
        localStorage.removeItem('refresh_token')
        localStorage.removeItem('user')
        window.location.href = '/login'
      }).finally(() => {
        isRefreshing = false
        refreshPromise = null
      })
    }
    if (refreshPromise) {
      const newToken = await refreshPromise
      headers['Authorization'] = `Bearer ${newToken}`
      res = await fetch(`${API_BASE}${endpoint}`, { method: 'POST', headers, body: formData })
    }
  }

  if (!res.ok) {
    const data = await res.json().catch(() => ({}))
    const detail = data.detail
    const message =
      typeof detail === 'string'
        ? detail
        : Array.isArray(detail)
          ? detail.map((d) => d.msg || JSON.stringify(d)).join('; ')
          : 'Upload failed'
    throw new ApiError(message, res.status, data)
  }
  return res.json()
}

export const documents = {
  listMine: () => api.get('/documents/my-documents'),
  upload: (formData) => uploadMultipart('/documents/upload', formData),
  checklist: () => api.get('/documents/checklist'),
  processOCR: (docId) => api.post(`/documents/${docId}/process-ocr`),
  startExtraction: (documentIds = null) =>
    api.post('/documents/start-extraction', documentIds ? { document_ids: documentIds } : {}),
  changeType: (docId, documentType) =>
    api.patch(`/documents/${docId}/change-type`, { document_type: documentType }),
  generateProfile: () => api.post('/documents/generate-profile'),
  getDocument: (docId) => api.get(`/documents/${docId}`),
  viewFileBlob: (docId) => getBlob(`/documents/${docId}/file`),
  deleteDocument: (docId) => api.delete(`/documents/${docId}`),
  updateFields: (docId, fields) => api.patch(`/documents/${docId}/fields`, { fields }),
  clearAll: () => api.delete('/documents/clear'),
}

export const admission = {
  getApplication: () => api.get('/admission/application'),
  patchApplication: (body) => api.patch('/admission/application', body),
  assistantChat: (message) => api.post('/admission/assistant/chat', { message }),
  autoFill: () => api.post('/admission/auto-fill'),
  applyProfile: (profile) => api.post('/admission/apply-profile', { profile }),
  verify: () => api.post('/admission/verify'),
  verifyStudent: (studentId) => api.get(`/admission/verify/${studentId}`),
}

export const knowledge = {
  list: (category = null) => {
    const params = category ? `?category=${category}` : ''
    return api.get(`/knowledge/entries${params}`)
  },
  create: (data) => api.post('/knowledge/entries', data),
  ingestDefaults: () => api.post('/knowledge/ingest-defaults'),
  stats: () => api.get('/knowledge/stats'),
}

export const admin = {
  dashboard: () => api.get('/admin/dashboard'),
  resolveDiscrepancy: (userId, data) =>
    api.post(`/admin/applications/${userId}/resolve-discrepancy`, data),
  applications: (params = {}) => {
    const q = new URLSearchParams()
    if (params.status) q.set('status', params.status)
    if (params.search) q.set('search', params.search)
    const qs = q.toString()
    return api.get(`/admin/applications${qs ? `?${qs}` : ''}`)
  },
  applicationDetail: (userId) => api.get(`/admin/applications/${userId}`),
  approveApplication: (userId) => api.post(`/admin/applications/${userId}/approve`),
  rejectApplication: (userId) => api.post(`/admin/applications/${userId}/reject`),
  requestReupload: (userId, data) => api.post(`/admin/applications/${userId}/request-reupload`, data || {}),
  updateUser: (userId, data) => api.patch(`/admin/users/${userId}`, data),
  listUsers: (params = {}) => {
    const q = new URLSearchParams()
    if (params.role) q.set('role', params.role)
    const qs = q.toString()
    return api.get(`/admin/users${qs ? `?${qs}` : ''}`)
  },
  studentDocuments: (userId) => api.get(`/admin/users/${userId}/documents`),
  allDocuments: (status) => {
    const q = status ? `?status=${status}` : ''
    return api.get(`/admin/all-documents${q}`)
  },
  viewDocumentBlob: (docId) => getBlob(`/admin/documents/${docId}/file`),
  downloadDocumentBlob: (docId) => getBlob(`/admin/documents/${docId}/download`),
  exportBlob: () => getBlob('/admin/export'),
  verifyDocument: (docId, status, rejectionReason) =>
    api.patch(`/documents/${docId}/verify`, { status, rejection_reason: rejectionReason }),
  boardResultLookup: (seatNumber, motherName) =>
    api.post('/admin/board-result/lookup', { seat_number: seatNumber, mother_name: motherName }),
  autoAllotTickets: () => api.post('/admin/tickets/auto-allot'),
  verificationQueueCount: () => api.get('/admin/verification-queue-count'),
  analytics: () => api.get('/admin/analytics'),
  documentSummary: () => api.get('/admin/students/document-summary'),
  listMentors: () => api.get('/admin/mentors'),
  assignMentor: (studentId, mentorId) =>
    api.post(`/admin/users/${studentId}/assign-mentor?mentor_id=${mentorId}`),
  listTickets: (status = null) =>
    api.get(`/tickets/${status ? `?status=${status}` : ''}`),
  ticketSummary: () => api.get('/tickets/stats/summary'),
}


export const users = {
  me: () => api.get('/auth/me'),
  update: (data) => api.patch('/users/me', data),
}

export const messages = {
  getConversations: () => api.get('/messages/conversations'),
  getConversation: (conversationId, page = 1, pageSize = 50) =>
    api.get(`/messages/conversations/${conversationId}?page=${page}&page_size=${pageSize}`),
  send: (receiverId, content) => api.post('/messages/', { receiver_id: receiverId, content }),
  sendBatch: (content) => api.post('/messages/mentor/batch', { content }),
  markRead: (conversationId) => api.patch(`/messages/conversations/${conversationId}/read`),
  getUnreadCount: () => api.get('/messages/unread-count'),
  getContacts: () => api.get('/messages/contacts'),
}

export const mentor = {
  stats: () => api.get('/mentor/stats'),
  students: () => api.get('/mentor/students'),
  studentDetail: (studentId) => api.get(`/mentor/students/${studentId}`),
  removeStudent: (studentId) => api.delete(`/mentor/students/${studentId}`),
  studentDocuments: (studentId) => api.get(`/mentor/students/${studentId}/documents`),
  studentApplication: (studentId) => api.get(`/mentor/students/${studentId}/application`),
  verifyDocument: (studentId, docId, body) =>
    api.patch(`/mentor/students/${studentId}/documents/${docId}/verify`, body),
  viewStudentDocumentBlob: (studentId, docId) =>
    getBlob(`/mentor/students/${studentId}/documents/${docId}/file`),
  notes: () => api.get('/mentor/notes'),
  addNote: (studentId, note) => api.post(`/mentor/students/${studentId}/notes`, note),
  studentNotes: (studentId) => api.get(`/mentor/students/${studentId}/notes`),
}

export const coordinator = {
  dashboard: () => api.get('/coordinator/dashboard'),
  students: (status = null) => {
    const q = status ? `?status=${encodeURIComponent(status)}` : ''
    return api.get(`/coordinator/students${q}`)
  },
  updateStudentStatus: (studentId, status) =>
    api.patch(`/coordinator/students/${studentId}/status`, { status }),
  interviews: () => api.get('/coordinator/interviews'),
  createInterview: (data) => api.post('/coordinator/interviews', data),
  updateInterviewStatus: (interviewId, status) =>
    api.patch(`/coordinator/interviews/${interviewId}/status`, { status }),
}

export const systemHealth = () => api.get('/health')

export const sysadmin = {
  dashboard: () => api.get('/sysadmin/dashboard'),
  users: (role = null) => api.get(`/sysadmin/users${role ? `?role=${role}` : ''}`),
  updateUser: (userId, data) => api.patch(`/sysadmin/users/${userId}`, data),
  setUserRole: (userId, roleName) =>
    api.post(`/sysadmin/users/${userId}/role?role_name=${roleName}`, {}),
  deleteUser: (userId) => api.delete(`/sysadmin/users/${userId}`),
  roles: () => api.get('/sysadmin/roles'),
  seedRbac: () => api.post('/sysadmin/roles/seed', {}),
  audit: () => api.get('/sysadmin/audit'),
  config: () => api.get('/sysadmin/config'),
}

export const rbac = {
  roles: () => api.get('/roles/'),
  permissions: () => api.get('/roles/permissions'),
  seed: () => api.post('/roles/seed', {}),
  assign: (userId, roleName) => api.post(`/roles/users/${userId}/assign?role_name=${roleName}`, {}),
  userRoles: (userId) => api.get(`/roles/users/${userId}`),
}

export const notifications = {
  list: (params = {}) => {
    const q = new URLSearchParams()
    if (params.page) q.set('page', params.page)
    if (params.pageSize) q.set('page_size', params.pageSize)
    if (params.unread !== undefined) q.set('unread', params.unread)
    const qs = q.toString()
    return api.get(`/notifications${qs ? `?${qs}` : ''}`)
  },
  unreadCount: () => api.get('/notifications/unread-count'),
  markRead: (id) => api.post(`/notifications/${id}/read`),
  markAllRead: () => api.post('/notifications/read-all'),
  announce: (body) => api.post('/notifications/announce', body),
}

export const payments = {
  feeStatus: () => api.get('/payments/fees'),
  pay: (feeType, semester) => api.post('/payments/pay', { fee_type: feeType, semester: semester || null }),
  history: () => api.get('/payments/payments'),
  getReceipt: (id) => api.get(`/payments/receipts/${id}`),
  /** Download a receipt PDF (needs the auth header, so a raw fetch → blob). */
  downloadReceipt: async (id) => {
    const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null
    const headers = {}
    if (token) headers['Authorization'] = `Bearer ${token}`

    const res = await fetch(`${API_BASE}/payments/receipts/${id}/pdf`, { headers })
    if (!res.ok) {
      const data = await res.json().catch(() => ({}))
      const detail = data.detail
      const message = typeof detail === 'string' ? detail : 'Receipt download failed'
      throw new ApiError(message, res.status, data)
    }
    const blob = await res.blob()
    const disposition = res.headers.get('content-disposition') || ''
    const match = disposition.match(/filename="?([^";]+)"?/i)
    const filename = match?.[1] || `Receipt-${id}.pdf`
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  },
}

export const payment = {
  summary: () => api.get('/payment/summary'),
  createOrder: (amount, feeType = 'admission_full', notes = {}) =>
    api.post('/payment/create-order', { amount, fee_type: feeType, notes }),
  verifyPayment: (data) => api.post('/payment/verify', data),
  getReceiptUrl: (paymentId) => `${API_BASE}/payment/receipt/${paymentId}`,
}

