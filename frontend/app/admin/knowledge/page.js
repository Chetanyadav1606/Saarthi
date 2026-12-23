'use client'

import { useCallback, useState } from 'react'
import { Loader2 } from 'lucide-react'
import AppShell from '@/components/AppShell'
import ConfirmDialog from '@/components/ConfirmDialog'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { useToast } from '@/components/ui/Toast'
import { EmptyState, ErrorState, FilterTabs, ListSkeleton, LoadMore, PageHeader, SearchField } from '@/components/shared'
import { knowledge as knowledgeApi } from '@/lib/api'
import { withAdminRoute } from '@/lib/protected-route'
import { usePaged } from '@/lib/use-paged'

const CATEGORIES = [
  ['admission', 'Admission'], ['fee', 'Fees'], ['hostel', 'Hostel'], ['academic', 'Academic'], ['lms', 'Online learning'],
  ['exam', 'Exams'], ['placement', 'Placements'], ['document', 'Documents'], ['general', 'General'],
].map(([value, label]) => ({ value, label }))
const label = (value) => CATEGORIES.find((c) => c.value === value)?.label || value

function EntryForm({ entry, onClose, onSaved }) {
  const [form, setForm] = useState({ question: entry.question || '', answer: entry.answer || '', category: entry.category || 'admission' })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value })
  const save = async (e) => {
    e.preventDefault()
    if (!form.question.trim() || !form.answer.trim()) return setError('Enter both a question and an answer.')
    setBusy(true)
    try {
      onSaved(entry.id ? await knowledgeApi.update(entry.id, form) : await knowledgeApi.create(form))
    } catch (err) {
      setError(err.message || 'The answer was not saved.')
      setBusy(false)
    }
  }
  return (
    <Dialog open onOpenChange={(v) => !v && onClose()}>
      <DialogContent>
        <DialogHeader><DialogTitle>{entry.id ? 'Edit answer' : 'Add an answer'}</DialogTitle><DialogDescription>Ask Saarthi uses this when students ask something similar.</DialogDescription></DialogHeader>
        <form onSubmit={save} className="space-y-4">
          <div className="space-y-1.5"><label htmlFor="kb-q" className="font-medium">Question</label><Input id="kb-q" className="h-11 text-base sm:text-sm" value={form.question} onChange={set('question')} /></div>
          <div className="space-y-1.5"><label htmlFor="kb-a" className="font-medium">Answer</label><Textarea id="kb-a" rows={6} className="text-base sm:text-sm" value={form.answer} onChange={set('answer')} /></div>
          <div className="space-y-1.5">
            <label htmlFor="kb-c" className="font-medium">Topic</label>
            <select id="kb-c" className="h-11 w-full rounded-lg border border-input bg-background px-3 text-base sm:text-sm" value={form.category} onChange={set('category')}>
              {CATEGORIES.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
            </select>
          </div>
          {error && <p role="alert" className="text-destructive">{error}</p>}
          <DialogFooter>
            <Button type="button" variant="outline" className="h-10" onClick={onClose}>Cancel</Button>
            <Button type="submit" className="h-10" disabled={busy}>{busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}Save</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function Knowledge() {
  const { addToast } = useToast()
  const [category, setCategory] = useState('')
  const [search, setSearch] = useState('')
  const [editing, setEditing] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const [busy, setBusy] = useState(null)
  const list = usePaged(useCallback((page) => knowledgeApi.list(category, page), [category]))
  const q = search.trim().toLowerCase()
  const shown = list.items.filter((e) => !q || `${e.question} ${e.answer}`.toLowerCase().includes(q))

  const run = async (key, work) => {
    setBusy(key)
    try {
      await work()
    } catch (e) {
      addToast(`That did not work. ${e.message || ''}`, 'error')
    } finally {
      setBusy(null)
    }
  }

  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader title="Knowledge base" description="The answers Ask Saarthi gives to students.">
        <Button variant="outline" className="h-10" disabled={busy === 'defaults'} onClick={() => run('defaults', async () => {
          const res = await knowledgeApi.ingestDefaults()
          addToast(res.new_entries ? `${res.new_entries} standard answers added.` : 'The standard answers are already here.', 'success')
          list.reload()
        })}>{busy === 'defaults' && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}Add standard answers</Button>
        <Button className="h-10" onClick={() => setEditing({})}>Add answer</Button>
      </PageHeader>
      <div className="mb-4 space-y-3">
        <FilterTabs label="Topic" value={category} onChange={setCategory} options={[{ value: '', label: 'All topics' }, ...CATEGORIES]} />
        <SearchField label="Search the answers shown" value={search} onChange={setSearch} />
      </div>
      {list.error && <ErrorState message={list.error} onRetry={list.reload} />}
      {list.loading && !list.items.length ? <ListSkeleton /> : !list.error && (
        <div className="rounded-xl border border-border bg-card">
          {!shown.length ? <EmptyState title={q || category ? 'No answers match' : 'No answers yet'}>{!q && !category && 'Add the standard answers to get started.'}</EmptyState> : (
            <ul className="divide-y divide-border">
              {shown.map((e) => (
                <li key={e.id} className="px-4 py-4 sm:px-5">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="min-w-0 break-words font-semibold">{e.question}</h2>
                    <Badge variant="secondary">{label(e.category)}</Badge>
                    {!e.is_active && <Badge variant="warning">Not in use</Badge>}
                  </div>
                  <p className="mt-1 max-w-[75ch] whitespace-pre-line break-words text-muted-foreground">{e.answer}</p>
                  <div className="-ml-3 mt-1 flex flex-wrap">
                    <Button variant="ghost" className="h-10" onClick={() => setEditing(e)}>Edit</Button>
                    <Button variant="ghost" className="h-10" disabled={busy === e.id} onClick={() => run(e.id, async () => {
                      const saved = await knowledgeApi.toggle(e.id)
                      list.setItems((items) => items.map((x) => (x.id === e.id ? saved : x)))
                    })}>{e.is_active ? 'Stop using' : 'Use again'}</Button>
                    <Button variant="ghost" className="h-10 text-destructive hover:text-destructive" onClick={() => setDeleting(e)}>Delete</Button>
                  </div>
                </li>
              ))}
            </ul>
          )}
          <LoadMore list={list} />
        </div>
      )}
      {editing && <EntryForm entry={editing} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); addToast('Answer saved.', 'success'); list.reload() }} />}
      <ConfirmDialog
        open={!!deleting}
        onOpenChange={(v) => !v && setDeleting(null)}
        title="Delete this answer?"
        message={deleting?.question}
        confirmLabel="Delete"
        loading={busy === 'delete'}
        onConfirm={() => run('delete', async () => {
          await knowledgeApi.remove(deleting.id)
          list.setItems((items) => items.filter((x) => x.id !== deleting.id))
          setDeleting(null)
          addToast('Answer deleted.', 'success')
        })}
      />
    </div>
  )
}

function KnowledgePage() {
  return <AppShell><Knowledge /></AppShell>
}

export default withAdminRoute(KnowledgePage)
