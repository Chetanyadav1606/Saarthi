'use client'

import { useEffect, useCallback } from 'react'
import { useRouter, usePathname } from 'next/navigation'
import { useAuth } from '@/lib/auth'
import { SidebarProvider, useSidebar } from '@/lib/sidebar-context'
import { isRouteAuthorized } from '@/lib/roles'
import Sidebar from '@/components/Sidebar'
import TopNavbar from '@/components/TopNavbar'
import { cn } from '@/lib/utils'
import { motion, AnimatePresence } from 'framer-motion'
import ForbiddenPage from '@/components/ForbiddenPage'

const PUBLIC_PATHS = ['/', '/login', '/signup', '/forgot-password', '/reset-password']

function ShellContent({ children }) {
  const { user, loading } = useAuth()
  const router = useRouter()
  const pathname = usePathname()
  const { collapsed, mobileOpen, closeMobile } = useSidebar()
  const getDashboard = useCallback((role) => {
    const dashboards = {
      student: '/dashboard',
      admin: '/admin',
      mentor: '/mentor',
      department_coordinator: '/coordinator',
      system_admin: '/system-admin',
    }
    return dashboards[role] || '/dashboard'
  }, [])

  useEffect(() => {
    if (!loading && !user) {
      if (!PUBLIC_PATHS.includes(pathname)) {
        router.push('/login')
      }
      return
    }
    if (user && !PUBLIC_PATHS.includes(pathname)) {
      if (!isRouteAuthorized(user.role, pathname)) {
        router.push(getDashboard(user.role))
      }
    }
  }, [user, loading, router, pathname, getDashboard])
  const unauthorized = user && !PUBLIC_PATHS.includes(pathname) && !isRouteAuthorized(user.role, pathname);

  useEffect(() => { closeMobile() }, [pathname])
  useEffect(() => {
    return () => { document.body.style.overflow = '' }
  }, [])

  if (unauthorized) return <ForbiddenPage />;
  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-screen bg-background">
        <div className="text-center space-y-4">
          <div className="relative mx-auto w-10 h-10">
            <div className="absolute inset-0 rounded-full border-2 border-primary/30" />
            <div className="absolute inset-0 rounded-full border-2 border-primary border-t-transparent animate-spin" />
          </div>
          <p className="text-sm text-muted-foreground font-medium">Loading Saarthi...</p>
        </div>
      </div>
    )
  }

  if (!user || PUBLIC_PATHS.includes(pathname)) return children

  return (
    <div className="flex h-screen overflow-hidden bg-background">
      {/* Mobile overlay */}
      <AnimatePresence>
        {mobileOpen && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="fixed inset-0 bg-black/50 backdrop-blur-sm z-40 md:hidden"
            onClick={closeMobile}
          />
        )}
      </AnimatePresence>

      {/* Mobile sidebar drawer */}
      <AnimatePresence>
        {mobileOpen && (
          <motion.div
            initial={{ x: '-100%' }}
            animate={{ x: 0 }}
            exit={{ x: '-100%' }}
            transition={{ type: 'spring', damping: 30, stiffness: 300 }}
            className="fixed inset-y-0 left-0 z-50 w-80 max-w-[85vw] overscroll-contain md:hidden"
          >
            <Sidebar />
          </motion.div>
        )}
      </AnimatePresence>

      {/* Desktop sidebar */}
      <div className={cn(
        'hidden md:block flex-shrink-0 transition-[width] duration-300 ease-[cubic-bezier(0.4,0,0.2,1)]',
        collapsed ? 'w-[68px]' : 'w-72'
      )}>
        <Sidebar />
      </div>

      {/* Main content area */}
      <div className="flex-1 flex flex-col min-w-0">
        <TopNavbar />
        <main className="flex-1 overflow-y-auto">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 lg:py-8 animate-fade-in">
            {children}
          </div>
        </main>
      </div>
    </div>
  )
}

export default function AppShell({ children }) {
  return (
    <SidebarProvider>
      <ShellContent>{children}</ShellContent>
    </SidebarProvider>
  )
}
