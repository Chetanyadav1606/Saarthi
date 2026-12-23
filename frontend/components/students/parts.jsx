'use client'

import { useState } from 'react'
import { Loader2 } from 'lucide-react'
import { FORM_SECTIONS, isRead, readValues } from '@/components/application/fields'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Textarea } from '@/components/ui/textarea'
import { useToast } from '@/components/ui/Toast'
import { EmptyState, Panel, StatusBadge } from '@/components/shared'
import { download, openInTab } from '@/lib/files'
import { humanize } from '@/lib/status'
import { formatDate } from '@/lib/time'

/** Label and value pairs. Items: [label, value]. */
export function Facts({ items, className = 'grid gap-x-8 gap-y-4 sm:grid-cols-2' }) {
  return (
    <dl className={className}>
      {items.map(([label, value]) => (
        <div key={label} className="min-w-0">
          <dt className="text-muted-foreground">{label}</dt>
          <dd className={value ? 'break-words font-medium' : 'text-muted-foreground'}>{value || 'Not given'}</dd>
        </div>
      ))}
    </dl>
  )
}

/** The application form as the student filled it, in the same order they see it. */
export function ApplicationDetails({ application }) {
  if (!application) {
    return <Panel><EmptyState title="No application yet">This student has not started their form.</EmptyState></Panel>
  }
  return FORM_SECTIONS.map((section) => (
    <Panel key={section.title} title={section.title}>
      <Facts items={[
        ...section.fields.map((f) => [f.label, application[f.key]]),
        ...(section.title === 'Personal' ? [['Aadhaar', application.aadhaar_masked]] : []),
      ]} />
    </Panel>
  ))
}

/** A mentor's rejection sets the document's own status and reason instead. */
export const isRecommended = (doc) => doc.status !== 'rejected' && doc.verification_details?.mentor_review?.recommendation === 'verified'

/** The mentor's recommendation. It is advice; only an admin verifies. */
export function MentorAdvice({ doc }) {
  if (!isRecommended(doc)) return null
  const { by_name: name, at } = doc.verification_details.mentor_review
  return (
    <p className="mt-2 text-muted-foreground">
      <Badge variant="success" className="mr-2">Mentor recommends</Badge>
      {[name, formatDate(at)].filter(Boolean).join(', ')}
    </p>
  )
}

export function ReadValues({ doc }) {
  const rows = isRead(doc) || doc.extracted_fields ? readValues(doc.extracted_fields) : []
  if (!rows.length) return <p className="text-muted-foreground">Nothing could be read from this file.</p>
  return (
    <dl className="grid gap-x-8 gap-y-3 sm:grid-cols-2">
      {rows.map((r) => (
        <div key={r.id} className="min-w-0">
          <dt className="text-sm text-muted-foreground">{r.label}</dt>
          <dd className="break-words">{r.value}</dd>
          {r.warning && <dd className="text-sm text-warning">{r.warning}</dd>}
        </div>
      ))}
    </dl>
  )
}

/** `getFile(doc)` returns the file; `actions(doc)` returns the buttons for this role. */
export function DocumentList({ documents, getFile, actions }) {
  const { addToast } = useToast()
  const [open, setOpen] = useState(null)
  const failed = (e) => addToast(`The file could not be opened. ${e.message || ''}`, 'error')

  if (!documents?.length) return <Panel><EmptyState title="No documents yet">This student has not uploaded anything.</EmptyState></Panel>
  return (
    <Panel>
      <ul className="divide-y divide-border">
        {documents.map((doc) => (
          <li key={doc.id} className="py-5 first:pt-0 last:pb-0">
            <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="font-semibold">{doc.document_type_display || humanize(doc.document_type) || 'Document'}</h3>
                  <StatusBadge status={doc.status} />
                </div>
                <p className="mt-0.5 break-words text-muted-foreground">
                  {[doc.original_filename, formatDate(doc.created_at), doc.ocr_confidence != null && `Read with ${Math.round(doc.ocr_confidence * 100)}% confidence`].filter(Boolean).join(' · ')}
                </p>
                {doc.rejection_reason && <p className="mt-1 max-w-[70ch] whitespace-pre-line text-destructive">{doc.rejection_reason}</p>}
                {Object.entries(doc.verification_errors?.errors || {}).map(([k, v]) => (
                  <p key={k} className="text-destructive">{humanize(k)}: {typeof v === 'string' ? v : JSON.stringify(v)}</p>
                ))}
                <MentorAdvice doc={doc} />
              </div>
              <div className="flex flex-wrap gap-2">
                <Button variant="ghost" className="h-10" onClick={() => openInTab(() => getFile(doc)).catch(failed)}>View</Button>
                <Button variant="ghost" className="h-10" onClick={() => download(() => getFile(doc), doc.original_filename).catch(failed)}>Download</Button>
                {actions?.(doc)}
              </div>
            </div>
            {doc.extracted_fields && (
              <>
                <button
                  type="button"
                  aria-expanded={open === doc.id}
                  onClick={() => setOpen(open === doc.id ? null : doc.id)}
                  className="mt-2 min-h-[40px] font-medium text-primary underline-offset-4 hover:underline"
                >
                  {open === doc.id ? 'Hide what was read' : 'See what was read'}
                </button>
                {open === doc.id && <div className="mt-2 rounded-lg bg-muted/60 p-4"><ReadValues doc={doc} /></div>}
              </>
            )}
          </li>
        ))}
      </ul>
    </Panel>
  )
}

