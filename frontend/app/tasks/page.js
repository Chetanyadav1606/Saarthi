'use client'

import { useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { Loader2 } from 'lucide-react'
import AppShell from '@/components/AppShell'
import { Button } from '@/components/ui/button'
import { Progress } from '@/components/ui/progress'
import { useToast } from '@/components/ui/Toast'
import { EmptyState, ErrorState, ListSkeleton, PageHeader, Panel, StatusBadge } from '@/components/shared'
import { tasks as tasksApi } from '@/lib/api'
import { withStudentRoute } from '@/lib/protected-route'

/** Where a task is actually done, when that is another screen. */
function taskLink({ category, title }) {
  if (/aadhaar|marksheet|leaving/i.test(title)) return { href: '/admission', label: 'Upload' }
  if (category === 'fee') return { href: '/payment', label: 'Go to fees' }
  return null
}

function TaskRow({ item, busy, onSet }) {
  const { task } = item
  const done = item.status === 'completed'
  const link = !done && taskLink(task)
  const due = task.deadline && new Date(task.deadline).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
  return (
    <li className="flex flex-col gap-3 py-4 first:pt-0 last:pb-0 sm:flex-row sm:items-center sm:justify-between">
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="font-medium">{task.title}</h3>
          {!done && item.status !== 'pending' && <StatusBadge status={item.status} />}
          {!task.is_mandatory && <span className="text-muted-foreground">Optional</span>}
        </div>
        {!done && task.description && <p className="mt-0.5 max-w-[70ch] text-muted-foreground">{task.description}</p>}
        {!done && due && <p className="mt-0.5 text-muted-foreground">Due {due}</p>}
      </div>
      <div className="flex shrink-0 gap-2">
        {link && <Button asChild variant="outline" className="h-10"><Link href={link.href}>{link.label}</Link></Button>}
        <Button variant={done ? 'ghost' : 'outline'} className="h-10" disabled={busy} onClick={() => onSet(item, done ? 'pending' : 'completed')}>
          {busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}{done ? 'Undo' : 'Mark as done'}
        </Button>
      </div>
    </li>
  )
}

function Tasks() {
  const { addToast } = useToast()
  const [tasks, setTasks] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(null)

  const load = useCallback(async () => {
    setError(null)
    try {
      setTasks(await tasksApi.list())
    } catch (e) {
      setError(e.message || 'Your tasks could not be loaded.')
    }
  }, [])
  useEffect(() => { load() }, [load]) // eslint-disable-line react-hooks/set-state-in-effect

  const set = async (item, status) => {
    setBusy(item.id)
    try {
      await tasksApi.update(item.id, { status })
      setTasks((list) => list.map((t) => (t.id === item.id ? { ...t, status } : t)))
    } catch (e) {
      addToast(`The task was not updated. ${e.message || ''}`, 'error')
    } finally {
      setBusy(null)
    }
  }

  const open = tasks?.filter((t) => t.status !== 'completed') || []
  const done = tasks?.filter((t) => t.status === 'completed') || []
  const row = (t) => <TaskRow key={t.id} item={t} busy={busy === t.id} onSet={set} />

  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader title="Tasks" description="What is left to do before you join." />
      {error ? <ErrorState message={error} onRetry={load} /> : !tasks ? <ListSkeleton /> : !tasks.length ? (
        <Panel><EmptyState title="No tasks yet">Your onboarding tasks appear here once the college assigns them.</EmptyState></Panel>
      ) : (
        <div className="space-y-6">
          <div>
            <p className="mb-2 font-medium">{done.length} of {tasks.length} done</p>
            <Progress value={(done.length / tasks.length) * 100} role="progressbar" aria-label="Tasks done" aria-valuemin={0} aria-valuemax={tasks.length} aria-valuenow={done.length} />
          </div>
          <Panel title="To do">
            {open.length ? <ul className="divide-y divide-border">{open.map(row)}</ul> : <p className="text-muted-foreground">Everything is done.</p>}
          </Panel>
          {done.length > 0 && <Panel title="Done"><ul className="divide-y divide-border">{done.map(row)}</ul></Panel>}
        </div>
      )}
    </div>
  )
}

function TasksPage() {
  return <AppShell><Tasks /></AppShell>
}

export default withStudentRoute(TasksPage)
