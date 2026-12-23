'use client'

import { useState } from 'react'
import { ArrowRight, Loader2, Upload } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import ConfirmDialog from '@/components/ConfirmDialog'
import { Panel, StatusBadge } from '@/components/shared'
import { cn } from '@/lib/utils'
import { DOCUMENTS, isRead, needsAttention, readValues } from './fields'

const ACCEPT = '.pdf,image/jpeg,image/png,image/webp'
const STAGES = {
  pending: 'Waiting to be read',
  preparing: 'Preparing',
  ocr_processing: 'Reading the text',
  extracting: 'Finding your details',
}

function UploadButton({ label, busy, onFile, primary, title }) {
  return (
    <label
      className={cn(
        'inline-flex h-10 cursor-pointer items-center justify-center gap-2 rounded-lg px-4 text-sm font-medium transition-colors focus-within:ring-2 focus-within:ring-ring focus-within:ring-offset-2',
        primary ? 'bg-primary text-primary-foreground hover:bg-primary/90' : 'border border-input bg-background hover:bg-accent',
        busy && 'pointer-events-none opacity-60'
      )}
    >
      {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : primary && <Upload className="h-4 w-4" />}
      {busy ? 'Uploading' : label}
      <input
        type="file"
        aria-label={`${label} ${title}`}
        accept={ACCEPT}
        disabled={busy}
        className="sr-only"
        onChange={(e) => {
          const file = e.target.files?.[0]
          e.target.value = ''
          if (file) onFile(file)
        }}
      />
    </label>
  )
}

function DocumentRow({ title, hint, doc, uploading, progress, actions, onAskDelete, onAskType }) {
  const [open, setOpen] = useState(false)
  const rows = isRead(doc) ? readValues(doc.extracted_fields) : []
  const processing = doc?.status === 'processing'
  const pct = typeof progress?.progress === 'number' ? Math.min(100, Math.max(0, progress.progress)) : null

  return (
    <li className="py-5 first:pt-0 last:pb-0">
      <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-semibold">{title}</h3>
            {doc ? <StatusBadge status={doc.status} /> : <Badge variant="secondary">Not uploaded</Badge>}
          </div>
          <p className="mt-1 break-words text-muted-foreground">{doc ? doc.original_filename : hint}</p>
          {processing && (
            <p role="status" className="mt-1 flex items-center gap-2 text-primary">
              <Loader2 className="h-4 w-4 animate-spin" />
              {STAGES[progress?.stage] || 'Reading your document'}{pct != null && ` (${Math.round(pct)}%)`}
            </p>
          )}
          {needsAttention(doc) && (
            <p className="mt-1 max-w-[70ch] text-destructive">
              {doc.rejection_reason || (doc.status === 'rejected' ? 'This document was not accepted. Please upload it again.' : 'We could not read this file. Try again or upload a clearer copy.')}
            </p>
          )}
        </div>

        <div className="flex flex-wrap gap-2">
          {onAskType && doc && !processing && doc.status !== 'verified' && (
            <Button variant="ghost" className="h-10" onClick={() => onAskType(doc)}>Wrong type?</Button>
          )}
          {doc && <Button variant="ghost" className="h-10" onClick={() => actions.view(doc)}>View</Button>}
          {doc && !processing && (
            <Button variant="ghost" className="h-10 text-destructive hover:text-destructive" onClick={() => onAskDelete(doc)}>Delete</Button>
          )}
          {['uploaded', 'failed'].includes(doc?.status) && (
            <Button variant="outline" className="h-10" onClick={() => actions.retry(doc)}>{doc.status === 'failed' ? 'Try again' : 'Read now'}</Button>
          )}
          {actions.upload && !processing && (
            <UploadButton
              title={title}
              label={doc ? 'Replace' : 'Upload'}
              primary={!doc || needsAttention(doc)}
              busy={uploading}
              onFile={actions.upload}
            />
          )}
        </div>
      </div>

      {rows.length > 0 && (
        <div className="mt-3">
          <button
            type="button"
            aria-expanded={open}
            onClick={() => setOpen((v) => !v)}
            className="min-h-[40px] font-medium text-primary underline-offset-4 hover:underline"
          >
            {open ? 'Hide what we read' : `See what we read (${rows.length})`}
          </button>
          {open && (
            <dl className="mt-2 grid gap-x-8 gap-y-3 rounded-lg bg-muted/60 p-4 sm:grid-cols-2">
              {rows.map((r) => (
                <div key={r.id} className="min-w-0">
                  <dt className="text-sm text-muted-foreground">{r.label}</dt>
                  <dd className="break-words">{r.value}</dd>
                  {r.warning && <dd className="text-sm text-warning">{r.warning}</dd>}
                </div>
              ))}
            </dl>
          )}
        </div>
      )}
    </li>
  )
}

