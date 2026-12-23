'use client'

import Link from 'next/link'
import { ArrowRight } from 'lucide-react'
import AppShell from '@/components/AppShell'
import {
  EmptyState, ErrorState, Figures, ListSkeleton, NextStep, PageHeader, Panel, StatusBadge, nextStepButton,
} from '@/components/shared'
import { CACHE_KEYS, useApi } from '@/lib/api'
import { withCoordinatorRoute } from '@/lib/protected-route'
import { needsScreening } from '@/lib/screening'

function CoordinatorHome() {
  return <AppShell><Content /></AppShell>
}

function Content() {
  const stats = useApi(CACHE_KEYS.coordinatorDashboard)
  const students = useApi(CACHE_KEYS.coordinatorStudents())

  if (stats.error || students.error) {
    return <ErrorState message="Could not load your department." onRetry={() => { stats.mutate(); students.mutate() }} />
  }
  if (!stats.data || !students.data) return <ListSkeleton />

  const waiting = students.data.filter(needsScreening)

  return (
    <>
      <PageHeader title={stats.data.department_name} description="Admissions in your department." />
      <div className="space-y-6">
        {waiting.length > 0 && (
          <NextStep
            title="Applications are waiting for your screening"
            action={<Link href="/coordinator/students" className={nextStepButton}>Start screening <ArrowRight className="h-4 w-4" /></Link>}
          >
            Recommend or decline each one. An admin makes the final decision.
          </NextStep>
        )}
        <Figures items={[
          { label: 'Applicants', value: stats.data.total_applicants },
          { label: 'Documents uploaded', value: stats.data.pending_review },
          { label: 'Approved', value: stats.data.approved },
          { label: 'Enrolled', value: stats.data.enrolled },
        ]} />
        <Panel
          title="Newest applicants"
          action={<Link href="/coordinator/students?view=all" className="text-sm font-medium text-primary hover:underline">See all</Link>}
        >
          {students.data.length ? (
            <ul className="-my-2 divide-y divide-border">
              {students.data.slice(0, 6).map((s) => (
                <li key={s.id} className="flex items-center justify-between gap-4 py-3">
                  <span className="min-w-0">
                    <span className="block truncate font-medium">{s.full_name || s.email}</span>
                    <span className="block truncate text-sm text-muted-foreground">{s.email}</span>
                  </span>
                  <StatusBadge status={s.admission_status} />
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState title="No applicants yet">Students who choose your department will appear here.</EmptyState>
          )}
        </Panel>
      </div>
    </>
  )
}

export default withCoordinatorRoute(CoordinatorHome)
