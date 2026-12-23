'use client'

import { useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { useParams } from 'next/navigation'
import { ArrowLeft, Loader2 } from 'lucide-react'
import AppShell from '@/components/AppShell'
import { DOCUMENTS } from '@/components/application/fields'
import ConfirmDialog from '@/components/ConfirmDialog'
import FeeProfile from '@/components/FeeProfile'
import MessageUserDialog from '@/components/MessageUserDialog'
import { ApplicationDetails, DocumentList, Facts, ReasonDialog } from '@/components/students/parts'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { useToast } from '@/components/ui/Toast'
import { EmptyState, ErrorState, FilterTabs, ListSkeleton, PageHeader, Panel, StatusBadge } from '@/components/shared'
import { admin as adminApi } from '@/lib/api'
import { withAdminRoute } from '@/lib/protected-route'
import { humanize } from '@/lib/status'

const percent = (score) => `${Math.round((score || 0) * 100)}%`

function Checks({ ai, userId, onChange }) {
  const { addToast } = useToast()
  const [busy, setBusy] = useState(null)
  if (!ai) return <Panel><EmptyState title="Nothing to compare yet">Checks appear once the student has a form and at least one document.</EmptyState></Panel>

  const resolve = async (d, action) => {
    setBusy(d.field)
    try {
      await adminApi.resolveDiscrepancy(userId, { field: d.field, action, document_value: action === 'accept_document' ? d.document_value : null })
      addToast(`${humanize(d.field)} settled.`, 'success')
      await onChange()
    } catch (e) {
      addToast(`This was not saved. ${e.message || ''}`, 'error')
    } finally {
      setBusy(null)
    }
  }

  const differences = ai.discrepancies || []
  const failed = (ai.checks || []).filter((c) => c.status !== 'verified')
  const passed = (ai.checks || []).filter((c) => c.status === 'verified')

  return (
    <div className="space-y-6">
      <Panel title={differences.length ? `${differences.length} ${differences.length === 1 ? 'difference' : 'differences'} to settle` : 'No differences to settle'}>
        {!differences.length ? <p className="text-muted-foreground">What the student typed agrees with their documents.</p> : (
          <ul className="divide-y divide-border">
            {differences.map((d) => (
              <li key={`${d.field}-${d.source_doc}`} className="flex flex-col gap-4 py-4 first:pt-0 last:pb-0 lg:flex-row lg:items-center lg:justify-between">
                <div className="min-w-0 flex-1">
                  <p className="font-semibold">{humanize(d.field)} <span className="font-normal text-muted-foreground">({percent(d.score)} alike)</span></p>
                  <Facts items={[['Student typed', d.student_value], [`On the ${humanize(d.source_doc || 'document').toLowerCase()}`, d.document_value]]} className="mt-2 grid gap-4 sm:grid-cols-2" />
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button className="h-10" disabled={busy === d.field} onClick={() => resolve(d, 'accept_document')}>Use the document</Button>
                  <Button className="h-10" variant="outline" disabled={busy === d.field} onClick={() => resolve(d, 'keep_student')}>Keep what they typed</Button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Panel>

      {ai.cross_doc_checks?.length > 0 && (
        <Panel title="Do the documents agree with each other?">
          <ul className="divide-y divide-border">
            {ai.cross_doc_checks.map((c, i) => (
              <li key={i} className="flex items-center justify-between gap-4 py-3 first:pt-0 last:pb-0">
                <div className="min-w-0">
                  <p className="font-medium">{humanize(c.field || c.check)}</p>
                  <p className="text-muted-foreground">{humanize(c.doc1)} and {humanize(c.doc2).toLowerCase()}</p>
                </div>
                <Badge variant={c.verified ? 'success' : 'warning'}>{c.verified ? 'Match' : `${percent(c.score)} alike`}</Badge>
              </li>
            ))}
          </ul>
        </Panel>
      )}

      {(failed.length > 0 || passed.length > 0) && (
        <Panel title="Field by field">
          <ul className="divide-y divide-border">
            {[...failed, ...passed].map((c, i) => (
              <li key={i} className="flex items-center justify-between gap-4 py-3 first:pt-0 last:pb-0">
                <div className="min-w-0">
                  <p className="font-medium">{humanize(c.field)}</p>
                  <p className="break-words text-muted-foreground">{[c.submitted_value, c.source_doc && humanize(c.source_doc)].filter(Boolean).join(' · ')}</p>
                </div>
                <Badge variant={c.status === 'verified' ? 'success' : 'destructive'}>{c.status === 'verified' ? 'Match' : c.submitted_value ? 'Differs' : 'Not filled in'}</Badge>
              </li>
            ))}
          </ul>
        </Panel>
      )}
    </div>
  )
}

function Student() {
  const { id } = useParams()
  const { addToast } = useToast()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [tab, setTab] = useState('documents')
  const [dialog, setDialog] = useState(null) // approve | reject | reupload | message | { reject: doc }
  const [picked, setPicked] = useState([])
  const [busy, setBusy] = useState(null)

  const load = useCallback(async () => {
    setError(null)
    try {
      const [detail, documents] = await Promise.all([adminApi.applicationDetail(id), adminApi.studentDocuments(id)])
      setData({ ...detail, documents })
    } catch (e) {
      setError(e.status === 404 ? 'This student could not be found.' : e.message || 'This student could not be loaded.')
    }
  }, [id])
  useEffect(() => { load() }, [load]) // eslint-disable-line react-hooks/set-state-in-effect

  if (error) return <ErrorState message={error} onRetry={load} />
  if (!data) return <ListSkeleton />

  const { student, application, documents = [], ai_verification: ai } = data
  const status = String(student.admission_status || '').toUpperCase()
  // The server only decides on students who have applied and have no decision yet.
  const decided = ['NOT_APPLIED', 'APPROVED', 'ENROLLED', 'REJECTED'].includes(status)

  const decide = async (action) => {
    setBusy(action)
    try {
      if (action === 'approve') await adminApi.approveApplication(id)
      else await adminApi.rejectApplication(id)
      addToast(action === 'approve' ? 'Application approved.' : 'Application rejected.', 'success')
      setDialog(null)
      await load()
    } catch (e) {
      addToast(e.message || 'That did not work. Please try again.', 'error')
    } finally {
      setBusy(null)
    }
  }

  const verify = async (doc) => {
    setBusy(doc.id)
    try {
      await adminApi.verifyDocument(doc.id, 'verified')
      addToast('Document verified.', 'success')
      await load()
    } catch (e) {
      addToast(`The document was not verified. ${e.message || ''}`, 'error')
    } finally {
      setBusy(null)
    }
  }

  const missing = DOCUMENTS.filter((d) => !documents.some((x) => x.document_type === d.key))

  return (
    <div className="mx-auto max-w-5xl">
      <Link href="/admin/applications" className="mb-3 inline-flex min-h-[40px] items-center gap-2 font-medium text-primary underline-offset-4 hover:underline">
        <ArrowLeft className="h-4 w-4" /> Students
      </Link>
      <PageHeader title={student.full_name || student.email} description={student.email}>
        <Button variant="ghost" className="h-10" onClick={() => setDialog('message')}>Message</Button>
        {status !== 'ENROLLED' && documents.length > 0 && (
          <Button variant="outline" className="h-10" onClick={() => { setPicked(documents.filter((d) => d.status !== 'verified').map((d) => d.id)); setDialog('reupload') }}>Ask for new copies</Button>
        )}
        {!decided && (
          <>
            <Button variant="outline" className="h-10 text-destructive hover:text-destructive" onClick={() => setDialog('reject')}>Reject</Button>
            <Button className="h-10" onClick={() => setDialog('approve')}>Approve</Button>
          </>
        )}
      </PageHeader>

      <div className="mb-6 flex flex-wrap items-center gap-2">
        <StatusBadge status={status} />
        {student.screening_status && (
          <Badge variant={student.screening_status === 'REJECTED' ? 'destructive' : 'success'}>
            {student.screening_status === 'REJECTED' ? 'Coordinator does not recommend' : 'Coordinator recommends'}
          </Badge>
        )}
        {application && <Badge variant="secondary">Form {application.pipeline_percent}% complete</Badge>}
        {missing.length > 0 && <Badge variant="warning">{missing.length === DOCUMENTS.length ? 'No documents yet' : `Not uploaded: ${missing.map((m) => m.label).join(', ')}`}</Badge>}
      </div>

      <div className="mb-4">
        <FilterTabs label="Section" value={tab} onChange={setTab} options={[
          { value: 'documents', label: 'Documents', count: documents.length },
          { value: 'checks', label: 'Checks', count: ai?.discrepancies?.length || undefined },
          { value: 'application', label: 'Application' },
          { value: 'fees', label: 'Fee profile' },
        ]} />
      </div>

      <div className="space-y-6">
        {tab === 'documents' && (
          <DocumentList
            documents={documents}
            getFile={(doc) => adminApi.viewDocumentBlob(doc.id)}
            actions={(doc) => (
              <>
                {doc.status !== 'rejected' && <Button variant="outline" className="h-10 text-destructive hover:text-destructive" disabled={busy === doc.id} onClick={() => setDialog({ reject: doc })}>Reject</Button>}
                {doc.status !== 'verified' && (
                  <Button className="h-10" disabled={busy === doc.id} onClick={() => verify(doc)}>{busy === doc.id && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}Verify</Button>
                )}
              </>
            )}
          />
        )}
        {tab === 'checks' && <Checks ai={application ? ai : null} userId={id} onChange={load} />}
        {tab === 'application' && <ApplicationDetails application={application} />}
        {tab === 'fees' && <FeeProfile userId={student.id} />}
      </div>

      <ConfirmDialog
        open={dialog === 'approve'}
        onOpenChange={(v) => !v && setDialog(null)}
        title="Approve this application?"
        message={`${student.full_name || 'The student'} will be told and can go on to confirm their seat.`}
        confirmLabel="Approve"
        variant="default"
        loading={busy === 'approve'}
        onConfirm={() => decide('approve')}
      />
      <ConfirmDialog
        open={dialog === 'reject'}
        onOpenChange={(v) => !v && setDialog(null)}
        title="Reject this application?"
        message={`${student.full_name || 'The student'} will be told. A rejected application cannot be approved afterwards. If only a document is wrong, ask for a new copy instead.`}
        confirmLabel="Reject application"
        loading={busy === 'reject'}
        onConfirm={() => decide('reject')}
      />
      {dialog?.reject && (
        <ReasonDialog
          title="Reject this document?"
          description={dialog.reject.original_filename}
          confirmLabel="Reject document"
          onClose={() => setDialog(null)}
          onSubmit={async ({ reason }) => {
            await adminApi.verifyDocument(dialog.reject.id, 'rejected', reason)
            addToast('Document rejected. The student has been told why.', 'success')
            setDialog(null)
            await load()
          }}
        />
      )}
      {dialog === 'reupload' && (
        <ReasonDialog
          title="Ask for new copies"
          description="The documents you choose are marked as rejected and the application goes back to the documents stage."
          confirmLabel="Send request"
          onClose={() => setDialog(null)}
          onSubmit={async ({ reason }) => {
            if (!picked.length) throw new Error('Choose at least one document.')
            await adminApi.requestReupload(id, { document_ids: picked, reason })
            addToast('Request sent to the student.', 'success')
            setDialog(null)
            await load()
          }}
        >
          <fieldset>
            <legend className="mb-1 font-medium">Which documents?</legend>
            {documents.map((d) => (
              <label key={d.id} className="flex min-h-[40px] cursor-pointer items-center gap-3">
                <input type="checkbox" className="h-4 w-4 accent-primary" checked={picked.includes(d.id)} onChange={(e) => setPicked(e.target.checked ? [...picked, d.id] : picked.filter((x) => x !== d.id))} />
                <span className="min-w-0 flex-1 break-words">{d.document_type_display || humanize(d.document_type) || d.original_filename}</span>
                <StatusBadge status={d.status} />
              </label>
            ))}
          </fieldset>
        </ReasonDialog>
      )}
      <MessageUserDialog open={dialog === 'message'} onOpenChange={(v) => !v && setDialog(null)} receiverId={student.id} receiverName={student.full_name} />
    </div>
  )
}

function StudentPage() {
  return <AppShell><Student /></AppShell>
}

export default withAdminRoute(StudentPage)
