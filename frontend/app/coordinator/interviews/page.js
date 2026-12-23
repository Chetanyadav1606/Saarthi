'use client'

import { useCallback, useState } from 'react'
import { Loader2 } from 'lucide-react'
import AppShell from '@/components/AppShell'
import ConfirmDialog from '@/components/ConfirmDialog'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { useToast } from '@/components/ui/Toast'
import { EmptyState, ErrorState, ListSkeleton, LoadMore, PageHeader, StatusBadge } from '@/components/shared'
import { coordinator as coordinatorApi } from '@/lib/api'
import { withCoordinatorRoute } from '@/lib/protected-route'
import { usePaged } from '@/lib/use-paged'

const SELECT = 'h-11 w-full rounded-lg border border-input bg-background px-3 text-base sm:text-sm'
const INPUT = 'h-11 text-base sm:text-sm'

const today = () => {
  const d = new Date()
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10)
}
/** Times are stored as "02:30 PM"; the clash check compares that text. */
const to12h = (value) => {
  const [h, m] = value.split(':').map(Number)
  return `${String(h % 12 || 12).padStart(2, '0')}:${String(m).padStart(2, '0')} ${h < 12 ? 'AM' : 'PM'}`
}
const minutes = (value) => {
  const m = /^(\d+):(\d+)\s*(AM|PM)?$/i.exec(value || '')
  if (!m) return 0
  const h = m[3] ? (Number(m[1]) % 12) + (m[3].toUpperCase() === 'PM' ? 12 : 0) : Number(m[1])
  return h * 60 + Number(m[2])
}
const longDate = (value) => new Date(`${value}T00:00:00`).toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })

