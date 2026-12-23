'use client'

import { useEffect } from 'react'
import { usePathname, useRouter } from 'next/navigation'
import { useAuth } from '@/lib/auth'
import { getDashboardByRole, isRouteAuthorized } from '@/lib/roles'

function RouteLoading() {
  return (
    <div className="flex items-center justify-center h-screen bg-muted/50">
      <div className="text-center">
        <div className="w-12 h-12 border-4 border-primary/25 border-t-primary rounded-full animate-spin mx-auto mb-4"></div>
        <p className="text-muted-foreground">Loading...</p>
      </div>
    </div>
  )
}

/**
 * Shared guard for every authenticated page.
 *
 * ROLE_ROUTES is the single source of route access (A-14). An optional
 * requiredRole narrows a page further so a role-specific wrapper never
 * becomes a cross-role preview (A-15).
 */
function withRouteGuard(Component, requiredRole = null) {
  return function GuardedRoute(props) {
    const { user, loading } = useAuth()
    const router = useRouter()
    const pathname = usePathname()
    const roleAllowed = !requiredRole || user?.role === requiredRole
    const authorized = Boolean(
      user && roleAllowed && isRouteAuthorized(user.role, pathname)
    )

    useEffect(() => {
      if (!loading) {
        if (!user) {
          router.push('/login')
        } else if (!authorized) {
          router.push(getDashboardByRole(user.role))
        }
      }
    }, [user, loading, authorized, router])

    if (loading) return <RouteLoading />
    if (!authorized) return null

    return <Component {...props} />
  }
}

/**
 * Authenticated page shared by every role that lists the path in ROLE_ROUTES.
 */
export function withProtectedRoute(Component) {
  return withRouteGuard(Component)
}

/**
 * Admin-only route wrapper.
 */
export function withAdminRoute(Component) {
  return withRouteGuard(Component, 'admin')
}

/**
 * Mentor-only route wrapper.
 */
export function withMentorRoute(Component) {
  return withRouteGuard(Component, 'mentor')
}

/**
 * Coordinator-only route wrapper.
 */
export function withCoordinatorRoute(Component) {
  return withRouteGuard(Component, 'department_coordinator')
}

/**
 * System-admin-only route wrapper.
 */
export function withSystemAdminRoute(Component) {
  return withRouteGuard(Component, 'system_admin')
}

/**
 * Student-only route wrapper. Staff use their own staff pages, never the
 * student routes (A-15).
 */
export function withStudentRoute(Component) {
  return withRouteGuard(Component, 'student')
}

/**
 * Error boundary component for better error handling
 */
export function ErrorBoundary({ error, reset, children }) {
  return (
    <div className="min-h-screen bg-muted/50 flex items-center justify-center px-4">
      <div className="max-w-md w-full bg-white rounded-2xl shadow-lg p-8 text-center">
        <div className="mb-4">
          <div className="text-5xl mb-4">⚠️</div>
          <h1 className="text-2xl font-bold text-foreground mb-2">Oops!</h1>
          <p className="text-muted-foreground">{error?.message || 'Something went wrong'}</p>
        </div>
        <button
          onClick={reset}
          className="w-full bg-primary hover:bg-primary/90 text-primary-foreground font-semibold py-3 rounded-lg transition-colors"
        >
          Try Again
        </button>
      </div>
    </div>
  )
}
