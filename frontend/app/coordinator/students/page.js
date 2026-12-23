'use client'

import { Suspense, useCallback, useState } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import { Check, X } from 'lucide-react'
import AppShell from '@/components/AppShell'
import {
  EmptyState, ErrorState, FilterTabs, ListSkeleton, LoadMore, PageHeader, SearchField, StatusBadge,
} from '@/components/shared'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { useToast } from '@/components/ui/Toast'
import { coordinator as coordinatorApi } from '@/lib/api'
import { withCoordinatorRoute } from '@/lib/protected-route'
import { needsScreening } from '@/lib/screening'
import { statusInfo } from '@/lib/status'
import { usePaged } from '@/lib/use-paged'

const VIEWS = [
  { value: 'screen', label: 'To screen' },
  { value: 'all', label: 'All' },
  ...['APPROVED', 'ENROLLED', 'REJECTED'].map((value) => ({ value, label: statusInfo(value).label })),
]

function StudentsPage() {
  return <AppShell><Suspense fallback={<ListSkeleton />}><Students /></Suspense></AppShell>
}

function Students() {
  const router = useRouter()
  const view = useSearchParams().get('view') || 'screen'
  const status = view === 'screen' || view === 'all' ? null : view
  const [search, setSearch] = useState('')
  const [busy, setBusy] = useState(null)
  const { addToast } = useToast()
  const list = usePaged(useCallback((page) => coordinatorApi.students(status, page), [status]))

  const q = search.trim().toLowerCase()
  const shown = list.items
    .filter((s) => view !== 'screen' || needsScreening(s))
    .filter((s) => !q || `${s.full_name} ${s.email}`.toLowerCase().includes(q))

  const decide = async (student, decision) => {
    setBusy(student.id)
    try {
      const res = await coordinatorApi.updateStudentStatus(student.id, decision)
      list.setItems((items) => items.map((s) => s.id === student.id
        ? { ...s, screening_status: res?.screening_status ?? decision, admission_status: res?.admission_status ?? s.admission_status }
        : s))
      addToast(`${student.full_name || student.email} ${decision === 'APPROVED' ? 'recommended' : 'not recommended'}`, 'success')
    } catch (e) {
      addToast(e.message || 'Could not save your decision', 'error')
    } finally {
      setBusy(null)
    }
  }

  return (
    <>
      <PageHeader title="Students" description="Screen new applications and follow everyone in your department. Your decision is a recommendation; an admin gives final approval." />
      <div className="mb-4 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <FilterTabs label="Show" value={view} options={VIEWS} onChange={(v) => router.replace(`/coordinator/students?view=${v}`, { scroll: false })} />
        <SearchField label="Search this list" value={search} onChange={setSearch} />
      </div>

      {list.error && <ErrorState message={list.error} onRetry={list.reload} />}
      {list.loading && !list.items.length && <ListSkeleton />}
      {!list.loading && !list.error && !shown.length && !list.more && (
        q ? <EmptyState title="No students match">Check the spelling, or clear the search.</EmptyState>
          : view === 'screen' ? <EmptyState title="Nothing to screen">New applications will appear here once students upload documents.</EmptyState>
          : <EmptyState title="No students here yet" />
      )}

      {(shown.length > 0 || list.more) && (
        <div className="overflow-hidden rounded-xl border border-border bg-card">
          <ul className="divide-y divide-border">
            {shown.map((s) => (
              <li key={s.id} className="flex flex-col gap-3 px-4 py-3 md:flex-row md:items-center md:px-5">
                <div className="min-w-0 flex-1">
                  <p className="truncate font-medium">{s.full_name || s.email}</p>
                  <p className="truncate text-sm text-muted-foreground">{s.email}</p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge status={s.admission_status} />
                  {s.screening_status && (
                    <Badge variant="outline">You {s.screening_status === 'REJECTED' ? 'did not recommend' : 'recommended'}</Badge>
                  )}
                </div>
                {needsScreening(s) && (
                  <div className="flex gap-2">
                    <Button size="sm" className="h-10 flex-1 md:h-9" disabled={busy === s.id} onClick={() => decide(s, 'APPROVED')} aria-label={`Recommend ${s.full_name || s.email}`}>
                      <Check className="mr-1.5 h-4 w-4" /> Recommend
                    </Button>
                    <Button size="sm" variant="outline" className="h-10 flex-1 md:h-9" disabled={busy === s.id} onClick={() => decide(s, 'REJECTED')} aria-label={`Do not recommend ${s.full_name || s.email}`}>
                      <X className="mr-1.5 h-4 w-4" /> Decline
                    </Button>
                  </div>
                )}
              </li>
            ))}
          </ul>
          <LoadMore list={list} />
        </div>
      )}
    </>
  )
}

export default withCoordinatorRoute(StudentsPage)
