'use client'

import { Suspense, useCallback, useEffect, useMemo, useState } from 'react'
import Link from 'next/link'
import { useRouter, useSearchParams } from 'next/navigation'
import { ChevronRight, Download, Loader2 } from 'lucide-react'
import AppShell from '@/components/AppShell'
import {
  EmptyState, ErrorState, FilterTabs, ListSkeleton, LoadMore, PageHeader, SearchField, StatusBadge,
} from '@/components/shared'
import { Button } from '@/components/ui/button'
import { useToast } from '@/components/ui/Toast'
import { admin as adminApi, useApi } from '@/lib/api'
import { withAdminRoute } from '@/lib/protected-route'
import { ADMISSION_STATUSES, statusInfo } from '@/lib/status'
import { usePaged } from '@/lib/use-paged'

const FILTERS = [
  { value: '', label: 'All' },
  ...ADMISSION_STATUSES.map((value) => ({ value, label: statusInfo(value).label })),
]

function StudentsPage() {
  return <AppShell><Suspense fallback={<ListSkeleton />}><Students /></Suspense></AppShell>
}

function Students() {
  const router = useRouter()
  const params = useSearchParams()
  const status = (params.get('status') || '').toUpperCase()
  const [text, setText] = useState('')
  const [search, setSearch] = useState('')
  const [exporting, setExporting] = useState(false)
  const { addToast } = useToast()
  const { data: mentors } = useApi('/admin/mentors')

  useEffect(() => {
    const timer = setTimeout(() => setSearch(text.trim()), 300)
    return () => clearTimeout(timer)
  }, [text])

  const list = usePaged(useCallback(
    (page) => adminApi.applications({ status, search, ...page }),
    [status, search]
  ))
  const mentorName = useMemo(
    () => Object.fromEntries((mentors || []).map((m) => [m.id, m.full_name || m.email])),
    [mentors]
  )

  const exportCsv = async () => {
    setExporting(true)
    try {
      const url = URL.createObjectURL(await adminApi.exportBlob())
      const a = document.createElement('a')
      a.href = url
      a.download = 'saarthi_students_export.csv'
      a.click()
      URL.revokeObjectURL(url)
    } catch (e) {
      addToast(e.message || 'Could not export students', 'error')
    } finally {
      setExporting(false)
    }
  }

  return (
    <>
      <PageHeader title="Students" description="Every applicant, from first sign-up to enrolment. Open a student to review documents, set fees and decide.">
        <Button variant="outline" onClick={exportCsv} disabled={exporting}>
          {exporting ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Download className="mr-2 h-4 w-4" />} Export CSV
        </Button>
      </PageHeader>

      <div className="mb-4 flex flex-col gap-3">
        <SearchField label="Search by name or email" value={text} onChange={setText} />
        <FilterTabs
          label="Filter by status"
          value={status}
          options={FILTERS}
          onChange={(v) => router.replace(v ? `/admin/applications?status=${v}` : '/admin/applications', { scroll: false })}
        />
      </div>

      {list.error && <ErrorState message={list.error} onRetry={list.reload} />}
      {list.loading && !list.items.length && <ListSkeleton />}
      {!list.loading && !list.error && !list.items.length && (
        <EmptyState title="No students found">Try another status, or clear the search.</EmptyState>
      )}

      {list.items.length > 0 && (
        <div className="overflow-hidden rounded-xl border border-border bg-card">
          <ul className="divide-y divide-border">
            {list.items.map((s) => (
              <li key={s.id}>
                <Link
                  href={`/admin/applications/${s.id}`}
                  className="grid grid-cols-[1fr_auto] items-center gap-x-4 gap-y-1 px-4 py-3 hover:bg-accent/50 focus-visible:ring-inset focus-visible:ring-offset-0 md:grid-cols-[minmax(0,2fr)_minmax(0,1.5fr)_minmax(0,1.2fr)_170px_20px] md:px-5"
                >
                  <span className="min-w-0">
                    <span className="block truncate font-medium">{s.full_name || 'Unnamed student'}</span>
                    <span className="block truncate text-sm text-muted-foreground">{s.email}</span>
                  </span>
                  <span className="hidden min-w-0 text-sm md:block">
                    <span className="block truncate">{s.program_choice || 'No branch chosen'}</span>
                    <span className="block text-muted-foreground">Form {s.pipeline_percent}% complete</span>
                  </span>
                  <span className="hidden min-w-0 text-sm md:block">
                    <span className="block truncate">{s.mentor_id ? mentorName[s.mentor_id] || 'Mentor assigned' : 'No mentor'}</span>
                    <span className="block text-muted-foreground">{s.document_count} {s.document_count === 1 ? 'document' : 'documents'}</span>
                  </span>
                  <span><StatusBadge status={s.admission_status} /></span>
                  <ChevronRight aria-hidden="true" className="hidden h-4 w-4 text-muted-foreground md:block" />
                </Link>
              </li>
            ))}
          </ul>
          <LoadMore list={list} />
        </div>
      )}
    </>
  )
}

export default withAdminRoute(StudentsPage)
