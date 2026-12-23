'use client'

import Link from 'next/link'
import { ChevronRight } from 'lucide-react'
import AppShell from '@/components/AppShell'
import { EmptyState, ErrorState, Figures, ListSkeleton, NextStep, PageHeader, Panel, StatusBadge, nextStepButton } from '@/components/shared'
import { CACHE_KEYS, useApi } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { withMentorRoute } from '@/lib/protected-route'

/** Students whose documents are in and wait for a check come first. */
const ORDER = ['DOCUMENTS_UPLOADED', 'APPLIED', 'NOT_APPLIED', 'DOCUMENTS_VERIFIED', 'APPROVED', 'ENROLLED', 'REJECTED']
const rank = (s) => ORDER.indexOf(String(s.admission_status).toUpperCase())

function Home() {
  const { user } = useAuth()
  const stats = useApi(CACHE_KEYS.mentorStats)
  const students = useApi(CACHE_KEYS.mentorStudents)
  const retry = () => { stats.mutate(); students.mutate() }

  if (stats.error || students.error) return <ErrorState message="Your overview could not be loaded." onRetry={retry} />
  if (!stats.data || !students.data) return <ListSkeleton />

  const waiting = students.data.filter((s) => rank(s) === 0)
  const first = [...students.data].sort((a, b) => rank(a) - rank(b)).slice(0, 6)

  return (
    <>
      <PageHeader title={`Hello, ${user?.full_name?.split(' ')[0] || 'there'}`} description="How your students are getting on." />
      <div className="space-y-6">
        {waiting.length > 0 && (
          <NextStep
            title={`${waiting.length} ${waiting.length === 1 ? 'student has' : 'students have'} documents to check`}
            action={<Link href="/mentor/students?status=DOCUMENTS_UPLOADED" className={nextStepButton}>Check documents</Link>}
          >
            Recommend the good ones and tell students what to fix. An admin gives the final check.
          </NextStep>
        )}
        <Figures items={[
          { label: 'Students', value: stats.data.total_students },
          { label: 'Enrolled', value: stats.data.enrolled },
          { label: 'Under 30% of tasks done', value: stats.data.at_risk },
          { label: 'Average task progress', value: `${stats.data.avg_progress}%` },
        ]} />
        <Panel title="Your students" action={<Link href="/mentor/students" className="font-medium text-primary underline-offset-4 hover:underline">See all</Link>}>
          {!first.length ? <EmptyState title="No students yet">An admin assigns students to you. They will appear here.</EmptyState> : (
            <ul className="-mx-5 -my-2 divide-y divide-border">
              {first.map((s) => (
                <li key={s.id}>
                  <Link href={`/mentor/students/${s.id}`} className="flex items-center gap-4 px-5 py-3 hover:bg-accent">
                    <span className="min-w-0 flex-1 truncate font-medium">{s.full_name || s.email}</span>
                    <StatusBadge status={s.admission_status} />
                    <ChevronRight className="h-4 w-4 text-muted-foreground" />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Panel>
      </div>
    </>
  )
}

function MentorHome() {
  return <AppShell><Home /></AppShell>
}

export default withMentorRoute(MentorHome)