function Schedule({ onClose, onCreated }) {
  const students = usePaged(useCallback((page) => coordinatorApi.students(null, page), []))
  const [form, setForm] = useState({ student_id: '', date: today(), time: '10:00', panel: '', program: '' })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value })
  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const created = await coordinatorApi.createInterview({ ...form, time: to12h(form.time) })
      const student = students.items.find((s) => s.id === form.student_id)
      onCreated({ ...created, student_name: student?.full_name || student?.email })
    } catch (err) {
      setError(err.message || 'The interview was not scheduled.')
      setBusy(false)
    }
  }
  return (
    <Dialog open onOpenChange={(v) => !v && onClose()}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto">
        <DialogHeader><DialogTitle>Schedule an interview</DialogTitle><DialogDescription>The student is told the date, time and panel.</DialogDescription></DialogHeader>
        <form onSubmit={submit} className="space-y-4">
          <div className="space-y-1.5">
            <label htmlFor="iv-student" className="font-medium">Student</label>
            <select id="iv-student" required className={SELECT} value={form.student_id} onChange={set('student_id')}>
              <option value="">{students.loading ? 'Loading students' : students.error ? 'Students could not be loaded' : 'Choose a student'}</option>
              {students.items.map((s) => <option key={s.id} value={s.id}>{s.full_name || s.email}</option>)}
            </select>
            {students.more && <button type="button" className="min-h-[40px] font-medium text-primary hover:underline" onClick={students.loadMore}>Load more students</button>}
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5"><label htmlFor="iv-date" className="font-medium">Date</label><Input id="iv-date" type="date" required min={today()} className={INPUT} value={form.date} onChange={set('date')} /></div>
            <div className="space-y-1.5"><label htmlFor="iv-time" className="font-medium">Time</label><Input id="iv-time" type="time" required className={INPUT} value={form.time} onChange={set('time')} /></div>
          </div>
          <div className="space-y-1.5"><label htmlFor="iv-panel" className="font-medium">Panel</label><Input id="iv-panel" required className={INPUT} placeholder="For example, Panel A" value={form.panel} onChange={set('panel')} /></div>
          <div className="space-y-1.5"><label htmlFor="iv-program" className="font-medium">Branch</label><Input id="iv-program" required className={INPUT} placeholder="For example, Computer Engineering" value={form.program} onChange={set('program')} /></div>
          {error && <p role="alert" className="text-destructive">{error}</p>}
          <DialogFooter>
            <Button type="button" variant="outline" className="h-10" onClick={onClose}>Cancel</Button>
            <Button type="submit" className="h-10" disabled={busy}>{busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}Schedule</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function Interviews() {
  const { addToast } = useToast()
  const list = usePaged(useCallback((page) => coordinatorApi.interviews(page), []))
  const [creating, setCreating] = useState(false)
  const [cancelling, setCancelling] = useState(null)
  const [busy, setBusy] = useState(null)

  const setStatus = async (interview, status) => {
    setBusy(interview.id)
    try {
      await coordinatorApi.updateInterviewStatus(interview.id, status)
      list.setItems((items) => items.map((i) => (i.id === interview.id ? { ...i, status } : i)))
      setCancelling(null)
      addToast(status === 'cancelled' ? 'Interview cancelled.' : 'Interview marked as done.', 'success')
    } catch (e) {
      addToast(`The interview was not changed. ${e.message || ''}`, 'error')
    } finally {
      setBusy(null)
    }
  }

  const open = (i) => ['scheduled', 'pending'].includes(i.status)
  const when = (a, b) => a.date.localeCompare(b.date) || minutes(a.time) - minutes(b.time)
  const upcoming = list.items.filter(open).sort(when)
  const past = list.items.filter((i) => !open(i)).sort((a, b) => when(b, a))
  const days = [...new Set(upcoming.map((i) => i.date))]

  const row = (i, showDate) => (
    <li key={i.id} className="flex flex-wrap items-center gap-x-5 gap-y-2 px-4 py-3 sm:px-5">
      <p className="w-20 font-semibold tabular-nums">{i.time}</p>
      <div className="min-w-0 flex-1 basis-48">
        <p className="truncate font-medium">{i.student_name}</p>
        <p className="truncate text-muted-foreground">{[showDate && longDate(i.date), i.panel, i.program].filter(Boolean).join(' · ')}</p>
      </div>
      {open(i) ? (
        <div className="flex gap-2">
          <Button variant="ghost" className="h-10" disabled={busy === i.id} onClick={() => setCancelling(i)}>Cancel</Button>
          <Button variant="outline" className="h-10" disabled={busy === i.id} onClick={() => setStatus(i, 'completed')}>Mark as done</Button>
        </div>
      ) : <StatusBadge status={i.status} />}
    </li>
  )

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader title="Interviews" description="Admission interviews in your department."><Button className="h-10" onClick={() => setCreating(true)}>Schedule interview</Button></PageHeader>
      {list.error && <ErrorState message={list.error} onRetry={list.reload} />}
      {list.loading && !list.items.length ? <ListSkeleton /> : !list.error && (
        <div className="space-y-8">
          {!days.length && <div className="rounded-xl border border-border bg-card"><EmptyState title="No interviews coming up">Schedule one and the student is told straight away.</EmptyState></div>}
          {days.map((day) => (
            <section key={day}>
              <h2 className="mb-2 text-lg font-semibold">{longDate(day)}{day < today() && <span className="ml-2 font-normal text-warning">Date has passed</span>}</h2>
              <ul className="divide-y divide-border rounded-xl border border-border bg-card">{upcoming.filter((i) => i.date === day).map((i) => row(i))}</ul>
            </section>
          ))}
          {past.length > 0 && (
            <section>
              <h2 className="mb-2 text-lg font-semibold">Done and cancelled</h2>
              <ul className="divide-y divide-border rounded-xl border border-border bg-card">{past.map((i) => row(i, true))}</ul>
            </section>
          )}
          <LoadMore list={list} />
        </div>
      )}
      {creating && <Schedule onClose={() => setCreating(false)} onCreated={(i) => { list.setItems((items) => [i, ...items]); setCreating(false); addToast('Interview scheduled.', 'success') }} />}
      <ConfirmDialog
        open={!!cancelling}
        onOpenChange={(v) => !v && setCancelling(null)}
        title="Cancel this interview?"
        message={cancelling ? `${cancelling.student_name}, ${longDate(cancelling.date)} at ${cancelling.time}` : ''}
        confirmLabel="Cancel interview"
        loading={busy === cancelling?.id}
        onConfirm={() => setStatus(cancelling, 'cancelled')}
      />
    </div>
  )
}

function InterviewsPage() {
  return <AppShell><Interviews /></AppShell>
}

export default withCoordinatorRoute(InterviewsPage)
