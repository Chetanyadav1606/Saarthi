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
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-border/60">
        <div>
          <h1 className="text-2xl sm:text-3xl font-display font-bold tracking-tight text-foreground">
            Department Candidate Registry
          </h1>
          <p className="text-sm text-muted-foreground font-sans">
            Allocated candidate cohort, Centralized Admission Process (CAP) status, and lifecycle progression
          </p>
        </div>
        <Badge variant="secondary" className="font-mono text-xs px-3 py-1 self-start sm:self-auto">
          {students.length} Candidates Enlisted
        </Badge>
      </div>

      <Card className="border-border shadow-xs">
        <CardHeader className="pb-3 border-b border-border/50">
          <CardTitle className="text-base font-display font-semibold">Cohort Roster</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border bg-muted/40">
                  <th className="text-left py-3 px-4 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">Candidate Identity</th>
                  <th className="text-left py-3 px-4 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">Email Contact</th>
                  <th className="text-left py-3 px-4 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">Department Branch</th>
                  <th className="text-left py-3 px-4 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">CAP Status</th>
                  <th className="text-left py-3 px-4 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">Progression Stage</th>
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
                    <td colSpan={5} className="py-8 text-center text-xs text-destructive">{error}</td>
                  </tr>
                )}
                {!loading && !error && students.map((s) => {
                  const st = getAdmissionStatus(s)
                  return (
                  <tr key={s.id} className="border-b border-border/40 hover:bg-accent/40 transition-colors">
                    <td className="py-3 px-4">
                      <div className="flex items-center gap-3">
                        <div className="h-8 w-8 rounded-xl bg-primary/10 border border-primary/20 flex items-center justify-center text-primary font-bold font-mono text-xs">
                          {(s.full_name || s.email || '?')[0].toUpperCase()}
                        </div>
                        <span className="text-xs font-semibold text-foreground">{s.full_name || s.email}</span>
                      </div>
                    </td>
                    <td className="py-3 px-4 text-xs font-mono text-muted-foreground">{s.email}</td>
                    <td className="py-3 px-4 text-xs font-medium text-foreground">{s.department || 'General Technology'}</td>
                    <td className="py-3 px-4">
                      <Badge variant={statusMap[st] || 'secondary'} className="text-[10px] capitalize">{st ? st.replace(/_/g, ' ').toLowerCase() : '-'}</Badge>
                    </td>
                    <td className="py-3 px-4 text-xs text-muted-foreground capitalize">{s.stage || 'Dossier Review'}</td>
                  </tr>
                  )
                })}
                {!loading && !error && students.length === 0 && (
                  <tr>
                    <td colSpan={5} className="py-12 text-center text-xs text-muted-foreground">No candidate records found for this department filter</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

export default withCoordinatorRoute(CoordinatorStudents)
