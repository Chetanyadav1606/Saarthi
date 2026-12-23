'use client'

import { useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { useParams } from 'next/navigation'
import { ArrowLeft, Loader2 } from 'lucide-react'
import AppShell from '@/components/AppShell'
import MessageUserDialog from '@/components/MessageUserDialog'
import { ApplicationDetails, DocumentList, ReasonDialog, TaskList, isRecommended } from '@/components/students/parts'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { useToast } from '@/components/ui/Toast'
import { EmptyState, ErrorState, FilterTabs, ListSkeleton, PageHeader, Panel, StatusBadge } from '@/components/shared'
import { mentor as mentorApi } from '@/lib/api'
import { withMentorRoute } from '@/lib/protected-route'
import { formatDateTime } from '@/lib/time'

function Notes({ studentId, notes, onAdded }) {
  const { addToast } = useToast()
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const add = async (e) => {
    e.preventDefault()
    if (!text.trim()) return
    setBusy(true)
    try {
      await mentorApi.addNote(studentId, text.trim())
      setText('')
      await onAdded()
    } catch (err) {
      addToast(`The note was not saved. ${err.message || ''}`, 'error')
    } finally {
      setBusy(false)
    }
  }
  return (
    <Panel>
      <form onSubmit={add} className="mb-6 space-y-3">
        <label htmlFor="note" className="font-medium">Add a private note</label>
        <Textarea id="note" rows={3} className="text-base sm:text-sm" value={text} onChange={(e) => setText(e.target.value)} />
        <Button type="submit" className="h-10" disabled={busy || !text.trim()}>{busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}Save note</Button>
      </form>
      {!notes.length ? <EmptyState title="No notes yet">Only you can see the notes you write here.</EmptyState> : (
        <ul className="divide-y divide-border border-t border-border">
          {notes.map((n) => (
            <li key={n.id} className="py-4">
              <p className="max-w-[75ch] whitespace-pre-line break-words">{n.content}</p>
              <p className="mt-1 text-sm text-muted-foreground">{formatDateTime(n.created_at)}</p>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  )
}

function Student() {
  const { id } = useParams()
  const { addToast } = useToast()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [tab, setTab] = useState('documents')
  const [rejecting, setRejecting] = useState(null)
  const [messaging, setMessaging] = useState(false)
  const [busy, setBusy] = useState(null)

  const load = useCallback(async () => {
    setError(null)
    try {
      const [student, documents, application, tasks, notes] = await Promise.all([
        mentorApi.studentDetail(id),
        mentorApi.studentDocuments(id),
        mentorApi.studentApplication(id).catch((e) => { if (e.status === 404) return null; throw e }),
        mentorApi.studentTasks(id),
        mentorApi.studentNotes(id),
      ])
      setData({ student, documents, application, tasks, notes })
    } catch (e) {
      setError(e.status === 404 ? 'This student is not assigned to you.' : e.message || 'This student could not be loaded.')
    }
  }, [id])
  useEffect(() => { load() }, [load]) // eslint-disable-line react-hooks/set-state-in-effect

  if (error) return <ErrorState message={error} onRetry={load} />
  if (!data) return <ListSkeleton />
  const { student, documents, application, tasks, notes } = data

  const recommend = async (doc) => {
    setBusy(doc.id)
    try {
      await mentorApi.verifyDocument(id, doc.id, { status: 'verified' })
      addToast('Recommended. An admin gives the final check.', 'success')
      await load()
    } catch (e) {
      addToast(`Your recommendation was not saved. ${e.message || ''}`, 'error')
    } finally {
      setBusy(null)
    }
  }

  return (
    <div className="mx-auto max-w-5xl">
      <Link href="/mentor/students" className="mb-3 inline-flex min-h-[40px] items-center gap-2 font-medium text-primary underline-offset-4 hover:underline">
        <ArrowLeft className="h-4 w-4" /> My students
      </Link>
      <PageHeader title={student.full_name || student.email} description={[student.email, student.phone].filter(Boolean).join(' · ')}>
        <Button variant="outline" className="h-10" onClick={() => setMessaging(true)}>Message</Button>
      </PageHeader>
      <div className="mb-6 flex flex-wrap items-center gap-2">
        <StatusBadge status={student.admission_status} />
        {application && <Badge variant="secondary">Form {application.pipeline_percent}% complete</Badge>}
      </div>
      <div className="mb-4">
        <FilterTabs label="Section" value={tab} onChange={setTab} options={[
          { value: 'documents', label: 'Documents', count: documents.length },
          { value: 'application', label: 'Application' },
          { value: 'tasks', label: 'Tasks' },
          { value: 'notes', label: 'Notes', count: notes.length },
        ]} />
      </div>
      <div className="space-y-6">
        {tab === 'documents' && (
          <DocumentList
            documents={documents}
            getFile={(doc) => mentorApi.viewStudentDocumentBlob(id, doc.id)}
            actions={(doc) => ['extraction_completed', 'rejected', 'failed'].includes(doc.status) && (
              <>
                {doc.status !== 'rejected' && <Button variant="outline" className="h-10 text-destructive hover:text-destructive" disabled={busy === doc.id} onClick={() => setRejecting(doc)}>Reject</Button>}
                {!isRecommended(doc) && <Button className="h-10" disabled={busy === doc.id} onClick={() => recommend(doc)}>{busy === doc.id && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}Recommend</Button>}
              </>
            )}
          />
        )}
        {tab === 'application' && <ApplicationDetails application={application} />}
        {tab === 'tasks' && <TaskList tasks={tasks} />}
        {tab === 'notes' && <Notes studentId={id} notes={notes} onAdded={load} />}
      </div>
      {rejecting && (
        <ReasonDialog
          withGuidance
          title="Reject this document?"
          description={rejecting.original_filename}
          confirmLabel="Reject document"
          onClose={() => setRejecting(null)}
          onSubmit={async ({ reason, guidance, resubmit }) => {
            await mentorApi.verifyDocument(id, rejecting.id, { status: 'rejected', rejection_reason: reason, fix_guidance: guidance || null, request_resubmission: resubmit })
            addToast('Document rejected. The student has been told why.', 'success')
            setRejecting(null)
            await load()
          }}
        />
      )}
      <MessageUserDialog open={messaging} onOpenChange={setMessaging} receiverId={student.id} receiverName={student.full_name} />
    </div>
  )
}

function StudentPage() {
  return <AppShell><Student /></AppShell>
}

export default withMentorRoute(StudentPage)
