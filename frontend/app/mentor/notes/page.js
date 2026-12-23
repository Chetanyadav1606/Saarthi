'use client'

import { useCallback, useState } from 'react'
import { Loader2 } from 'lucide-react'
import AppShell from '@/components/AppShell'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Textarea } from '@/components/ui/textarea'
import { EmptyState, ErrorState, ListSkeleton, LoadMore, PageHeader, SearchField } from '@/components/shared'
import { CACHE_KEYS, mentor as mentorApi, useApi } from '@/lib/api'
import { withMentorRoute } from '@/lib/protected-route'
import { formatDateTime } from '@/lib/time'
import { usePaged } from '@/lib/use-paged'

function AddNote({ onClose, onSaved }) {
  const { data: students, error: loadError } = useApi(CACHE_KEYS.mentorStudents)
  const [student, setStudent] = useState('')
  const [text, setText] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const save = async (e) => {
    e.preventDefault()
    if (!student || !text.trim()) return setError('Choose a student and write the note.')
    setBusy(true)
    try {
      await mentorApi.addNote(student, text.trim())
      onSaved()
    } catch (err) {
      setError(err.message || 'The note was not saved.')
      setBusy(false)
    }
  }
  return (
    <Dialog open onOpenChange={(v) => !v && onClose()}>
      <DialogContent>
        <DialogHeader><DialogTitle>Add a note</DialogTitle><DialogDescription>Only you can see it.</DialogDescription></DialogHeader>
        <form onSubmit={save} className="space-y-4">
          <div className="space-y-1.5">
            <label htmlFor="note-student" className="font-medium">Student</label>
            <select id="note-student" className="h-11 w-full rounded-lg border border-input bg-background px-3 text-base sm:text-sm" value={student} onChange={(e) => setStudent(e.target.value)}>
              <option value="">{students ? 'Choose a student' : loadError ? 'Students could not be loaded' : 'Loading students'}</option>
              {students?.map((s) => <option key={s.id} value={s.id}>{s.full_name || s.email}</option>)}
            </select>
          </div>
          <div className="space-y-1.5">
            <label htmlFor="note-text" className="font-medium">Note</label>
            <Textarea id="note-text" rows={4} className="text-base sm:text-sm" value={text} onChange={(e) => setText(e.target.value)} />
          </div>
          {error && <p role="alert" className="text-destructive">{error}</p>}
          <DialogFooter>
            <Button type="button" variant="outline" className="h-10" onClick={onClose}>Cancel</Button>
            <Button type="submit" className="h-10" disabled={busy}>{busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}Save note</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function Notes() {
  const list = usePaged(useCallback((page) => mentorApi.notes(page), []))
  const [search, setSearch] = useState('')
  const [adding, setAdding] = useState(false)
  const q = search.trim().toLowerCase()
  const shown = list.items.filter((n) => !q || `${n.student_name} ${n.content}`.toLowerCase().includes(q))
  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader title="Notes" description="Your private notes about your students."><Button className="h-10" onClick={() => setAdding(true)}>Add note</Button></PageHeader>
      {list.items.length > 0 && <div className="mb-4"><SearchField label="Search these notes" value={search} onChange={setSearch} /></div>}
      {list.error && <ErrorState message={list.error} onRetry={list.reload} />}
      {list.loading && !list.items.length ? <ListSkeleton /> : !list.error && (
        <div className="rounded-xl border border-border bg-card">
          {!shown.length ? <EmptyState title={q ? 'No notes match' : 'No notes yet'}>{!q && 'Write down what you agreed with a student so you remember next time.'}</EmptyState> : (
            <ul className="divide-y divide-border">
              {shown.map((n) => (
                <li key={n.id} className="px-4 py-4 sm:px-5">
                  <div className="flex flex-wrap justify-between gap-x-4">
                    <p className="font-semibold">{n.student_name}</p>
                    <p className="text-sm text-muted-foreground">{formatDateTime(n.created_at)}</p>
                  </div>
                  <p className="mt-1 max-w-[75ch] whitespace-pre-line break-words">{n.content}</p>
                </li>
              ))}
            </ul>
          )}
          <LoadMore list={list} />
        </div>
      )}
      {adding && <AddNote onClose={() => setAdding(false)} onSaved={() => { setAdding(false); list.reload() }} />}
    </div>
  )
}

function NotesPage() {
  return <AppShell><Notes /></AppShell>
}

export default withMentorRoute(NotesPage)
