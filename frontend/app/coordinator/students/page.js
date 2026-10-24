'use client'

import { useState, useEffect, Suspense } from 'react'
import { useSearchParams } from 'next/navigation'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import AppShell from '@/components/AppShell'
import { withCoordinatorRoute } from '@/lib/protected-route'
import { coordinator as coordinatorApi } from '@/lib/api'

function getAdmissionStatus(s) {
  return (s.admission_status || s.status || '').toString().toUpperCase()
}

function CoordinatorStudents() {
  return (
    <AppShell>
      <Suspense fallback={<div className="p-8 text-center text-sm text-muted-foreground">Loading department students...</div>}>
        <CoordinatorStudentsContent />
      </Suspense>
    </AppShell>
  )
}

function CoordinatorStudentsContent() {
  const searchParams = useSearchParams()
  const [students, setStudents] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    async function load() {
      try {
        // Guardrail: normalize the `status` query param to the backend's
        // UPPERCASE enum; backend 422s on unknown values with a clear message.
        const rawFilter = searchParams.get('status')
        const statusFilter = rawFilter ? rawFilter.toUpperCase() : null
        const data = await coordinatorApi.students(statusFilter)
        setStudents(Array.isArray(data) ? data : [])
      } catch (e) {
        console.error(e)
        setError(e.message || 'Failed to load students')
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [searchParams])

  const statusMap = {
    APPLIED: 'warning',
    DOCUMENTS_UPLOADED: 'warning',
    DOCUMENTS_VERIFIED: 'default',
    APPROVED: 'success',
    REJECTED: 'destructive',
    ENROLLED: 'info',
    NOT_APPLIED: 'secondary',
  }

  return (
      <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Department Students</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">Students assigned to your department</p>
      </div>
      <Card>
        <CardHeader><CardTitle>All Students</CardTitle></CardHeader>
        <CardContent className="p-0">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b bg-slate-50 dark:bg-slate-800/50">
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Name</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Email</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Department</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Status</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Stage</th>
                </tr>
              </thead>
              <tbody>
                {loading && (
                  <tr>
                    <td colSpan={5} className="py-6 px-4">
                      <div className="space-y-3">
                        <Skeleton className="h-6 w-full" />
                        <Skeleton className="h-6 w-full" />
                        <Skeleton className="h-6 w-full" />
                      </div>
                    </td>
                  </tr>
                )}
                {error && (
                  <tr>
                    <td colSpan={5} className="py-8 text-center text-red-500">{error}</td>
                  </tr>
                )}
                {!loading && !error && students.map((s) => {
                  const st = getAdmissionStatus(s)
                  return (
                  <tr key={s.id} className="border-b border-slate-100 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800/50">
                    <td className="py-3 px-4 text-slate-900 dark:text-white font-medium">{s.full_name || s.email}</td>
                    <td className="py-3 px-4 text-slate-600 dark:text-slate-400">{s.email}</td>
                    <td className="py-3 px-4 text-slate-600 dark:text-slate-400 font-medium">{s.department || 'Unassigned'}</td>
                    <td className="py-3 px-4">
                      <Badge variant={statusMap[st] || 'secondary'}>{st ? st.replace(/_/g, ' ') : '-'}</Badge>
                    </td>
                    <td className="py-3 px-4 text-slate-600 dark:text-slate-400 capitalize">{s.stage || '-'}</td>
                  </tr>
                  )
                })}
                {!loading && !error && students.length === 0 && <tr><td colSpan={5} className="py-8 text-center text-slate-500">No students found</td></tr>}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

export default withCoordinatorRoute(CoordinatorStudents)
