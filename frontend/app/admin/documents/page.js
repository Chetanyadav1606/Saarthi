'use client'

import { useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { ArrowLeft, Loader2, Search } from 'lucide-react'
import AppShell from '@/components/AppShell'
import { Facts, MentorAdvice, ReadValues, ReasonDialog } from '@/components/students/parts'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { useToast } from '@/components/ui/Toast'
import { EmptyState, ErrorState, FilterTabs, ListSkeleton, LoadMore, PageHeader, StatusBadge } from '@/components/shared'
import { CACHE_KEYS, admin as adminApi, mutate } from '@/lib/api'
import { download, openInTab } from '@/lib/files'
import { withAdminRoute } from '@/lib/protected-route'
import { humanize, statusInfo } from '@/lib/status'
import { formatRelativeTime } from '@/lib/time'
import { usePaged } from '@/lib/use-paged'
import { cn } from '@/lib/utils'

const VIEWS = [
  { value: 'uploaded,processing,extraction_completed', label: 'To review' },
  { value: 'failed', label: 'Could not read' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'verified', label: 'Verified' },
]
const title = (doc) => doc.document_type_display || humanize(doc.document_type) || 'Document'

/** The file itself, so a decision never needs another window. */
function Preview({ doc }) {
  const [state, setState] = useState({ url: null, failed: false })
  useEffect(() => {
    let url
    let live = true
    adminApi.viewDocumentBlob(doc.id)
      .then((blob) => { if (live) { url = URL.createObjectURL(blob); setState({ url, failed: false }) } })
      .catch(() => live && setState({ url: null, failed: true }))
    return () => { live = false; if (url) URL.revokeObjectURL(url) }
  }, [doc.id])

  const box = 'flex h-[45vh] min-h-[280px] w-full items-center justify-center rounded-lg border border-border bg-muted'
  if (state.failed) return <div className={box}>The file could not be shown.</div>
  if (!state.url) return <div className={box} role="status" aria-label="Loading the file"><Loader2 className="h-6 w-6 animate-spin text-muted-foreground" /></div>
  if (doc.file_type?.startsWith('image/')) {
    // eslint-disable-next-line @next/next/no-img-element
    return <div className={box}><img src={state.url} alt={`${title(doc)} of ${doc.student?.full_name || 'the student'}`} className="max-h-full max-w-full object-contain" /></div>
  }
  return <iframe src={state.url} title={doc.original_filename} className={box} />
}

function Review({ doc, onDecided, onBack }) {
  const { addToast } = useToast()
  const [full, setFull] = useState(null)
  const [busy, setBusy] = useState(false)
  const [rejecting, setRejecting] = useState(false)
  const failed = (e) => addToast(`The file could not be opened. ${e.message || ''}`, 'error')

  // The list is light; what was read comes with the student's own documents.
  useEffect(() => {
    let live = true
    if (!doc.student?.id) return
    adminApi.studentDocuments(doc.student.id)
      .then((docs) => live && setFull(docs.find((d) => d.id === doc.id) || {}))
      .catch(() => live && setFull({}))
    return () => { live = false }
  }, [doc.id, doc.student?.id])

  const verify = async () => {
    setBusy(true)
    try {
      await adminApi.verifyDocument(doc.id, 'verified')
      addToast(`${title(doc)} verified.`, 'success')
      onDecided(doc)
    } catch (e) {
      addToast(`The document was not verified. ${e.message || ''}`, 'error')
      setBusy(false)
    }
  }

  return (
    <article className="rounded-xl border border-border bg-card">
      <div className="space-y-4 p-4 sm:p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <Button variant="ghost" className="-ml-3 mb-1 h-10 lg:hidden" onClick={onBack}><ArrowLeft className="mr-2 h-4 w-4" /> Back to list</Button>
            <h2 className="text-xl font-semibold">{title(doc)}</h2>
            <p className="text-muted-foreground">
              {doc.student?.id
                ? <Link href={`/admin/applications/${doc.student.id}`} className="font-medium text-primary underline-offset-4 hover:underline">{doc.student.full_name || doc.student.email}</Link>
                : 'Unknown student'}
              {' · '}<span className="break-all">{doc.original_filename}</span>
            </p>
          </div>
          <StatusBadge status={doc.status} />
        </div>
        <Preview key={doc.id} doc={doc} />
        <div className="flex flex-wrap gap-2">
          <Button variant="ghost" className="h-10" onClick={() => openInTab(() => adminApi.viewDocumentBlob(doc.id)).catch(failed)}>Open in new tab</Button>
          <Button variant="ghost" className="h-10" onClick={() => download(() => adminApi.viewDocumentBlob(doc.id), doc.original_filename).catch(failed)}>Download</Button>
        </div>
        <MentorAdvice doc={doc} />
        {doc.rejection_reason && <p className="text-destructive">{doc.rejection_reason}</p>}
        <div>
          <h3 className="mb-2 font-semibold">What was read</h3>
          {full ? <ReadValues doc={{ ...doc, ...full }} /> : <ListSkeleton rows={2} />}
          {full?.ocr_engine && (
            <p className="mt-3 text-sm text-muted-foreground">
              Read by {full.ocr_engine}{full.ocr_confidence != null && `, ${Math.round(full.ocr_confidence * 100)}% confidence`}
            </p>
          )}
        </div>
      </div>
      <div className="sticky bottom-0 flex justify-end gap-2 rounded-b-xl border-t border-border bg-card p-4">
        {doc.status !== 'rejected' && <Button variant="outline" className="h-11 flex-1 text-destructive hover:text-destructive sm:flex-none" disabled={busy} onClick={() => setRejecting(true)}>Reject</Button>}
        {doc.status !== 'verified' && (
          <Button className="h-11 flex-1 sm:flex-none sm:px-8" disabled={busy} onClick={verify}>{busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}Verify</Button>
        )}
      </div>
      {rejecting && (
        <ReasonDialog
          title="Reject this document?"
          description={`${title(doc)} from ${doc.student?.full_name || 'the student'}`}
          confirmLabel="Reject document"
          onClose={() => setRejecting(false)}
          onSubmit={async ({ reason }) => {
            await adminApi.verifyDocument(doc.id, 'rejected', reason)
            addToast('Document rejected. The student has been told why.', 'success')
            onDecided(doc)
          }}
        />
      )}
    </article>
  )
}

function BoardLookup({ onClose }) {
  const [seat, setSeat] = useState('')
  const [mother, setMother] = useState('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const search = async (e) => {
    e.preventDefault()
    if (!seat.trim() || !mother.trim()) return setError('Enter both the seat number and the mother’s name.')
    setBusy(true)
    setError(null)
    setResult(null)
    try {
      setResult(await adminApi.boardResultLookup(seat.trim(), mother.trim()))
    } catch (err) {
      setError(err.message || 'The search did not work. Please try again.')
    } finally {
      setBusy(false)
    }
  }
  const board = result?.board_data || {}

  return (
    <Dialog open onOpenChange={(v) => !v && onClose()}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Find a board result</DialogTitle>
          <DialogDescription>Searches the marksheets and forms students have sent to Saarthi. It does not contact the board.</DialogDescription>
        </DialogHeader>
        <form onSubmit={search} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5"><label htmlFor="seat" className="font-medium">Seat number</label><Input id="seat" className="h-11 text-base sm:text-sm" value={seat} onChange={(e) => setSeat(e.target.value)} /></div>
            <div className="space-y-1.5"><label htmlFor="mother" className="font-medium">Mother’s name</label><Input id="mother" className="h-11 text-base sm:text-sm" value={mother} onChange={(e) => setMother(e.target.value)} /></div>
          </div>
          <Button type="submit" className="h-11 w-full" disabled={busy}>{busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}Search</Button>
        </form>
        <div role="status">
          {error && <p className="text-destructive">{error}</p>}
          {result && !result.found && <p>{result.message || 'No matching record.'}</p>}
          {result?.found && (
            <div className="space-y-4">
              <p className={cn('rounded-lg p-3', result.verification_status === 'matched' ? 'bg-success/10' : 'bg-warning/10')}>
                {result.verification_status === 'matched' ? 'Found in an uploaded document.' : 'Possible match. Check it by hand.'} {result.note}
              </p>
              <Facts items={[
                ['Student', result.student?.full_name], ['Status', result.student?.admission_status && statusInfo(result.student.admission_status).label],
                ['Name on record', board.student_name], ['Seat number', board.seat_number], ['Mother’s name', board.mother_name],
                ['Board', board.board], ['Percentage', board.percentage], ['Marks', board.marks], ['Year', board.year], ['Result', board.result],
              ].filter(([, v]) => v)} />
              {result.student?.id && <Button asChild variant="outline" className="h-10"><Link href={`/admin/applications/${result.student.id}`}>Open student</Link></Button>}
            </div>
          )}
        </div>
      </DialogContent>
    </Dialog>
  )
}

function DocumentReview() {
  const [view, setView] = useState(VIEWS[0].value)
  const [selectedId, setSelectedId] = useState(null)
  const [lookup, setLookup] = useState(false)
  const list = usePaged(useCallback((page) => adminApi.allDocuments({ status: view, ...page }), [view]))
  const selected = list.items.find((d) => d.id === selectedId)

  // Take the decided document off the list and move to the next one.
  const decided = (doc) => {
    const i = list.items.findIndex((d) => d.id === doc.id)
    const next = list.items[i + 1] || list.items[i - 1]
    list.setItems((items) => items.filter((d) => d.id !== doc.id))
    setSelectedId(next?.id || null)
    mutate(CACHE_KEYS.verificationQueueCount)
  }

  return (
    <>
      <PageHeader title="Document review" description="Check each document against what was read from it. Verifying here is final.">
        <Button variant="outline" className="h-10" onClick={() => setLookup(true)}><Search className="mr-2 h-4 w-4" /> Find a board result</Button>
      </PageHeader>
      <div className="mb-4"><FilterTabs label="Show" value={view} options={VIEWS} onChange={(v) => { setView(v); setSelectedId(null) }} /></div>

      {list.error && <ErrorState message={list.error} onRetry={list.reload} />}
      {list.loading && !list.items.length ? <ListSkeleton /> : !list.error && (
        !list.items.length ? (
          <div className="rounded-xl border border-border bg-card"><EmptyState title={view === VIEWS[0].value ? 'All caught up' : 'Nothing here'}>{view === VIEWS[0].value && 'New documents appear here as students upload them.'}</EmptyState></div>
        ) : (
          <div className="grid items-start gap-6 lg:grid-cols-[320px_minmax(0,1fr)]">
            <div className={cn('overflow-hidden rounded-xl border border-border bg-card lg:sticky lg:top-0 lg:max-h-[calc(100dvh-8rem)] lg:overflow-y-auto', selected && 'hidden lg:block')}>
              <ul className="divide-y divide-border">
                {list.items.map((doc) => (
                  <li key={doc.id}>
                    <button
                      type="button"
                      aria-current={doc.id === selectedId ? 'true' : undefined}
                      onClick={() => setSelectedId(doc.id)}
                      className={cn('w-full px-4 py-3 text-left transition-colors', doc.id === selectedId ? 'bg-primary/10' : 'hover:bg-accent')}
                    >
                      <span className="block truncate font-medium">{doc.student?.full_name || 'Unknown student'}</span>
                      <span className="block truncate text-muted-foreground">{title(doc)} · {formatRelativeTime(doc.created_at)}</span>
                    </button>
                  </li>
                ))}
              </ul>
              <LoadMore list={list} />
            </div>
            {selected ? <Review key={selected.id} doc={selected} onDecided={decided} onBack={() => setSelectedId(null)} /> : (
              <div className="hidden rounded-xl border border-dashed border-border lg:block"><EmptyState title="Choose a document to review" /></div>
            )}
          </div>
        )
      )}
      {lookup && <BoardLookup onClose={() => setLookup(false)} />}
    </>
  )
}

function DocumentsPage() {
  return <AppShell><DocumentReview /></AppShell>
}

export default withAdminRoute(DocumentsPage)
