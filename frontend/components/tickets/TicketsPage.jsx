'use client'

import { useCallback, useState } from 'react'
import { Loader2, Plus } from 'lucide-react'
import ConfirmDialog from '@/components/ConfirmDialog'
import MessageUserDialog from '@/components/MessageUserDialog'
import TicketActionsMenu from '@/components/TicketActionsMenu'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { useToast } from '@/components/ui/Toast'
import { EmptyState, ErrorState, FilterTabs, ListSkeleton, LoadMore, PageHeader, StatusBadge } from '@/components/shared'
import { admin as adminApi, tickets as ticketsApi } from '@/lib/api'
import { statusInfo } from '@/lib/status'
import { formatRelativeTime } from '@/lib/time'
import { usePaged } from '@/lib/use-paged'

const COPY = {
  student: { title: 'Support tickets', description: 'Ask the college for help and follow the reply.', empty: 'Nothing here. Raise a ticket when you need help.' },
  admin: { title: 'Tickets', description: 'Every support request from students.', empty: 'No student needs help right now.' },
  mentor: { title: 'Tickets', description: 'Support requests assigned to you.', empty: 'Tickets appear here when they are assigned to you.' },
}
const FETCH = { student: ticketsApi.myTickets, admin: ticketsApi.listAll, mentor: ticketsApi.myAssigned }
const FILTERS = [
  { value: 'open', label: 'Open' },
  { value: 'done', label: 'Resolved' },
  { value: 'all', label: 'All' },
]
const isDone = (t) => ['RESOLVED', 'CLOSED'].includes(statusInfo(t.status).key)

