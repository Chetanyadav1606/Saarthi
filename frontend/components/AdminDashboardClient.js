'use client'

import Link from 'next/link'
import { ArrowRight } from 'lucide-react'
import { ErrorState, Figures, ListSkeleton, NextStep, PageHeader, Panel, nextStepButton } from '@/components/shared'
import { CACHE_KEYS, useApi } from '@/lib/api'

const STAGES = [
  ['applied', 'Applied or further', 'APPLIED'],
  ['documents_uploaded', 'Documents uploaded', 'DOCUMENTS_UPLOADED'],
  ['verified', 'Documents verified', 'DOCUMENTS_VERIFIED'],
  ['approved', 'Approved', 'APPROVED'],
  ['enrolled', 'Enrolled', 'ENROLLED'],
]

function Bar({ label, count, max, href }) {
  const row = (
    <>
      <span className="flex justify-between gap-4 text-sm">
        <span className="truncate">{label}</span>
        <span className="font-semibold tabular-nums">{count}</span>
      </span>
      <span className="mt-1.5 block h-2 overflow-hidden rounded-full bg-muted">
        <span className="block h-full rounded-full bg-primary" style={{ width: `${max ? (count / max) * 100 : 0}%` }} />
      </span>
    </>
  )
  return href
    ? <Link href={href} className="-mx-2 block rounded-lg px-2 py-2 hover:bg-accent/60">{row}</Link>
    : <div className="py-2">{row}</div>
}

export default function AdminDashboardClient() {
  const stats = useApi(CACHE_KEYS.adminDashboard)
  const analytics = useApi('/admin/analytics')
  const queue = useApi(CACHE_KEYS.verificationQueueCount)

  const retry = () => { stats.mutate(); analytics.mutate(); queue.mutate() }
  if (stats.error || analytics.error) return <ErrorState message="Could not load the admissions overview." onRetry={retry} />
  if (!stats.data || !analytics.data) return <ListSkeleton />

  const { users, tickets, admissions } = stats.data
  const funnel = analytics.data.funnel
  const departments = analytics.data.departments
  const waiting = queue.data?.count || 0
  const maxStage = Math.max(...STAGES.map(([key]) => funnel[key]?.count || 0))
  const maxDept = Math.max(0, ...departments.map((d) => d.count))

  return (
    <>
      <PageHeader title="Admissions overview" />
      <div className="space-y-6">
        {waiting > 0 && (
          <NextStep
            title={`${waiting} ${waiting === 1 ? 'student is' : 'students are'} waiting for document review`}
            action={<Link href="/admin/documents" className={nextStepButton}>Review documents <ArrowRight className="h-4 w-4" /></Link>}
          >
            Nobody can be enrolled until an admin has verified their required documents.
          </NextStep>
        )}

        <Figures items={[
          { label: 'Students', value: users.students },
          { label: 'Enrolled', value: admissions.enrolled },
          { label: 'Mentors', value: users.mentors },
          { label: 'Open tickets', value: tickets.open },
        ]} />

        <div className="grid items-start gap-6 lg:grid-cols-2">
          <Panel title="Where students are">
            {STAGES.map(([key, label, status]) => (
              <Bar key={key} label={label} count={funnel[key]?.count || 0} max={maxStage} href={`/admin/applications?status=${status}`} />
            ))}
          </Panel>
          <Panel title="Applications by branch">
            {departments.length
              ? departments.map((d) => <Bar key={d.dept} label={d.dept} count={d.count} max={maxDept} />)
              : <p className="text-muted-foreground">No applications yet.</p>}
          </Panel>
        </div>
      </div>
    </>
  )
}