export default function DocumentsStep({ docs, uploading, jobProgress, actions, onContinue, continuing }) {
  const [toDelete, setToDelete] = useState(null) // a document, or 'all'
  const [toRetype, setToRetype] = useState(null)
  const [busy, setBusy] = useState(false)

  const known = new Set(DOCUMENTS.map((d) => d.key))
  const others = docs.filter((d) => !known.has(d.document_type))
  const reading = docs.some((d) => d.status === 'processing')

  const confirmDelete = async () => {
    setBusy(true)
    const ok = toDelete === 'all' ? await actions.clear() : await actions.remove(toDelete)
    setBusy(false)
    if (ok) setToDelete(null)
  }

  return (
    <div className="space-y-6">
      <Panel
        title="Your documents"
        action={docs.length > 1 && (
          <Button variant="ghost" className="text-destructive hover:text-destructive" onClick={() => setToDelete('all')}>Delete all</Button>
        )}
      >
        <p className="mb-5 max-w-[70ch] text-muted-foreground">
          PDF or a clear photo, up to 10 MB each. We read each one and use it to fill in your form.
        </p>
        <ul className="divide-y divide-border">
          {DOCUMENTS.map((type) => {
            const doc = docs.find((d) => d.document_type === type.key)
            return (
              <DocumentRow
                key={type.key}
                title={type.label}
                hint={type.hint}
                doc={doc}
                uploading={uploading === type.key}
                progress={jobProgress[doc?.id]}
                actions={{ ...actions, upload: (file) => actions.upload(type.key, file) }}
                onAskDelete={setToDelete}
                onAskType={setToRetype}
              />
            )
          })}
          {others.map((doc) => (
            <DocumentRow
              key={doc.id}
              title={doc.document_type_display || 'Unsorted document'}
              doc={doc}
              progress={jobProgress[doc.id]}
              actions={{ ...actions, upload: null }}
              onAskDelete={setToDelete}
              onAskType={setToRetype}
            />
          ))}
        </ul>
      </Panel>

      <div className="flex flex-col items-start gap-3 sm:flex-row sm:items-center sm:justify-end">
        {reading && <p className="text-muted-foreground">You can continue while we read your documents.</p>}
        <Button size="lg" onClick={onContinue} disabled={continuing}>
          {continuing && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
          Continue to your details <ArrowRight className="ml-2 h-4 w-4" />
        </Button>
      </div>

      <ConfirmDialog
        open={!!toDelete}
        onOpenChange={(v) => !v && setToDelete(null)}
        title={toDelete === 'all' ? 'Delete all your documents?' : 'Delete this document?'}
        message={
          toDelete === 'all'
            ? 'Every file you uploaded will be removed, including any that are already verified. You will have to upload them again.'
            : toDelete?.status === 'verified'
              ? 'This document is already verified. If you delete it, you will have to upload it again and wait for a new check.'
              : 'You will have to upload it again.'
        }
        confirmLabel={toDelete === 'all' ? 'Delete all' : 'Delete'}
        loading={busy}
        onConfirm={confirmDelete}
      />

      <Dialog open={!!toRetype} onOpenChange={(v) => !v && setToRetype(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>What is this document?</DialogTitle>
            <DialogDescription className="break-words">{toRetype?.original_filename}</DialogDescription>
          </DialogHeader>
          <div className="space-y-2">
            {DOCUMENTS.filter((d) => d.key !== toRetype?.document_type).map((d) => (
              <Button
                key={d.key}
                variant="outline"
                className="h-11 w-full justify-start"
                onClick={async () => { if (await actions.retype(toRetype, d.key)) setToRetype(null) }}
              >
                {d.label}
              </Button>
            ))}
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}