/** Raise a ticket, or edit one when `ticket` has an id. */
function TicketForm({ ticket, onClose, onSaved }) {
  const { addToast } = useToast()
  const [form, setForm] = useState({
    subject: ticket.subject || '',
    description: ticket.description || '',
    priority: ticket.priority || 'medium',
    department: ticket.department || '',
  })
  const [tried, setTried] = useState(false)
  const [saving, setSaving] = useState(false)
  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }))
  const problem = (key, text) => tried && !form[key].trim() && <p id={`ticket-${key}-error`} className="text-sm text-destructive">{text}</p>

  const save = async (e) => {
    e.preventDefault()
    setTried(true)
    if (!form.subject.trim() || !form.description.trim()) return
    setSaving(true)
    const body = { ...form, subject: form.subject.trim(), description: form.description.trim(), department: form.department.trim() || null }
    try {
      if (ticket.id) await ticketsApi.update(ticket.id, body)
      else await ticketsApi.create(body)
      addToast(ticket.id ? 'Ticket updated.' : 'Ticket sent. We will notify you when there is a reply.', 'success')
      onSaved()
    } catch (err) {
      addToast(`The ticket was not saved. ${err.message || ''}`, 'error')
      setSaving(false)
    }
  }

  return (
    <Dialog open onOpenChange={(v) => !v && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{ticket.id ? 'Edit ticket' : 'Raise a ticket'}</DialogTitle>
          <DialogDescription>Tell us what you need help with.</DialogDescription>
        </DialogHeader>
        <form onSubmit={save} noValidate className="space-y-4">
          <div className="space-y-1.5">
            <label htmlFor="ticket-subject" className="font-medium">Subject</label>
            <Input id="ticket-subject" className="h-11 text-base sm:text-sm" maxLength={255} value={form.subject} onChange={set('subject')} aria-describedby="ticket-subject-error" />
            {problem('subject', 'Enter a subject.')}
          </div>
          <div className="space-y-1.5">
            <label htmlFor="ticket-description" className="font-medium">Details</label>
            <Textarea id="ticket-description" rows={5} className="text-base sm:text-sm" value={form.description} onChange={set('description')} aria-describedby="ticket-description-error" />
            {problem('description', 'Describe what you need help with.')}
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label htmlFor="ticket-priority" className="font-medium">Priority</label>
              <select id="ticket-priority" className="h-11 w-full rounded-lg border border-input bg-background px-3 text-base sm:text-sm" value={form.priority} onChange={set('priority')}>
                {['low', 'medium', 'high', 'urgent'].map((p) => <option key={p} value={p}>{statusInfo(p).label}</option>)}
              </select>
            </div>
            <div className="space-y-1.5">
              <label htmlFor="ticket-department" className="font-medium">Department <span className="font-normal text-muted-foreground">(optional)</span></label>
              <Input id="ticket-department" className="h-11 text-base sm:text-sm" maxLength={100} value={form.department} onChange={set('department')} />
            </div>
          </div>
          <DialogFooter>
            <Button type="button" variant="outline" className="h-10" onClick={onClose}>Cancel</Button>
            <Button type="submit" className="h-10" disabled={saving}>
              {saving && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}{ticket.id ? 'Save changes' : 'Send ticket'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

/** One tickets screen for the student, admin and mentor roles. */
export default function TicketsPage({ role }) {
  const { addToast } = useToast()
  const list = usePaged(useCallback((page) => FETCH[role](page), [role]))
  const [filter, setFilter] = useState('open')
  const [editing, setEditing] = useState(null)
  const [recipient, setRecipient] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const [busy, setBusy] = useState(false)
  const copy = COPY[role]

  const shown = list.items.filter((t) => filter === 'all' || isDone(t) === (filter === 'done'))

  const setStatus = async (ticket, status) => {
    try {
      const updated = await ticketsApi.update(ticket.id, { status })
      list.setItems((items) => items.map((t) => (t.id === ticket.id ? { ...t, ...updated } : t)))
      addToast(status === 'resolved' ? 'Ticket resolved. The student has been told.' : 'Ticket marked as in progress.', 'success')
    } catch (e) {
      addToast(`The ticket was not updated. ${e.message || ''}`, 'error')
    }
  }

  const remove = async () => {
    setBusy(true)
    try {
      await ticketsApi.remove(deleting.id)
      list.setItems((items) => items.filter((t) => t.id !== deleting.id))
      setDeleting(null)
      addToast('Ticket deleted.', 'success')
    } catch (e) {
      addToast(`The ticket was not deleted. ${e.message || ''}`, 'error')
    } finally {
      setBusy(false)
    }
  }

  const assignAll = async () => {
    setBusy(true)
    try {
      const res = await adminApi.autoAllotTickets()
      const who = Object.values(res.assigned || {}).map((m) => `${m.mentor_name} (${m.count})`).join(', ')
      addToast(res.total_assigned ? `${res.total_assigned} assigned: ${who}` : res.message || 'Every ticket already has a mentor.', res.total_assigned ? 'success' : 'info', 6000)
      list.reload()
    } catch (e) {
      addToast(`Tickets were not assigned. ${e.message || ''}`, 'error')
    } finally {
      setBusy(false)
    }
  }

  const actionsFor = (t) => {
    const done = isDone(t)
    const mentor = t.assigned_to && { label: 'Message mentor', onClick: () => setRecipient({ id: t.assigned_to, name: t.assigned_mentor_name || 'the mentor' }) }
    const student = { label: 'Message student', onClick: () => setRecipient({ id: t.user_id, name: t.student_name || 'the student' }) }
    if (role === 'student') {
      return [
        !done && { label: 'Edit', onClick: () => setEditing(t) },
        mentor,
        !done && { label: 'Delete', danger: true, onClick: () => setDeleting(t) },
      ].filter(Boolean)
    }
    return [
      !done && { label: 'Mark as resolved', onClick: () => setStatus(t, 'resolved') },
      !done && role === 'mentor' && statusInfo(t.status).key !== 'IN_PROGRESS' && { label: 'Mark as in progress', onClick: () => setStatus(t, 'in_progress') },
      done && role === 'mentor' && { label: 'Reopen', onClick: () => setStatus(t, 'in_progress') },
      student,
      role === 'admin' && mentor,
      role === 'admin' && { label: 'Delete', danger: true, onClick: () => setDeleting(t) },
    ].filter(Boolean)
  }

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader title={copy.title} description={copy.description}>
        {role === 'student' && <Button className="h-10" onClick={() => setEditing({})}><Plus className="mr-2 h-4 w-4" /> Raise a ticket</Button>}
        {role === 'admin' && (
          <Button variant="outline" className="h-10" onClick={assignAll} disabled={busy}>
            {busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />} Assign to mentors
          </Button>
        )}
      </PageHeader>

      <div className="mb-3"><FilterTabs label="Show" value={filter} onChange={setFilter} options={FILTERS} /></div>

      {list.error && <ErrorState message={list.error} onRetry={list.reload} />}
      {list.loading && !list.items.length ? <ListSkeleton /> : !list.error && (
        <div className="rounded-xl border border-border bg-card">
          {!shown.length ? (
            <EmptyState title={filter === 'open' ? 'No open tickets' : filter === 'done' ? 'No resolved tickets' : 'No tickets yet'}>{copy.empty}</EmptyState>
          ) : (
            <ul className="divide-y divide-border">
              {shown.map((t) => (
                <li key={t.id} className="flex items-start gap-3 p-4 sm:px-5">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="break-words font-sans text-base font-semibold">{t.subject}</h2>
                      <StatusBadge status={t.status} />
                      {['HIGH', 'URGENT'].includes(statusInfo(t.priority).key) && <StatusBadge status={t.priority} />}
                    </div>
                    <p className="mt-1 line-clamp-2 max-w-[80ch] break-words text-muted-foreground">{t.description}</p>
                    {t.resolution_notes && <p className="mt-2 max-w-[80ch] break-words"><span className="font-medium">Reply:</span> {t.resolution_notes}</p>}
                    <p className="mt-2 text-sm text-muted-foreground">
                      {[role !== 'student' && (t.student_name || 'Student'), t.department || 'General', role !== 'mentor' && (t.assigned_mentor_name ? `With ${t.assigned_mentor_name}` : 'Not assigned yet'), formatRelativeTime(t.created_at)].filter(Boolean).join(' · ')}
                    </p>
                  </div>
                  <TicketActionsMenu items={actionsFor(t)} label={`Actions for ${t.subject}`} />
                </li>
              ))}
            </ul>
          )}
          <LoadMore list={list} />
        </div>
      )}

      {editing && <TicketForm ticket={editing} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); list.reload() }} />}
      <MessageUserDialog open={!!recipient} onOpenChange={(o) => !o && setRecipient(null)} receiverId={recipient?.id} receiverName={recipient?.name} />
      <ConfirmDialog
        open={!!deleting}
        onOpenChange={(o) => !o && setDeleting(null)}
        title="Delete this ticket?"
        message={deleting ? `"${deleting.subject}" will be removed for good.` : ''}
        confirmLabel="Delete ticket"
        onConfirm={remove}
        loading={busy}
      />
    </div>
  )
}
