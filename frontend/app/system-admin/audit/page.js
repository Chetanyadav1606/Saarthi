'use client'

import { useCallback, useState } from 'react'
import AppShell from '@/components/AppShell'
import { Badge } from '@/components/ui/badge'
import { EmptyState, ErrorState, ListSkeleton, LoadMore, PageHeader, SearchField } from '@/components/shared'
import { sysadmin as sysadminApi } from '@/lib/api'
import { withSystemAdminRoute } from '@/lib/protected-route'
import { humanize } from '@/lib/status'
import { formatDateTime } from '@/lib/time'
import { usePaged } from '@/lib/use-paged'

/** "document.verified" becomes "Document verified". */
const action = (value) => humanize(String(value || '').replace(/\./g, ' '))

function details(value) {
  if (!value) return []
  try {
    const parsed = typeof value === 'string' ? JSON.parse(value) : value
    if (parsed && typeof parsed === 'object') return Object.entries(parsed).map(([k, v]) => [humanize(k), typeof v === 'object' ? JSON.stringify(v) : String(v)])
  } catch { /* plain text */ }
  return [['Details', String(value)]]
}

function Audit() {
  const [search, setSearch] = useState('')
  const list = usePaged(useCallback((page) => sysadminApi.audit(page).then((r) => r?.logs || []), []))
  const q = search.trim().toLowerCase()
  const shown = list.items.filter((l) => !q || `${l.user} ${action(l.action)} ${l.details}`.toLowerCase().includes(q))
  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader title="Audit log" description="Who did what, newest first. Entries cannot be edited." />
      {list.items.length > 0 && <div className="mb-4"><SearchField label="Search the entries shown" value={search} onChange={setSearch} /></div>}
      {list.error && <ErrorState message={list.error} onRetry={list.reload} />}
      {list.loading && !list.items.length ? <ListSkeleton /> : !list.error && (
        <div className="rounded-xl border border-border bg-card">
          {!shown.length ? <EmptyState title={q ? 'No entries match' : 'Nothing recorded yet'}>{q && list.more && 'Only the entries loaded so far are searched. Clear the search to load more.'}</EmptyState> : (
            <ul className="divide-y divide-border">
              {shown.map((l) => (
                <li key={l.id} className="px-4 py-3 sm:px-5">
                  <div className="flex flex-wrap items-baseline justify-between gap-x-4">
                    <p className="font-medium">{action(l.action)}{l.status === 'error' && <Badge variant="destructive" className="ml-2">Failed</Badge>}</p>
                    <time dateTime={l.time} className="text-sm text-muted-foreground">{formatDateTime(l.time)}</time>
                  </div>
                  <p className="break-all text-muted-foreground">{l.user || 'System'}</p>
                  {(l.details || l.resource_id) && (
                    <details className="mt-1">
                      <summary className="cursor-pointer py-1 font-medium text-primary">Details</summary>
                      <dl className="mt-1 space-y-1 rounded-lg bg-muted/60 p-3 text-sm">
                        {[...details(l.details), ...(l.resource_id ? [['Record', l.resource_id]] : [])].map(([k, v]) => (
                          <div key={k} className="flex flex-wrap gap-x-2"><dt className="text-muted-foreground">{k}</dt><dd className="min-w-0 break-all">{v}</dd></div>
                        ))}
                      </dl>
                    </details>
                  )}
                </li>
              ))}
            </ul>
          )}
          <LoadMore list={list} />
        </div>
      )}
    </div>
  )
}

function AuditPage() {
  return <AppShell><Audit /></AppShell>
}

export default withSystemAdminRoute(AuditPage)
