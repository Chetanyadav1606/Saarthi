'use client'

import { useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { ArrowRight, Check } from 'lucide-react'
import AppShell from '@/components/AppShell'
import { DOCUMENTS, missingFields, needsAttention } from '@/components/application/fields'
import { ErrorState, ListSkeleton, NextStep, PageHeader, Panel, StatusBadge, nextStepButton } from '@/components/shared'
import { admission as admissionApi, documents as docsApi, payment as paymentApi, tasks as tasksApi } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { withStudentRoute } from '@/lib/protected-route'
import { cn } from '@/lib/utils'

const rupees = (n) => `₹${Number(n || 0).toLocaleString('en-IN')}`
const plural = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`

/** The single most useful thing for this student to do now. */
function pickNextStep({ status, bad, toUpload, toFill, fees, openTasks }) {
  const applying = !['APPROVED', 'ENROLLED', 'REJECTED'].includes(status)
  if (bad.length) {
    return { title: `${plural(bad.length, 'document')} ${bad.length === 1 ? 'needs' : 'need'} a new copy`, text: 'Open your application to see what was wrong and upload again.', href: '/admission', label: 'Fix documents' }
  }
  if (applying && toUpload) {
    return { title: `Upload ${plural(toUpload, 'more document')}`, text: 'We read them and fill in most of your form for you.', href: '/admission', label: 'Upload documents' }
  }
  if (applying && toFill) {
    return { title: `Fill in ${plural(toFill, 'more detail')}`, text: 'Your documents are in. Check your details and complete the rest.', href: '/admission?step=details', label: 'Complete my details' }
  }
  if (status === 'APPROVED' && fees && !fees.is_fully_paid) {
    return { title: `Pay your admission fee: ${rupees(fees.amount_pending)}`, text: 'You are approved. Paying the fee confirms your seat.', href: '/payment', label: 'Pay fees' }
  }
  if (status === 'REJECTED') {
    return { title: 'Your application was not approved', text: 'Raise a ticket if you have questions or want it looked at again.', href: '/tickets', label: 'Ask the admissions office' }
  }
  if (openTasks.length) {
    return { title: `Next task: ${openTasks[0].task.title}`, text: openTasks[0].task.description, href: '/tasks', label: 'See my tasks' }
  }
  return null
}

function Journey({ status, applied, fees }) {
  const verified = ['DOCUMENTS_VERIFIED', 'APPROVED', 'ENROLLED'].includes(status)
  const approved = ['APPROVED', 'ENROLLED'].includes(status)
  const steps = [
    { label: 'Application', done: applied || verified },
    { label: 'Documents verified', done: verified },
    { label: 'Approved', done: approved },
    { label: 'Fee paid', done: !!fees?.is_fully_paid },
    { label: 'Enrolled', done: status === 'ENROLLED' },
  ]
  const current = steps.findIndex((s) => !s.done)
  return (
    <ol className="grid gap-4 sm:grid-cols-5 sm:gap-2">
      {steps.map((s, i) => (
        <li key={s.label} aria-current={i === current ? 'step' : undefined} className="flex items-center gap-3 sm:block">
          <span className={cn(
            'flex h-8 w-8 shrink-0 items-center justify-center rounded-full border-2 font-semibold',
            s.done ? 'border-primary bg-primary text-primary-foreground' : i === current ? 'border-primary text-primary' : 'border-border text-muted-foreground'
          )}>
            {s.done ? <Check className="h-4 w-4" aria-label="Done" /> : i + 1}
          </span>
          <span className={cn('block sm:mt-2', i === current ? 'font-semibold' : !s.done && 'text-muted-foreground')}>{s.label}</span>
        </li>
      ))}
    </ol>
  )
}

function Row({ label, value, href, action }) {
  return (
    <li className="flex items-center justify-between gap-4 py-3 first:pt-0 last:pb-0">
      <div className="min-w-0">
        <p className="font-medium">{label}</p>
        <p className="text-muted-foreground">{value}</p>
      </div>
      <Link href={href} className="inline-flex min-h-[40px] shrink-0 items-center font-medium text-primary underline-offset-4 hover:underline">{action}</Link>
    </li>
  )
}

function StudentHome() {
  const { user } = useAuth()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)

  const load = useCallback(async () => {
    setError(null)
    try {
      const [application, docs, tasks, fees] = await Promise.all([
        admissionApi.getApplication(),
        docsApi.listMine(),
        tasksApi.list(),
        paymentApi.summary().catch(() => null), // Fees are secondary here; the Fees page reports its own errors.
      ])
      setData({ application, docs, tasks, fees })
    } catch (e) {
      setError(e.message || 'Your home page could not be loaded.')
    }
  }, [])

  useEffect(() => { load() }, [load]) // eslint-disable-line react-hooks/set-state-in-effect

  if (error) return <ErrorState message={error} onRetry={load} />
  if (!data) return <ListSkeleton rows={5} />

  const { application, docs, tasks, fees } = data
  const status = String(fees?.admission_status || user?.admission_status || '').toUpperCase()
  const known = DOCUMENTS.map((t) => docs.find((d) => d.document_type === t.key))
  const uploaded = known.filter(Boolean).length
  const toFill = missingFields(application).length
  const openTasks = tasks.filter((t) => t.status !== 'completed')
  const next = pickNextStep({ status, bad: docs.filter(needsAttention), toUpload: DOCUMENTS.length - uploaded, toFill, fees, openTasks })
  const firstName = user?.full_name?.split(' ')[0]

  return (
    <div className="space-y-6">
      <PageHeader title={firstName ? `Hello, ${firstName}` : 'Hello'}>
        <StatusBadge status={status} className="px-3 py-1 text-sm" />
      </PageHeader>

      {next ? (
        <NextStep title={next.title} action={<Link href={next.href} className={nextStepButton}>{next.label} <ArrowRight className="h-4 w-4" /></Link>}>
          {next.text}
        </NextStep>
      ) : (
        <Panel><p className="font-medium">You are all caught up. We will notify you when something needs your attention.</p></Panel>
      )}

      {status !== 'REJECTED' && (
        <Panel title="Your admission">
          <Journey status={status} applied={!toFill && uploaded === DOCUMENTS.length} fees={fees} />
        </Panel>
      )}

      <div className="grid items-start gap-6 lg:grid-cols-2">
        <Panel title="At a glance">
          <ul className="divide-y divide-border">
            <Row label="Documents" value={`${uploaded} of ${DOCUMENTS.length} uploaded`} href="/admission" action="Open" />
            <Row label="Your details" value={toFill ? `${plural(toFill, 'detail')} left to fill` : 'All filled in'} href="/admission?step=details" action="Open" />
            {fees && <Row label="Fees" value={fees.is_fully_paid ? 'Paid in full' : `${rupees(fees.amount_pending)} left to pay`} href="/payment" action="Open" />}
          </ul>
        </Panel>

        <Panel title="Tasks to do" action={<Link href="/tasks" className="font-medium text-primary underline-offset-4 hover:underline">See all</Link>}>
          {openTasks.length ? (
            <ul className="divide-y divide-border">
              {openTasks.slice(0, 4).map((t) => (
                <li key={t.id} className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
                  <span className="min-w-0">{t.task.title}</span>
                  {t.status === 'overdue' && <StatusBadge status="overdue" />}
                </li>
              ))}
            </ul>
          ) : <p className="text-muted-foreground">No tasks waiting for you.</p>}
        </Panel>
      </div>
    </div>
  )
}

function DashboardPage() {
  return <AppShell><StudentHome /></AppShell>
}

export default withStudentRoute(DashboardPage)
