export const ROLE_DASHBOARDS = {
  student: '/dashboard',
  admin: '/admin',
  mentor: '/mentor',
  department_coordinator: '/coordinator',
  system_admin: '/system-admin',
}

export function getDashboardByRole(role) {
  return ROLE_DASHBOARDS[role] || '/dashboard'
}

export const ROLE_LABELS = {
  student: 'Student',
  admin: 'Admin',
  mentor: 'Faculty Mentor',
  department_coordinator: 'Dept. Coordinator',
  system_admin: 'System Admin',
}

export const ROLE_DESCRIPTIONS = {
  student: 'Admission applicant & student portal user',
  admin: 'Admission operations manager',
  mentor: 'Faculty mentor for student guidance',
  department_coordinator: 'Department-level admission coordinator',
  system_admin: 'Enterprise platform administrator',
}

export const ROLE_COLORS = {
  student: { bg: 'bg-indigo-100 dark:bg-indigo-900/30', text: 'text-indigo-700 dark:text-indigo-400', dot: 'bg-indigo-500', badge: 'indigo', hex: '#6366f1' },
  admin: { bg: 'bg-blue-100 dark:bg-blue-900/30', text: 'text-blue-700 dark:text-blue-400', dot: 'bg-blue-500', badge: 'blue', hex: '#3b82f6' },
  mentor: { bg: 'bg-amber-100 dark:bg-amber-900/30', text: 'text-amber-700 dark:text-amber-400', dot: 'bg-amber-500', badge: 'amber', hex: '#f59e0b' },
  department_coordinator: { bg: 'bg-emerald-100 dark:bg-emerald-900/30', text: 'text-emerald-700 dark:text-emerald-400', dot: 'bg-emerald-500', badge: 'emerald', hex: '#10b981' },
  system_admin: { bg: 'bg-rose-100 dark:bg-rose-900/30', text: 'text-rose-700 dark:text-rose-400', dot: 'bg-rose-500', badge: 'rose', hex: '#f43f5e' },
}

export const ROLE_ROUTES = {
  student: ['/dashboard', '/admission', '/chat', '/tasks', '/documents', '/payment', '/messages', '/tickets', '/profile', '/settings'],
  admin: ['/admin', '/admin/applications', '/admin/students', '/admin/documents', '/admin/knowledge', '/admin/analytics', '/admin/mentors', '/admin/tickets', '/messages', '/profile', '/settings'],
  mentor: ['/mentor', '/mentor/students', '/mentor/schedule', '/mentor/notes', '/mentor/tickets', '/messages', '/profile', '/settings'],
  department_coordinator: ['/coordinator', '/coordinator/students', '/coordinator/applications', '/coordinator/reports', '/coordinator/interviews', '/profile', '/settings'],
  system_admin: ['/system-admin', '/system-admin/users', '/system-admin/roles', '/system-admin/permissions', '/system-admin/settings', '/system-admin/audit', '/system-admin/monitoring', '/profile', '/settings'],
}

export function isRouteAuthorized(role, pathname) {
  const routes = ROLE_ROUTES[role]
  if (!routes) return false
  return routes.some(r => pathname === r || pathname.startsWith(r + '/'))
}

export const ROLE_PERMISSIONS = {
  student: [
    'view_own_dashboard', 'manage_own_profile', 'view_admission', 'apply_admission',
    'upload_documents', 'view_tasks', 'complete_tasks', 'view_payments',
    'chat_with_ai', 'view_knowledge_base', 'create_tickets', 'view_own_tickets',
  ],
  admin: [
    'view_admin_dashboard', 'manage_all_students', 'view_all_applications',
    'verify_documents', 'manage_tickets', 'manage_knowledge_base',
    'manage_mentors', 'view_analytics', 'manage_announcements', 'view_reports',
    'communicate_with_mentors',
  ],
  mentor: [
    'view_mentor_dashboard', 'view_assigned_students', 'add_mentor_notes',
    'view_student_progress', 'schedule_meetings', 'communicate_with_students',
    'communicate_with_admins',
  ],
  department_coordinator: [
    'view_coordinator_dashboard', 'view_department_students', 'review_applications',
    'approve_applications', 'view_department_reports', 'schedule_interviews',
    'communicate_with_applicants',
  ],
  system_admin: [
    'full_access', 'manage_users', 'manage_roles', 'manage_permissions',
    'view_audit_logs', 'manage_system_config', 'monitor_infrastructure',
    'manage_backups', 'view_security_logs',
  ],
}
