'use client'

import { useCallback, useEffect, useState } from 'react'
import { Loader2 } from 'lucide-react'
import AppShell from '@/components/AppShell'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { useToast } from '@/components/ui/Toast'
import { EmptyState, ErrorState, ListSkeleton, LoadMore, PageHeader, SearchField } from '@/components/shared'
import { admin as adminApi } from '@/lib/api'
import { withAdminRoute } from '@/lib/protected-route'
import { usePaged } from '@/lib/use-paged'

function AssignDialog({ mentor, onClose, onDone }) {
  const { addToast } = useToast()
  const [search, setSearch] = useState('')
  const [term, setTerm] = useState('')
  const [everyone, setEveryone] = useState(false)
  const [picked, setPicked] = useState([])
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    const timer = setTimeout(() => setTerm(search.trim()), 300)
    return () => clearTimeout(timer)
  }, [search])
  const list = usePaged(useCallback((page) => adminApi.applications({ search: term, unassigned: !everyone, ...page }), [term, everyone]))
  const students = list.items.filter((s) => s.mentor_id !== mentor.id)

  const assign = async () => {
    setBusy(true)
    const failed = []
    // A few at a time, so a long list does not flood the server.
    for (let i = 0; i < picked.length; i += 5) {
      const batch = picked.slice(i, i + 5)
      const results = await Promise.allSettled(batch.map((id) => adminApi.assignMentor(id, mentor.id)))
      results.forEach((r, j) => { if (r.status === 'rejected') failed.push(batch[j]) })
    }
    const ok = picked.length - failed.length
    if (ok) addToast(`${ok} ${ok === 1 ? 'student' : 'students'} assigned to ${mentor.full_name}.`, 'success')
    if (failed.length) {
      addToast(`${failed.length} could not be assigned. They are still selected.`, 'error')
      setPicked(failed)
      setBusy(false)
      if (ok) onDone(false)
    } else onDone(true)
  }

  return (
    <Dialog open onOpenChange={(v) => !v && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Assign students to {mentor.full_name}</DialogTitle>
          <DialogDescription>Choose one or more students.</DialogDescription>
        </DialogHeader>
        <SearchField label="Search by name or email" value={search} onChange={setSearch} className="sm:w-full" />
        <label className="flex min-h-[40px] cursor-pointer items-center gap-3">
          <input type="checkbox" className="h-4 w-4 accent-primary" checked={everyone} onChange={(e) => setEveryone(e.target.checked)} />
          Include students who already have a mentor
        </label>
        <div className="h-[40vh] overflow-y-auto rounded-lg border border-border">
          {list.error ? <ErrorState message={list.error} onRetry={list.reload} /> : list.loading && !list.items.length ? <div className="p-3"><ListSkeleton rows={4} /></div> : !students.length ? (
            <EmptyState title={term ? 'No one matches' : 'Every student has a mentor'} />
          ) : (
            <ul className="divide-y divide-border">
              {students.map((s) => (
                <li key={s.id}>
                  <label className="flex cursor-pointer items-center gap-3 px-4 py-2.5 hover:bg-accent">
                    <input type="checkbox" className="h-4 w-4 shrink-0 accent-primary" checked={picked.includes(s.id)} onChange={(e) => setPicked(e.target.checked ? [...picked, s.id] : picked.filter((x) => x !== s.id))} />
                    <span className="min-w-0"><span className="block truncate font-medium">{s.full_name || s.email}</span><span className="block truncate text-sm text-muted-foreground">{s.email}{s.mentor_id && ' · has a mentor'}</span></span>
                  </label>
                </li>
              ))}
            </ul>
          )}
          <LoadMore list={list} />
        </div>
        <DialogFooter className="gap-2 sm:gap-0">
          <Button variant="ghost" className="h-10" disabled={!students.length} onClick={() => setPicked([...new Set([...picked, ...students.map((s) => s.id)])])}>Select all shown</Button>
          <Button className="h-10" disabled={!picked.length || busy} onClick={assign}>{busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}Assign {picked.length || ''}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function Mentors() {
  const list = usePaged(useCallback((page) => adminApi.listMentors(page), []))
  const [assigning, setAssigning] = useState(null)
  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader title="Mentors" description="Each mentor reviews the documents of the students assigned to them." />
      {list.error && <ErrorState message={list.error} onRetry={list.reload} />}
      {list.loading && !list.items.length ? <ListSkeleton /> : !list.error && (
        <div className="rounded-xl border border-border bg-card">
          {!list.items.length ? <EmptyState title="No mentors yet">Mentors appear here once they sign up or are given the role.</EmptyState> : (
            <ul className="divide-y divide-border">
              {list.items.map((m) => (
                <li key={m.id} className="flex flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3 sm:px-5">
                  <div className="min-w-0 flex-1 basis-56">
                    <p className="truncate font-medium">{m.full_name || m.email}</p>
                    <p className="truncate text-muted-foreground">{[m.email, m.department].filter(Boolean).join(' · ')}</p>
                  </div>
                  <p className="tabular-nums">{m.student_count || 0} {m.student_count === 1 ? 'student' : 'students'}</p>
                  <Button variant="outline" className="h-10" onClick={() => setAssigning(m)} aria-label={`Assign students to ${m.full_name || m.email}`}>Assign students</Button>
                </li>
              ))}
            </ul>
          )}
          <LoadMore list={list} />
        </div>
      )}
      {assigning && <AssignDialog mentor={assigning} onClose={() => setAssigning(null)} onDone={(close) => { if (close) setAssigning(null); list.reload() }} />}
    </div>
  )
}

function MentorsPage() {
  return <AppShell><Mentors /></AppShell>
}

export default withAdminRoute(MentorsPage)
