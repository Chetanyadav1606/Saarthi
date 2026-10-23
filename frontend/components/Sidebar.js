'use client'

import { usePathname } from 'next/navigation'
import Link from 'next/link'
import { useAuth } from '@/lib/auth'
import { useSidebar } from '@/lib/sidebar-context'
import { isRouteAuthorized } from '@/lib/roles'
import { cn } from '@/lib/utils'
import {
  LayoutDashboard, Sparkles, FileText, MessageCircle, CreditCard,
  CheckSquare, Users, LogOut, HelpCircle,
  Inbox, UserCog, BarChart3, BookOpen, Shield,
  ClipboardList, Calendar, TrendingUp, Bell,
  Terminal, Key, Activity, Database, FileCheck,
  ChevronLeft, ChevronRight, GraduationCap, School, Settings, MessageSquare,
  MoreVertical,
} from 'lucide-react'
import { motion, AnimatePresence } from 'framer-motion'
import { useState, useEffect, useRef } from 'react'

const NAV_CONFIG = {
  student: {
    label: 'Student',
    icon: GraduationCap,
    items: [
      { key: 'dashboard', href: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
      { key: 'admission', href: '/admission', label: 'Admission Progress', icon: Sparkles },
      { key: 'documents', href: '/documents', label: 'Documents', icon: FileText },
      { key: 'chat', href: '/chat', label: 'AI Assistant', icon: MessageCircle },
      { key: 'tasks', href: '/tasks', label: 'My Tasks', icon: CheckSquare },
      { key: 'payment', href: '/payment', label: 'Payments', icon: CreditCard },
      { key: 'tickets', href: '/tickets', label: 'Support Tickets', icon: Bell },
      { key: 'messages', href: '/messages', label: 'Messages', icon: MessageCircle },
    ],
  },
  admin: {
    label: 'Admin',
    icon: Shield,
    items: [
      { key: 'dashboard', href: '/admin', label: 'Dashboard', icon: LayoutDashboard },
      { key: 'applications', href: '/admin/applications', label: 'Applications', icon: Inbox },
      { key: 'students', href: '/admin/students', label: 'Student Management', icon: Users },
      { key: 'documents', href: '/admin/documents', label: 'Verification Queue', icon: FileCheck, badgeKey: 'verificationQueue' },
      { key: 'analytics', href: '/admin/analytics', label: 'Analytics', icon: BarChart3 },
      { key: 'knowledge', href: '/admin/knowledge', label: 'Knowledge Base', icon: BookOpen },
      { key: 'tickets', href: '/admin/tickets', label: 'Support Tickets', icon: Bell },
      { key: 'mentors', href: '/admin/mentors', label: 'Mentor Management', icon: UserCog },
      { key: 'messages', href: '/messages', label: 'Messages', icon: MessageSquare },
    ],
  },
  department_coordinator: {
    label: 'Coordinator',
    icon: ClipboardList,
    items: [
      { key: 'dashboard', href: '/coordinator', label: 'Dashboard', icon: LayoutDashboard },
      { key: 'students', href: '/coordinator/students', label: 'Department Students', icon: Users },
      { key: 'applications', href: '/coordinator/applications', label: 'Applications', icon: Inbox },
      { key: 'interviews', href: '/coordinator/interviews', label: 'Interviews', icon: Calendar },
      { key: 'reports', href: '/coordinator/reports', label: 'Reports', icon: BarChart3 },
    ],
  },
  mentor: {
    label: 'Mentor',
    icon: Users,
    items: [
      { key: 'dashboard', href: '/mentor', label: 'Dashboard', icon: LayoutDashboard },
      { key: 'students', href: '/mentor/students', label: 'Assigned Students', icon: Users },
      { key: 'schedule', href: '/mentor/schedule', label: 'Meetings', icon: Calendar },
      { key: 'notes', href: '/mentor/notes', label: 'Mentor Notes', icon: FileText },
      { key: 'tickets', href: '/mentor/tickets', label: 'Active Tickets', icon: Bell },
      { key: 'messages', href: '/messages', label: 'Messages', icon: MessageSquare },
    ],
  },
  system_admin: {
    label: 'System Admin',
    icon: Terminal,
    items: [
      { key: 'overview', href: '/system-admin', label: 'System Overview', icon: LayoutDashboard },
      { key: 'users', href: '/system-admin/users', label: 'Users', icon: Users },
      { key: 'roles', href: '/system-admin/roles', label: 'Roles', icon: Key },
      { key: 'permissions', href: '/system-admin/permissions', label: 'Permissions', icon: Shield },
      { key: 'audit', href: '/system-admin/audit', label: 'Audit Logs', icon: ClipboardList },
      { key: 'monitoring', href: '/system-admin/monitoring', label: 'System Health', icon: Activity },
      { key: 'settings', href: '/system-admin/settings', label: 'Platform Settings', icon: Settings },
    ],
  },
}

const roleColors = {
  student: { text: 'text-indigo-600 dark:text-indigo-400', activeBg: 'bg-indigo-50 dark:bg-indigo-500/10', activeBar: 'bg-indigo-500' },
  admin: { text: 'text-blue-600 dark:text-blue-400', activeBg: 'bg-blue-50 dark:bg-blue-500/10', activeBar: 'bg-blue-500' },
  department_coordinator: { text: 'text-emerald-600 dark:text-emerald-400', activeBg: 'bg-emerald-50 dark:bg-emerald-500/10', activeBar: 'bg-emerald-500' },
  mentor: { text: 'text-amber-600 dark:text-amber-400', activeBg: 'bg-amber-50 dark:bg-amber-500/10', activeBar: 'bg-amber-500' },
  system_admin: { text: 'text-rose-600 dark:text-rose-400', activeBg: 'bg-rose-50 dark:bg-rose-500/10', activeBar: 'bg-rose-500' },
}

function Tooltip({ children, content, collapsed }) {
  const [show, setShow] = useState(false)
  if (!collapsed) return children
  return (
    <div className="relative" onMouseEnter={() => setShow(true)} onMouseLeave={() => setShow(false)}>
      {children}
      <AnimatePresence>
        {show && (
          <motion.div
            initial={{ opacity: 0, x: -4 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -4 }}
            className="absolute left-full ml-2 top-1/2 -translate-y-1/2 px-2.5 py-1.5 rounded-lg bg-slate-900 dark:bg-slate-700 text-white text-xs font-medium whitespace-nowrap shadow-elevated z-50 pointer-events-none"
          >
            {content}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

export default function Sidebar() {
  const pathname = usePathname()
  const { user, logout } = useAuth()
  const { collapsed, mobileOpen, toggleCollapsed, closeMobile } = useSidebar()
  const [hoveredItem, setHoveredItem] = useState(null)
  const [unreadCount, setUnreadCount] = useState(0)
  const [queueCount, setQueueCount] = useState(0)
  const [profileMenuOpen, setProfileMenuOpen] = useState(false)
  const profileMenuRef = useRef(null)

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (profileMenuRef.current && !profileMenuRef.current.contains(e.target)) {
        setProfileMenuOpen(false)
      }
    }
    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  useEffect(() => {
    if (!user) return
    const fetchUnread = async () => {
      try {
        const { messages } = await import('@/lib/api')
        const data = await messages.getUnreadCount()
        setUnreadCount(data.total_unread || 0)
      } catch {}
    }
    fetchUnread()
    const interval = setInterval(fetchUnread, 15000)
    return () => clearInterval(interval)
  }, [user])

  useEffect(() => {
    if (!user || user.role !== 'admin') return
    const fetchQueue = async () => {
      try {
        const { admin } = await import('@/lib/api')
        const data = await admin.verificationQueueCount()
        setQueueCount(data.count || 0)
      } catch {}
    }
    fetchQueue()
    const interval = setInterval(fetchQueue, 15000)
    return () => clearInterval(interval)
  }, [user])

  useEffect(() => {
    if (pathname === '/messages') setUnreadCount(0) // eslint-disable-line react-hooks/set-state-in-effect
  }, [pathname])

  const role = user?.role || 'student'
  const config = NAV_CONFIG[role] || NAV_CONFIG.student
  const colors = roleColors[role] || roleColors.student
  const RoleIcon = config.icon
  // ROLE_ROUTES is authoritative (A-14). Hiding a stray item here also keeps
  // the sidebar from advertising a route that AppShell will reject.
  const navItems = config.items.filter((item) => isRouteAuthorized(role, item.href))

  const handleLogout = () => {
    logout()
    closeMobile()
  }

  const isRouteMatch = (href) => {
    if (href === '/') return pathname === '/'
    return pathname === href || pathname.startsWith(href + '/')
  }

  const activeHref = navItems
    .filter((item) => isRouteMatch(item.href))
    .sort((a, b) => b.href.length - a.href.length)[0]?.href ?? null

  return (
    <aside
      className="flex flex-col h-full w-full bg-sidebar border-r border-sidebar-border"
      aria-label="Sidebar navigation"
    >
      {/* Logo */}
      <div className={cn(
        'flex items-center border-b border-sidebar-border transition-all duration-300',
        collapsed ? 'justify-center px-2 py-4' : 'gap-3 px-4 py-4'
      )}>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src="/saarthi-icon.svg"
          alt="Saarthi Logo"
          className="w-8 h-8 rounded-xl object-contain flex-shrink-0 shadow-sm"
        />
        <AnimatePresence mode="wait">
          {!collapsed && (
            <motion.div
              key="brand"
              initial={{ opacity: 0, width: 0 }}
              animate={{ opacity: 1, width: 'auto' }}
              exit={{ opacity: 0, width: 0 }}
              className="min-w-0 overflow-hidden flex items-center gap-3"
            >
              <div className="min-w-0">
                <p className="font-bold text-sidebar-foreground text-sm leading-tight">Saarthi</p>
                <p className="text-[10px] text-muted-foreground truncate">Agentic Onboarding</p>
              </div>
              <button
                onClick={toggleCollapsed}
                className="p-1 rounded-md hover:bg-sidebar-accent text-muted-foreground hover:text-foreground transition-all flex-shrink-0"
                aria-label="Collapse sidebar"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
            </motion.div>
          )}
        </AnimatePresence>
        {collapsed && (
          <button
            onClick={toggleCollapsed}
            className="absolute -right-3 top-5 w-6 h-6 rounded-full border border-sidebar-border bg-sidebar flex items-center justify-center text-muted-foreground hover:text-foreground hover:border-foreground/20 transition-all shadow-soft z-10"
            aria-label="Expand sidebar"
          >
            <ChevronRight className="w-3 h-3" />
          </button>
        )}
      </div>

      {/* Role badge */}
      <AnimatePresence>
        {!collapsed && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            className="px-4 pt-4 pb-2 overflow-hidden"
          >
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-primary shadow-sm">
              <RoleIcon className="w-3.5 h-3.5 text-primary-foreground" />
              <span className="text-xs font-semibold text-primary-foreground">{config.label}</span>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Navigation */}
      <nav className={cn('flex-1 overflow-y-auto scrollbar-hide', collapsed ? 'px-2 py-3' : 'px-3 py-3')}>
        <div className="space-y-0.5">
          {navItems.map((item) => {
            const Icon = item.icon
            const isActive = item.href === activeHref
            const isMessages = item.key === 'messages'
            const badgeValue = isMessages && unreadCount > 0
              ? (unreadCount > 99 ? '99+' : String(unreadCount))
              : item.badgeKey === 'verificationQueue' && queueCount > 0
                ? String(queueCount)
                : item.badge

            return (
              <Tooltip key={item.key} content={item.label} collapsed={collapsed}>
                <Link
                  href={item.href}
                  onClick={closeMobile}
                  className={cn(
                    'flex items-center gap-3 rounded-lg transition-all duration-200 group relative',
                    collapsed ? 'justify-center p-2.5' : 'px-3 py-2.5',
                    isActive
                      ? `${colors.activeBg} ${colors.text} font-medium shadow-sm`
                      : 'text-muted-foreground hover:text-foreground hover:bg-sidebar-accent'
                  )}
                  onMouseEnter={() => setHoveredItem(item.href)}
                  onMouseLeave={() => setHoveredItem(null)}
                  aria-label={item.label}
                  aria-current={isActive ? 'page' : undefined}
                >
                  <Icon className={cn('w-5 h-5 flex-shrink-0 transition-transform', isActive && 'scale-110', hoveredItem === item.href && !isActive && 'scale-110')} />
                  {!collapsed && <span className="text-sm truncate flex-1">{item.label}</span>}
                  {badgeValue && !collapsed && (
                    <span className="px-1.5 py-0.5 text-[10px] font-bold rounded-full bg-red-500 text-white min-w-[18px] text-center leading-tight">
                      {badgeValue}
                    </span>
                  )}
                  {badgeValue && collapsed && (
                    <span className="absolute -top-0.5 -right-0.5 w-4 h-4 rounded-full bg-red-500 text-white text-[8px] font-bold flex items-center justify-center">
                      {badgeValue.length > 2 ? badgeValue : badgeValue}
                    </span>
                  )}
                  {isActive && !collapsed && (
                    <div className={cn('absolute left-0 top-1/2 -translate-y-1/2 w-0.5 h-5 rounded-full', colors.activeBar)} />
                  )}
                </Link>
              </Tooltip>
            )
          })}
        </div>
      </nav>

      {/* User section */}
      <div className="border-t border-sidebar-border">
        <div className={cn('transition-all duration-300', collapsed ? 'p-2' : 'p-3')} ref={profileMenuRef}>
          <Tooltip content="Profile Options" collapsed={collapsed}>
            <div className="relative">
              <div
                onClick={() => collapsed && setProfileMenuOpen(!profileMenuOpen)}
                className={cn(
                  'flex items-center rounded-lg transition-all',
                  collapsed ? 'justify-center p-1 cursor-pointer hover:bg-sidebar-accent/50' : 'gap-3 px-3 py-2 bg-sidebar-accent/50 mb-2'
                )}
              >
                <div className={cn(
                  'rounded-full bg-primary flex items-center justify-center text-primary-foreground font-bold flex-shrink-0 shadow-sm',
                  collapsed ? 'w-8 h-8 text-xs' : 'w-8 h-8 text-xs'
                )}>
                  {user?.full_name?.[0] || user?.email?.[0] || '?'}
                </div>
                {!collapsed && (
                  <>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium text-sidebar-foreground truncate leading-tight">{user?.full_name || 'User'}</p>
                      <p className="text-[10px] text-muted-foreground truncate">{user?.email || ''}</p>
                    </div>
                    <button
                      onClick={(e) => {
                        e.stopPropagation()
                        setProfileMenuOpen(!profileMenuOpen)
                      }}
                      className="p-1 rounded-md hover:bg-sidebar-accent text-muted-foreground hover:text-foreground transition-all flex-shrink-0"
                      aria-label="User actions"
                      aria-expanded={profileMenuOpen}
                    >
                      <MoreVertical className="w-4 h-4" />
                    </button>
                  </>
                )}
              </div>

              {/* Dropdown Menu */}
              <AnimatePresence>
                {profileMenuOpen && (
                  <motion.div
                    initial={{ opacity: 0, y: collapsed ? 0 : 8, x: collapsed ? 8 : 0, scale: 0.95 }}
                    animate={{ opacity: 1, y: 0, x: 0, scale: 1 }}
                    exit={{ opacity: 0, y: collapsed ? 0 : 8, x: collapsed ? 8 : 0, scale: 0.95 }}
                    className={cn(
                      "absolute bg-popover text-popover-foreground border border-border rounded-xl shadow-elevated p-1.5 z-50 min-w-[200px]",
                      collapsed ? "left-full bottom-2 ml-2 origin-left" : "bottom-full left-0 mb-2 w-full origin-bottom-left"
                    )}
                  >
                    <div className="px-2.5 py-1.5 border-b border-border/60">
                      <p className="text-xs font-semibold text-foreground truncate">{user?.full_name || 'User'}</p>
                      <p className="text-[10px] text-muted-foreground truncate capitalize">{user?.role?.replace(/_/g, ' ') || 'Student'}</p>
                    </div>
                    <div className="h-1" />
                    <Link
                      href="/settings"
                      onClick={() => setProfileMenuOpen(false)}
                      className="flex items-center gap-2.5 w-full px-2.5 py-2 text-xs text-muted-foreground hover:text-foreground hover:bg-accent rounded-lg transition-all"
                    >
                      <Settings className="w-4 h-4" />
                      <span>Account Settings</span>
                    </Link>
                    {role === 'student' && (
                      <Link
                        href="/chat"
                        onClick={() => {
                          setProfileMenuOpen(false)
                          closeMobile()
                        }}
                        className="flex items-center gap-2.5 w-full px-2.5 py-2 text-xs text-muted-foreground hover:text-foreground hover:bg-accent rounded-lg transition-all"
                      >
                        <HelpCircle className="w-4 h-4" />
                        <span>Help & Support</span>
                      </Link>
                    )}
                    <div className="my-1 border-t border-border/60" />
                    <button
                      onClick={() => {
                        setProfileMenuOpen(false)
                        handleLogout()
                      }}
                      className="flex items-center gap-2.5 w-full px-2.5 py-2 text-xs text-red-600 hover:bg-red-50 dark:hover:bg-red-500/10 rounded-lg transition-all text-left"
                    >
                      <LogOut className="w-4 h-4" />
                      <span>Sign Out</span>
                    </button>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          </Tooltip>
        </div>
      </div>
    </aside>
  )
}
