import {
  BookOpen, Calendar, CheckSquare, ClipboardList, CreditCard, FileCheck,
  FileText, Home, Key, LifeBuoy, MessageSquare, Settings, Sparkles, UserCog, Users,
} from 'lucide-react'

/**
 * The one definition of each role's menu. The sidebar, the page title in the
 * top bar and the Ctrl+K search all read it. `npm run check:routes` checks it
 * against ROLE_ROUTES. `keywords` are extra words people may search for.
 */
export const NAV_CONFIG = {
  student: [
    { group: null, items: [
      { href: '/dashboard', label: 'Home', icon: Home, keywords: 'dashboard overview status' },
      { href: '/admission', label: 'My application', icon: FileText, keywords: 'documents upload form marksheet aadhaar admission' },
      { href: '/tasks', label: 'Tasks', icon: CheckSquare, keywords: 'checklist onboarding todo' },
      { href: '/payment', label: 'Fees', icon: CreditCard, keywords: 'payment receipt razorpay' },
    ] },
    { group: 'Get help', items: [
      { href: '/chat', label: 'Ask Saarthi', icon: Sparkles, keywords: 'ai assistant chat question faq' },
      { href: '/messages', label: 'Messages', icon: MessageSquare, badge: 'unread', keywords: 'mentor inbox' },
      { href: '/tickets', label: 'Support tickets', icon: LifeBuoy, keywords: 'complaint issue problem' },
    ] },
  ],
  admin: [
    { group: null, items: [
      { href: '/admin', label: 'Home', icon: Home, keywords: 'dashboard overview analytics funnel' },
    ] },
    { group: 'Admissions', items: [
      { href: '/admin/applications', label: 'Students', icon: Users, keywords: 'applications candidates approve fee profile' },
      { href: '/admin/documents', label: 'Document review', icon: FileCheck, badge: 'queue', keywords: 'verify verification queue board result' },
      { href: '/admin/mentors', label: 'Mentors', icon: UserCog, keywords: 'faculty assign' },
    ] },
    { group: 'Support', items: [
      { href: '/admin/tickets', label: 'Tickets', icon: LifeBuoy, keywords: 'support issues' },
      { href: '/messages', label: 'Messages', icon: MessageSquare, badge: 'unread', keywords: 'inbox' },
      { href: '/admin/knowledge', label: 'Knowledge base', icon: BookOpen, keywords: 'faq answers chatbot' },
    ] },
  ],
  mentor: [
    { group: null, items: [
      { href: '/mentor', label: 'Home', icon: Home, keywords: 'dashboard overview' },
      { href: '/mentor/students', label: 'My students', icon: Users, keywords: 'assigned mentees documents review' },
      { href: '/mentor/notes', label: 'Notes', icon: FileText, keywords: 'mentoring notes' },
    ] },
    { group: 'Support', items: [
      { href: '/mentor/tickets', label: 'Tickets', icon: LifeBuoy, keywords: 'support issues' },
      { href: '/messages', label: 'Messages', icon: MessageSquare, badge: 'unread', keywords: 'inbox' },
    ] },
  ],
  department_coordinator: [
    { group: null, items: [
      { href: '/coordinator', label: 'Home', icon: Home, keywords: 'dashboard overview reports' },
      { href: '/coordinator/students', label: 'Students', icon: Users, keywords: 'applications screening approve reject department' },
      { href: '/coordinator/interviews', label: 'Interviews', icon: Calendar, keywords: 'schedule panel' },
    ] },
  ],
  system_admin: [
    { group: null, items: [
      { href: '/system-admin', label: 'Home', icon: Home, keywords: 'overview health monitoring status' },
    ] },
    { group: 'Access', items: [
      { href: '/system-admin/users', label: 'Users', icon: Users, keywords: 'accounts role' },
      { href: '/system-admin/roles', label: 'Roles and permissions', icon: Key, keywords: 'rbac access matrix' },
    ] },
    { group: 'Platform', items: [
      { href: '/system-admin/audit', label: 'Audit log', icon: ClipboardList, keywords: 'history security events' },
      { href: '/system-admin/settings', label: 'Configuration', icon: Settings, keywords: 'environment settings flags' },
    ] },
  ],
}

/** Account pages reachable from the profile menu and search, for every role. */
export const ACCOUNT_ITEMS = [
  { href: '/profile', label: 'Account', icon: Users, keywords: 'profile settings name phone theme dark password sign out' },
]

export function navItems(role) {
  return (NAV_CONFIG[role] || []).flatMap((section) => section.items)
}

/** The menu item a path belongs to; the longest matching href wins. */
export function activeItem(role, pathname) {
  return [...navItems(role), ...ACCOUNT_ITEMS]
    .filter(({ href }) => pathname === href || pathname.startsWith(href + '/'))
    .sort((a, b) => b.href.length - a.href.length)[0] || null
}
