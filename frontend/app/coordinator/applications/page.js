'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { Loader2 } from 'lucide-react'
import AppShell from '@/components/AppShell'
import { withCoordinatorRoute } from '@/lib/protected-route'
import { coordinator as coordinatorApi } from '@/lib/api'

// Backend enum values are UPPERCASE (NOT_APPLIED, APPLIED, DOCUMENTS_UPLOADED,
// DOCUMENTS_VERIFIED, APPROVED, REJECTED, ENROLLED). The review queue is
// DOCUMENTS_UPLOADED (+ APPLIED legacy). Never filter on lowercase `status` —
/// `UserRead` exposes `admission_status`, not `status`.
const REVIEWABLE = new Set(['DOCUMENTS_UPLOADED', 'APPLIED'])

// W7-02: Approve/Reject here records a screening recommendation
// (`screening_status`); it does not change `admission_status`. Final approval
// is an admin action, so screened students leave this queue.
function getScreening(a) {
  return (a.screening_status || '').toString().toUpperCase()
}

function getAdmissionStatus(a) {
  return (a.admission_status || a.status || '').toString().toUpperCase()
}

function CoordinatorApplications() {
  const [applications, setApplications] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [actionLoading, setActionLoading] = useState(null)
  const [actionError, setActionError] = useState(null)

  useEffect(() => {
    async function load() {
      try {
        // Guardrail: shared api client handles auth + 401 refresh.
        const data = await coordinatorApi.students()
        setApplications(Array.isArray(data) ? data : [])
      } catch (e) {
        console.error(e)
        setError(e.message || 'Failed to load applications')
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [])

  const handleStatus = async (id, status) => {
    setActionLoading(id)
    setActionError(null)
    try {
      // Guardrail: backend accepts case-insensitive values, but always send
      // canonical UPPERCASE enum members.
      const res = await coordinatorApi.updateStudentStatus(id, status)
      setApplications(prev => prev.map(a => a.id === id
        ? {
            ...a,
            screening_status: res?.screening_status ?? a.screening_status,
            admission_status: res?.admission_status ?? a.admission_status,
          }
        : a))
    } catch (e) {
      console.error(e)
      setActionError(e.message || 'Failed to update status')
    } finally {
      setActionLoading(null)
    }
  }

  const statusMap = {
    APPLIED: 'warning',
    DOCUMENTS_UPLOADED: 'warning',
    DOCUMENTS_VERIFIED: 'default',
    APPROVED: 'success',
    REJECTED: 'destructive',
    ENROLLED: 'info',
    NOT_APPLIED: 'secondary',
  }

  const pending = applications.filter((a) => REVIEWABLE.has(getAdmissionStatus(a)) && !getScreening(a))
  const screenedCount = applications.filter((a) => getScreening(a)).length

  return (
    <AppShell>
      <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Pending Approvals</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Screen applications in your department. Your decision is a recommendation; an admin gives final approval.
          {screenedCount > 0 && ` ${screenedCount} already screened.`}
        </p>
      </div>
      {actionError && (
        <div className="p-3 rounded-lg bg-destructive/10 border border-destructive/20">
          <p className="text-sm text-destructive">{actionError}</p>
        </div>
      )}
      <Card>
        <CardHeader><CardTitle>Applications</CardTitle></CardHeader>
        <CardContent className="p-0">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b bg-slate-50 dark:bg-slate-800/50">
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Name</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Email</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Status</th>
                  <th className="text-right py-3 px-4 font-medium text-slate-500">Actions</th>
                </tr>
              </thead>
              <tbody>
                {loading && (
                  <tr>
                    <td colSpan={4} className="py-6 px-4">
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
                    <td colSpan={4} className="py-8 text-center text-red-500">{error}</td>
                  </tr>
                )}
                {!loading && !error && pending.map((app) => {
                  const st = getAdmissionStatus(app)
                  return (
                  <tr key={app.id} className="border-b border-slate-100 dark:border-slate-800">
                    <td className="py-3 px-4 text-slate-900 dark:text-white font-medium">{app.full_name || app.email}</td>
                    <td className="py-3 px-4 text-slate-600 dark:text-slate-400">{app.email}</td>
                    <td className="py-3 px-4">
                      <Badge variant={statusMap[st] || 'secondary'}>{st.replace(/_/g, ' ')}</Badge>
                    </td>
                    <td className="py-3 px-4 text-right">
                      <div className="flex justify-end gap-2">
                        <Button
                          size="sm"
                          variant="outline"
                          className="text-emerald-600"
                          disabled={actionLoading === app.id}
                          onClick={() => handleStatus(app.id, 'APPROVED')}
                        >
                          {actionLoading === app.id ? <Loader2 className="w-4 h-4 animate-spin" /> : 'Approve'}
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          className="text-red-600"
                          disabled={actionLoading === app.id}
                          onClick={() => handleStatus(app.id, 'REJECTED')}
                        >
                          {actionLoading === app.id ? <Loader2 className="w-4 h-4 animate-spin" /> : 'Reject'}
                        </Button>
                      </div>
                    </td>
                  </tr>
                  )
                })}
                {!loading && !error && pending.length === 0 && (
                  <tr><td colSpan={4} className="py-8 text-center text-slate-500">No applications waiting for screening</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </div>
    </AppShell>
  )
}

export default withCoordinatorRoute(CoordinatorApplications)
