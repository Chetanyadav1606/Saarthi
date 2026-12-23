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

export const ROLE_ROUTES = {
  student: ['/dashboard', '/admission', '/chat', '/tasks', '/payment', '/messages', '/tickets', '/profile'],
  admin: ['/admin', '/admin/applications', '/admin/documents', '/admin/knowledge', '/admin/mentors', '/admin/tickets', '/messages', '/profile'],
  mentor: ['/mentor', '/mentor/students', '/mentor/notes', '/mentor/tickets', '/messages', '/profile'],
  department_coordinator: ['/coordinator', '/coordinator/students', '/coordinator/interviews', '/profile'],
  system_admin: ['/system-admin', '/system-admin/users', '/system-admin/roles', '/system-admin/settings', '/system-admin/audit', '/profile'],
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
    'view_student_progress', 'communicate_with_students',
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
    'view_security_logs',
  ],
}
