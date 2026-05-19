'use client'

import { usePathname, useRouter } from 'next/navigation'
import { useAuth } from '@/lib/auth'
import { useTheme } from '@/lib/theme'
import { useSidebar } from '@/lib/sidebar-context'
import { cn } from '@/lib/utils'
import { ROLE_LABELS, ROLE_COLORS } from '@/lib/roles'
import {
  PanelLeft, Search, Bell, Sun, Moon, ChevronRight, Home,
  ChevronDown, LogOut, User, Settings, ArrowLeft
} from 'lucide-react'
import { useState, useRef, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'

const PAGE_TITLES = {
  '/dashboard': 'Dashboard',
  '/admin': 'Admin Center',
  '/admin/applications': 'Applications',
  '/admin/students': 'Student Management',
  '/admin/documents': 'Verification Queue',
  '/admin/analytics': 'Analytics',
  '/admin/knowledge': 'Knowledge Base',
  '/admin/mentors': 'Mentor Management',
  '/admin/tickets': 'Support Tickets',
  '/coordinator': 'Coordinator Dashboard',
  '/mentor': 'Mentor Dashboard',
  '/system-admin': 'System Admin',
  '/system-admin/users': 'Users',
  '/system-admin/roles': 'Roles',
  '/system-admin/permissions': 'Permissions',
  '/system-admin/audit': 'Audit Logs',
  '/system-admin/monitoring': 'System Health',
  '/system-admin/settings': 'Platform Settings',
  '/chat': 'Ask Saarthi',
  '/admission': 'AI Admission',
  '/documents': 'Documents',
  '/tasks': 'Tasks',
  '/payment': 'Payments',
  '/login': 'Sign In',
  '/signup': 'Sign Up',
}

function Breadcrumbs() {
  const pathname = usePathname()
  const router = useRouter()
  const segments = pathname.split('/').filter(Boolean)

  const crumbs = []
  let currentPath = ''
  for (let i = 0; i < segments.length; i++) {
    currentPath += '/' + segments[i]
    const title = PAGE_TITLES[currentPath] || segments[i].replace(/-/g, ' ').replace(/\b\w/g, c => c.toUpperCase())
    // Check if segment looks like a UUID (skip labeling it)
    const isId = /^[0-9a-f]{8}-[0-9a-f]{4}-/.test(segments[i])
    crumbs.push({
      label: isId ? 'Detail' : title,
      path: currentPath,
      isLast: i === segments.length - 1,
      isClickable: !isId && i < segments.length - 1,
    })
  }

  return (
    <nav className="hidden sm:flex items-center gap-1 text-xs text-muted-foreground" aria-label="Breadcrumb">
      {/* Back button for nested pages */}
      {segments.length > 1 && (
        <button
          onClick={() => router.back()}
          className="p-1 rounded-md hover:bg-accent transition-colors mr-1"
          aria-label="Go back"
        >
          <ArrowLeft className="w-3.5 h-3.5" />
        </button>
      )}
      <Home className="w-3.5 h-3.5 flex-shrink-0" />
      {crumbs.map((crumb, i) => (
        <span key={i} className="flex items-center gap-1">
          <ChevronRight className="w-3 h-3 flex-shrink-0" />
          {crumb.isClickable ? (
            <button
              onClick={() => router.push(crumb.path)}
              className="hover:text-foreground transition-colors capitalize"
            >
              {crumb.label}
            </button>
          ) : (
            <span className={cn('capitalize', crumb.isLast && 'text-foreground font-semibold')}>
              {crumb.label}
            </span>
          )}
        </span>
      ))}
    </nav>
  )
}

function NotificationBell() {
  const NOTIFICATION_COUNT = 3
  return (
    <button className="relative p-2 rounded-lg text-muted-foreground hover:text-foreground hover:bg-accent transition-all duration-200" aria-label={`${NOTIFICATION_COUNT} unread notifications`}>
      <Bell className="w-5 h-5" />
      <span className="absolute top-1.5 right-1.5 w-2 h-2 bg-red-500 rounded-full animate-ping-subtle" />
      {NOTIFICATION_COUNT > 0 && (
        <span className="absolute -top-0.5 -right-0.5 min-w-[16px] h-4 flex items-center justify-center px-1 rounded-full bg-red-500 text-[9px] font-bold text-white leading-none">
          {NOTIFICATION_COUNT}
        </span>
      )}
      <span className="sr-only">{NOTIFICATION_COUNT} unread notifications</span>
    </button>
  )
}

function SearchBar() {
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState(false)
  const inputRef = useRef(null)

  useEffect(() => {
    const handleKeyDown = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault()
        setOpen(true)
      }
      if (e.key === 'Escape') {
        setOpen(false)
        inputRef.current?.blur()
      }
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [])

  useEffect(() => {
    if (open && inputRef.current) {
      inputRef.current.focus()
    }
  }, [open])

  return (
    <div className="relative hidden md:block">
      <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
      <input
        ref={inputRef}
        type="text"
        placeholder="Search..."
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        className="w-56 lg:w-72 h-9 pl-9 pr-12 rounded-lg border border-input bg-background text-sm placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring/30 transition-all"
        aria-label="Search (Cmd+K)"
      />
      <kbd className="absolute right-2.5 top-1/2 -translate-y-1/2 hidden lg:inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded border border-border bg-muted text-[10px] font-medium text-muted-foreground">
        <span className="text-[9px]">⌘</span>K
      </kbd>
    </div>
  )
}

function ProfileDropdown() {
  const { user, logout } = useAuth()
  const [open, setOpen] = useState(false)
  const ref = useRef(null)

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (ref.current && !ref.current.contains(e.target)) setOpen(false)
    }
    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  const initials = user?.full_name
    ? user.full_name.split(' ').map(n => n[0]).join('').toUpperCase().slice(0, 2)
    : user?.email?.[0]?.toUpperCase() || '?'

  return (
    <div ref={ref} className="relative">
      <button
        onClick={() => setOpen(!open)}
        className="flex items-center gap-2 pl-2 border-l border-border group"
        aria-label="Profile menu"
        aria-expanded={open}
      >
        <div className="w-8 h-8 rounded-full bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center text-white text-xs font-bold flex-shrink-0 ring-2 ring-background group-hover:ring-indigo-300 dark:group-hover:ring-indigo-700 transition-all">
          {initials}
        </div>
        <div className="hidden lg:block text-left">
          <p className="text-sm font-medium text-foreground leading-tight">{user?.full_name || 'User'}</p>
          <p className="text-[10px] text-muted-foreground">{ROLE_LABELS[user?.role] || user?.role}</p>
        </div>
        <ChevronDown className="hidden lg:block w-3.5 h-3.5 text-muted-foreground transition-transform duration-200" style={{ transform: open ? 'rotate(180deg)' : 'rotate(0)' }} />
      </button>

      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, y: 8, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 8, scale: 0.96 }}
            transition={{ duration: 0.15 }}
            className="absolute right-0 top-full mt-2 w-56 rounded-xl border border-border bg-popover shadow-elevated p-1.5 z-50"
          >
            <div className="px-3 py-2 mb-1 border-b border-border">
              <p className="text-sm font-medium text-foreground">{user?.full_name || 'User'}</p>
              <p className="text-xs text-muted-foreground">{user?.email || ''}</p>
            </div>
            <button className="flex items-center gap-2.5 w-full px-3 py-2 rounded-lg text-sm text-foreground hover:bg-accent transition-colors">
              <User className="w-4 h-4" /> Profile
            </button>
            <button className="flex items-center gap-2.5 w-full px-3 py-2 rounded-lg text-sm text-foreground hover:bg-accent transition-colors">
              <Settings className="w-4 h-4" /> Settings
            </button>
            <div className="border-t border-border mt-1 pt-1">
              <button
                onClick={() => { logout(); setOpen(false) }}
                className="flex items-center gap-2.5 w-full px-3 py-2 rounded-lg text-sm text-red-500 hover:bg-red-50 dark:hover:bg-red-500/10 transition-colors"
              >
                <LogOut className="w-4 h-4" /> Sign Out
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