export function TaskList({ tasks }) {
  if (!tasks?.length) return <Panel><EmptyState title="No tasks">No onboarding tasks are assigned to this student.</EmptyState></Panel>
  const done = tasks.filter((t) => t.status === 'completed').length
  return (
    <Panel title={`${done} of ${tasks.length} done`}>
      <ul className="divide-y divide-border">
        {tasks.map((t) => (
          <li key={t.id} className="flex items-start justify-between gap-4 py-3 first:pt-0 last:pb-0">
            <div className="min-w-0">
              <p className="font-medium">{t.task?.title || 'Untitled task'}</p>
              {t.status !== 'completed' && t.task?.deadline && <p className="text-muted-foreground">Due {formatDate(t.task.deadline)}</p>}
            </div>
            <StatusBadge status={t.status} />
          </li>
        ))}
      </ul>
    </Panel>
  )
}

/**
 * Asks for a reason before something is turned down.
 * `onSubmit({ reason, guidance, resubmit })` does the work and may throw.
 */
export function ReasonDialog({ title, description, confirmLabel, withGuidance, children, onSubmit, onClose }) {
  const [reason, setReason] = useState('')
  const [guidance, setGuidance] = useState('')
  const [resubmit, setResubmit] = useState(true)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    if (!reason.trim()) return setError('Enter a reason. The student will see it.')
    setBusy(true)
    setError(null)
    try {
      await onSubmit({ reason: reason.trim(), guidance: guidance.trim(), resubmit })
    } catch (err) {
      setError(err.message || 'That did not work. Please try again.')
      setBusy(false)
    }
  }

  return (
    <Dialog open onOpenChange={(v) => !v && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription className="break-words">{description}</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="space-y-4">
          {children}
          <div className="space-y-1.5">
            <label htmlFor="reason" className="font-medium">What is wrong?</label>
            <Textarea id="reason" rows={3} className="text-base sm:text-sm" placeholder="For example: the photo is blurred and the marks cannot be read" value={reason} onChange={(e) => setReason(e.target.value)} aria-describedby="reason-error" />
          </div>
          {withGuidance && (
            <>
              <div className="space-y-1.5">
                <label htmlFor="guidance" className="font-medium">How can the student fix it? <span className="font-normal text-muted-foreground">(optional)</span></label>
                <Textarea id="guidance" rows={2} className="text-base sm:text-sm" value={guidance} onChange={(e) => setGuidance(e.target.value)} />
              </div>
              <label className="flex min-h-[40px] cursor-pointer items-center gap-3">
                <input type="checkbox" className="h-4 w-4 accent-primary" checked={resubmit} onChange={(e) => setResubmit(e.target.checked)} />
                Ask the student to upload it again
              </label>
            </>
          )}
          {error && <p id="reason-error" role="alert" className="text-destructive">{error}</p>}
          <DialogFooter>
            <Button type="button" variant="outline" className="h-10" onClick={onClose}>Cancel</Button>
            <Button type="submit" variant="destructive" className="h-10" disabled={busy}>
              {busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}{confirmLabel}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
