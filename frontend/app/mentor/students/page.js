'use client'

import { Suspense, useState } from 'react'
import Link from 'next/link'
import { useRouter, useSearchParams } from 'next/navigation'
import { ChevronRight } from 'lucide-react'
import AppShell from '@/components/AppShell'
import ConfirmDialog from '@/components/ConfirmDialog'
import MessageUserDialog from '@/components/MessageUserDialog'
import { Button } from '@/components/ui/button'
import { useToast } from '@/components/ui/Toast'
import { EmptyState, ErrorState, FilterTabs, ListSkeleton, PageHeader, SearchField, StatusBadge } from '@/components/shared'
import { CACHE_KEYS, mentor as mentorApi, useApi } from '@/lib/api'
import { withMentorRoute } from '@/lib/protected-route'
import { ADMISSION_STATUSES, statusInfo } from '@/lib/status'

function Students() {
  const router = useRouter()
  const status = useSearchParams().get('status') || 'all'
  const { addToast } = useToast()
  const { data, error, mutate } = useApi(CACHE_KEYS.mentorStudents)
  const [search, setSearch] = useState('')
  const [broadcast, setBroadcast] = useState(false)
  const [removing, setRemoving] = useState(null)
  const [busy, setBusy] = useState(false)

  const all = data || []
  const key = (s) => String(s.admission_status).toUpperCase()
  const q = search.trim().toLowerCase()
  const shown = all.filter((s) => (status === 'all' || key(s) === status) && (!q || `${s.full_name} ${s.email}`.toLowerCase().includes(q)))

  const remove = async () => {
    setBusy(true)
    try {
      await mentorApi.removeStudent(removing.id)
      addToast(`${removing.full_name || removing.email} is no longer on your list.`, 'success')
      setRemoving(null)
      await mutate()
    } catch (e) {
      addToast(`The student was not removed. ${e.message || ''}`, 'error')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader title="My students" description="Open a student to check documents, see their form and write notes.">
        <Button variant="outline" className="h-10" disabled={!all.length} onClick={() => setBroadcast(true)}>Message everyone</Button>
      </PageHeader>
      <div className="mb-4 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <FilterTabs label="Show" value={status} onChange={(v) => router.replace(`/mentor/students?status=${v}`, { scroll: false })} options={[
          { value: 'all', label: 'All', count: data ? all.length : undefined },
          ...ADMISSION_STATUSES.filter((s) => s === status || all.some((x) => key(x) === s)).map((s) => ({ value: s, label: statusInfo(s).label, count: all.filter((x) => key(x) === s).length })),
        ]} />
        <SearchField label="Search by name or email" value={search} onChange={setSearch} />
      </div>
      {error ? <ErrorState message="Your students could not be loaded." onRetry={() => mutate()} /> : !data ? <ListSkeleton /> : (
        <div className="overflow-hidden rounded-xl border border-border bg-card">
          {!shown.length ? (
            all.length ? <EmptyState title="No students match">Change the filter or clear the search.</EmptyState>
              : <EmptyState title="No students yet">An admin assigns students to you. They will appear here.</EmptyState>
          ) : (
            <ul className="divide-y divide-border">
              {shown.map((s) => (
                <li key={s.id} className="flex items-center gap-2 pr-3">
                  <Link href={`/mentor/students/${s.id}`} className="group flex min-w-0 flex-1 flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 hover:bg-accent sm:px-5">
                    <span className="min-w-0 flex-1 basis-48">
                      <span className="block truncate font-medium">{s.full_name || s.email}</span>
                      <span className="block truncate text-muted-foreground">{s.email}</span>
                    </span>
                    <StatusBadge status={s.admission_status} />
                    <ChevronRight className="hidden h-4 w-4 text-muted-foreground sm:block" />
                  </Link>
                  <Button variant="ghost" className="h-10 text-muted-foreground" onClick={() => setRemoving(s)} aria-label={`Remove ${s.full_name || s.email} from my list`}>Remove</Button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
      <ConfirmDialog
        open={!!removing}
        onOpenChange={(v) => !v && setRemoving(null)}
        title={`Remove ${removing?.full_name || 'this student'} from your list?`}
        message="Their account and documents stay as they are, but you will no longer see them. Only an admin can assign them to you again."
        confirmLabel="Remove"
        loading={busy}
        onConfirm={remove}
      />
      <MessageUserDialog everyone open={broadcast} onOpenChange={setBroadcast} />
    </div>
  )
}

function StudentsPage() {
  return <AppShell><Suspense fallback={<ListSkeleton />}><Students /></Suspense></AppShell>
}

export default withMentorRoute(StudentsPage)