export default function TopNavbar() {
  const { user } = useAuth()
  const { toggleCollapsed, openMobile } = useSidebar()
  const { theme, toggleTheme } = useTheme()
  const role = user?.role || 'student'
  const roleColors = ROLE_COLORS[role] || {}

  return (
    <header className="h-16 flex-shrink-0 border-b border-border bg-background/80 backdrop-blur-xl sticky top-0 z-30">
      <div className="flex items-center justify-between h-full px-4 lg:px-6">
        <div className="flex items-center gap-3">
          <button
            onClick={openMobile}
            className="p-2 -ml-2 rounded-lg hover:bg-accent transition-colors lg:hidden"
            aria-label="Open navigation menu"
          >
            <PanelLeft className="w-5 h-5 text-foreground" />
          </button>

          <button
            onClick={toggleCollapsed}
            className="hidden lg:flex p-2 -ml-2 rounded-lg hover:bg-accent transition-colors"
            aria-label="Toggle sidebar"
          >
            <PanelLeft className="w-5 h-5 text-foreground" />
          </button>

          <Breadcrumbs />
        </div>

        <div className="flex items-center gap-2">
          <SearchBar />

          <div className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-full bg-accent/50">
            <span className={cn('w-1.5 h-1.5 rounded-full', roleColors.dot)} />
            <span className="text-xs font-medium text-muted-foreground">{ROLE_LABELS[role] || role}</span>
          </div>

          <NotificationBell />

          <button
            onClick={toggleTheme}
            className="p-2 rounded-lg text-muted-foreground hover:text-foreground hover:bg-accent transition-all duration-200"
            aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
          >
            {theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          </button>

          <ProfileDropdown />
        </div>
      </div>
    </header>
  )
}
