'use client'

import { useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { useAuth } from '@/lib/auth'

/**
 * Protected route wrapper - redirects to login if not authenticated
 */
export function withProtectedRoute(Component) {
  return function ProtectedComponent(props) {
    const { user, loading } = useAuth()
    const router = useRouter()

    useEffect(() => {
      if (!loading && !user) {
        router.push('/login')
      }
    }, [user, loading, router])

    if (loading) {
      return (
        <div className="flex items-center justify-center h-screen bg-gray-50">
          <div className="text-center">
            <div className="w-12 h-12 border-4 border-indigo-200 border-t-indigo-600 rounded-full animate-spin mx-auto mb-4"></div>
            <p className="text-gray-600">Loading...</p>
          </div>
        </div>
      )
    }

    if (!user) return null

    return <Component {...props} />
  }
}

/**
 * Admin-only route wrapper
 */
export function withAdminRoute(Component) {
  return function AdminComponent(props) {
    const { user, loading } = useAuth()
    const router = useRouter()

    useEffect(() => {
      if (!loading) {
        if (!user) {
          router.push('/login')
        } else if (user.role !== 'admin' && user.role !== 'system_admin') {
          router.push('/dashboard')
        }
      }
    }, [user, loading, router])

    if (loading) {
      return (
        <div className="flex items-center justify-center h-screen bg-gray-50">
          <div className="text-center">
            <div className="w-12 h-12 border-4 border-indigo-200 border-t-indigo-600 rounded-full animate-spin mx-auto mb-4"></div>
            <p className="text-gray-600">Loading...</p>
          </div>
        </div>
      )
    }

    if (!user || (user.role !== 'admin' && user.role !== 'system_admin')) return null

    return <Component {...props} />
  }
}

/**
 * Mentor-only route wrapper
 */
export function withMentorRoute(Component) {
  return function MentorComponent(props) {
    const { user, loading } = useAuth()
    const router = useRouter()

    useEffect(() => {
      if (!loading) {
        if (!user) {
          router.push('/login')
        } else if (user.role !== 'mentor' && user.role !== 'admin' && user.role !== 'system_admin') {
          router.push('/dashboard')
        }
      }
    }, [user, loading, router])

    if (loading) {
      return (
        <div className="flex items-center justify-center h-screen bg-gray-50">
          <div className="text-center">
            <div className="w-12 h-12 border-4 border-indigo-200 border-t-indigo-600 rounded-full animate-spin mx-auto mb-4"></div>
            <p className="text-gray-600">Loading...</p>
          </div>
        </div>
      )
    }

    if (!user || (user.role !== 'mentor' && user.role !== 'admin' && user.role !== 'system_admin')) return null

    return <Component {...props} />
  }
}

/**
 * Coordinator-only route wrapper
 */
export function withCoordinatorRoute(Component) {
  return function CoordinatorComponent(props) {
    const { user, loading } = useAuth()
    const router = useRouter()

    useEffect(() => {
      if (!loading) {
        if (!user) {
          router.push('/login')
        } else if (user.role !== 'department_coordinator' && user.role !== 'admin' && user.role !== 'system_admin') {
          router.push('/dashboard')
        }
      }
    }, [user, loading, router])

    if (loading) {
      return (
        <div className="flex items-center justify-center h-screen bg-gray-50">
          <div className="text-center">
            <div className="w-12 h-12 border-4 border-indigo-200 border-t-indigo-600 rounded-full animate-spin mx-auto mb-4"></div>
            <p className="text-gray-600">Loading...</p>
          </div>
        </div>
      )
    }

    if (!user || (user.role !== 'department_coordinator' && user.role !== 'admin' && user.role !== 'system_admin')) return null

    return <Component {...props} />
  }
}

/**
 * System-admin-only route wrapper
 */
export function withSystemAdminRoute(Component) {
  return function SystemAdminComponent(props) {
    const { user, loading } = useAuth()
    const router = useRouter()

    useEffect(() => {
      if (!loading) {
        if (!user) {
          router.push('/login')
        } else if (user.role !== 'system_admin') {
          router.push('/dashboard')
        }
      }
    }, [user, loading, router])

    if (loading) {
      return (
        <div className="flex items-center justify-center h-screen bg-gray-50">
          <div className="text-center">
            <div className="w-12 h-12 border-4 border-indigo-200 border-t-indigo-600 rounded-full animate-spin mx-auto mb-4"></div>
            <p className="text-gray-600">Loading...</p>
          </div>
        </div>
      )
    }

    if (!user || user.role !== 'system_admin') return null

    return <Component {...props} />
  }
}

/**
 * Student route wrapper — students plus staff previewing student views.
 */
export function withStudentRoute(Component) {
  const allowed = ['student', 'admin', 'mentor', 'department_coordinator', 'system_admin']
  return function StudentComponent(props) {
    const { user, loading } = useAuth()
    const router = useRouter()

    useEffect(() => {
      if (!loading && !user) {
        router.push('/login')
      }
    }, [user, loading, router])

    if (loading) {
      return (
        <div className="flex items-center justify-center h-screen bg-gray-50">
          <div className="text-center">
            <div className="w-12 h-12 border-4 border-indigo-200 border-t-indigo-600 rounded-full animate-spin mx-auto mb-4"></div>
            <p className="text-gray-600">Loading...</p>
          </div>
        </div>
      )
    }

    if (!user || !allowed.includes(user.role)) return null

    return <Component {...props} />
  }
}

/**
 * Error boundary component for better error handling
 */
export function ErrorBoundary({ error, reset, children }) {
  return (
    <div className="min-h-screen bg-gray-50 flex items-center justify-center px-4">
      <div className="max-w-md w-full bg-white rounded-2xl shadow-lg p-8 text-center">
        <div className="mb-4">
          <div className="text-5xl mb-4">⚠️</div>
          <h1 className="text-2xl font-bold text-gray-900 mb-2">Oops!</h1>
          <p className="text-gray-600">{error?.message || 'Something went wrong'}</p>
        </div>
        <button
          onClick={reset}
          className="w-full bg-indigo-600 hover:bg-indigo-700 text-white font-semibold py-3 rounded-lg transition-colors"
        >
          Try Again
        </button>
      </div>
    </div>
  )
}
