'use client'

import { Suspense, useCallback, useEffect, useMemo, useState } from 'react'
import Link from 'next/link'
import { useRouter, useSearchParams } from 'next/navigation'
import { MessageSquare } from 'lucide-react'
import AppShell from '@/components/AppShell'
import AssistantPanel from '@/components/application/AssistantPanel'
import DetailsStep from '@/components/application/DetailsStep'
import DocumentsStep from '@/components/application/DocumentsStep'
import { ALL_FIELDS, DOCUMENTS, REQUIRED_COUNT, isRead, missingFields } from '@/components/application/fields'
import { Button } from '@/components/ui/button'
import { useToast } from '@/components/ui/Toast'
import { ErrorState, ListSkeleton, NextStep, PageHeader, nextStepButton } from '@/components/shared'
import { admission as admissionApi, documents as docsApi } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { withStudentRoute } from '@/lib/protected-route'
import { useSocketEvents } from '@/lib/socket'
import { cn } from '@/lib/utils'

const EMPTY = new Set()

function ApplicationFlow() {
  const { user } = useAuth()
  const { addToast } = useToast()
  const router = useRouter()
  const step = ['details', '2', '3'].includes(useSearchParams().get('step')) ? 'details' : 'documents'

  const [docs, setDocs] = useState([])
  const [saved, setSaved] = useState(null)
  const [edits, setEdits] = useState({})
  const [fresh, setFresh] = useState(EMPTY)
  const [errors, setErrors] = useState({})
  const [loadError, setLoadError] = useState(null)
  const [uploading, setUploading] = useState(null)
  const [jobProgress, setJobProgress] = useState({})
  const [working, setWorking] = useState(false)
  const [justSaved, setJustSaved] = useState(false)
  const [chatOpen, setChatOpen] = useState(false)

  const form = useMemo(() => ({ ...saved, ...edits }), [saved, edits])
  const dirty = Object.keys(edits).length > 0
  const missing = missingFields(form)
  const uploaded = DOCUMENTS.filter((t) => docs.some((d) => d.document_type === t.key)).length

  const goTo = (next) => {
    router.push(`/admission?step=${next}`)
  }

  const reloadDocs = useCallback(() => docsApi.listMine().then(setDocs), [])

  const load = useCallback(async () => {
    setLoadError(null)
    try {
      const [application] = await Promise.all([admissionApi.getApplication(), reloadDocs()])
      setSaved(application)
    } catch (e) {
      setLoadError(e.message || 'Your application could not be loaded.')
    }
  }, [reloadDocs])

  useEffect(() => { load() }, [load]) // eslint-disable-line react-hooks/set-state-in-effect

  // Live progress, with a slow poll in case the socket is down.
  const onProgress = useCallback((p) => {
    if (!p?.document_id) return
    setJobProgress((prev) => ({ ...prev, [p.document_id]: p }))
    if (['completed', 'failed'].includes(p.status)) reloadDocs().catch(() => {})
  }, [reloadDocs])
  useSocketEvents({ document_job_progress: onProgress })

  const reading = docs.some((d) => d.status === 'processing')
  useEffect(() => {
    if (!reading) return
    const timer = setInterval(() => reloadDocs().catch(() => {}), 5000)
    return () => clearInterval(timer)
  }, [reading, reloadDocs])

  useEffect(() => {
    if (!dirty) return
    const warn = (e) => e.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty])

  /** Runs an action, reports a failure, refreshes the list. Resolves to success. */
  const attempt = async (fn, failure, success) => {
    try {
      await fn()
      if (success) addToast(success, 'success')
      return true
    } catch (e) {
      addToast(`${failure} ${e.message || ''}`.trim(), 'error')
      return false
    } finally {
      await reloadDocs().catch(() => {})
    }
  }

  const documentActions = {
    // The server replaces the old file only once the new one is accepted.
    upload: async (type, file) => {
      setUploading(type)
      await attempt(async () => {
        const body = new FormData()
        body.append('file', file)
        body.append('document_type', type)
        const doc = await docsApi.upload(body)
        await docsApi.startExtraction([doc.id])
      }, 'The upload did not finish.')
      setUploading(null)
    },
    retry: (doc) => attempt(() => docsApi.startExtraction([doc.id]), 'We could not start reading this document.'),
    remove: (doc) => attempt(() => docsApi.deleteDocument(doc.id), 'The document was not deleted.', 'Document deleted.'),
    clear: () => attempt(() => docsApi.clearAll(), 'Your documents were not deleted.', 'All documents deleted.'),
    retype: (doc, type) => attempt(() => docsApi.changeType(doc.id, type), 'The type was not changed.', 'Document type changed.'),
    view: async (doc) => {
      // Open the tab during the click, or the browser blocks it as a pop-up.
      const tab = window.open('', '_blank')
      try {
        const url = URL.createObjectURL(await docsApi.viewFileBlob(doc.id))
        if (tab) tab.location = url
        else window.location.assign(url)
        setTimeout(() => URL.revokeObjectURL(url), 60000)
      } catch (e) {
        tab?.close()
        addToast(`The document could not be opened. ${e.message || ''}`, 'error')
      }
    },
  }

  const applyServerFill = (application, keys) => {
    setSaved(application)
    if (!keys.length) return
    setFresh((prev) => new Set([...prev, ...keys]))
    // What the server just filled replaces an unsaved edit of the same field.
    setEdits((prev) => Object.fromEntries(Object.entries(prev).filter(([k]) => !keys.includes(k))))
  }

  const fillFromDocuments = async () => {
    setWorking(true)
    try {
      const res = await admissionApi.autoFill()
      const keys = res.auto_filled_fields.filter((k) => ALL_FIELDS.some((f) => f.key === k) && !(k in edits))
      setSaved(res.application)
      setFresh((prev) => new Set([...prev, ...keys]))
      addToast(keys.length ? `${keys.length} ${keys.length === 1 ? 'detail' : 'details'} filled from your documents.` : 'Nothing new to fill from your documents.', keys.length ? 'success' : 'info')
    } catch (e) {
      addToast(`Your details could not be filled from documents. ${e.message || ''}`, 'error')
    } finally {
      setWorking(false)
    }
  }

  const continueToDetails = async () => {
    if (docs.some(isRead) && missing.length) await fillFromDocuments()
    goTo('details')
  }

  const change = (key, value) => {
    setJustSaved(false)
    setEdits((prev) => ({ ...prev, [key]: value }))
    setErrors((prev) => ({ ...prev, [key]: undefined }))
    setFresh((prev) => new Set([...prev].filter((k) => k !== key)))
  }

  const save = async () => {
    const found = {}
    if (!form.phone?.trim()) found.phone = 'Enter your mobile number.'
    if (edits.email !== undefined && !/^\S+@\S+\.\S+$/.test(edits.email)) found.email = 'Enter a full email address, like name@example.com.'
    // The API keeps the old value when it is sent an empty one, so say so here.
    for (const [key, value] of Object.entries(edits)) {
      if (!String(value).trim() && saved[key]) found[key] = found[key] || 'This cannot be left empty once it is filled in.'
    }
    setErrors(found)
    const first = ALL_FIELDS.find((f) => found[f.key])
    if (first) {
      document.getElementById(`field-${first.key}`)?.focus()
      return
    }
    setWorking(true)
    try {
      setSaved(await admissionApi.patchApplication(edits))
      setEdits({})
      setFresh(EMPTY)
      setJustSaved(true)
      window.scrollTo({ top: 0 })
      document.getElementById('main-content')?.scrollTo?.({ top: 0 })
    } catch (e) {
      addToast(`Your application was not saved. ${e.message || ''}`, 'error')
    } finally {
      setWorking(false)
    }
  }

  if (loadError) return <ErrorState message={loadError} onRetry={load} />
  if (!saved) return <ListSkeleton rows={7} />

  const steps = [
    { key: 'documents', label: 'Documents', note: `${uploaded} of ${DOCUMENTS.length} uploaded` },
    { key: 'details', label: 'Your details', note: missing.length ? `${missing.length} left to fill` : `All ${REQUIRED_COUNT} filled` },
  ]

  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader title="My application" description="Upload your documents, then check the details we read from them.">
        <Button variant="outline" className="h-10" onClick={() => setChatOpen(true)}>
          <MessageSquare className="mr-2 h-4 w-4" /> Fill by chatting
        </Button>
      </PageHeader>

      <nav aria-label="Application steps" className="mb-6 grid grid-cols-2 gap-2">
        {steps.map((s) => (
          <button
            key={s.key}
            type="button"
            aria-current={step === s.key ? 'step' : undefined}
            onClick={() => goTo(s.key)}
            className={cn(
              'rounded-xl border px-4 py-3 text-left transition-colors',
              step === s.key ? 'border-primary bg-primary text-primary-foreground' : 'border-border bg-card hover:bg-accent'
            )}
          >
            <span className="block font-semibold">{s.label}</span>
            <span className={cn('block text-sm', step !== s.key && 'text-muted-foreground')}>{s.note}</span>
          </button>
        ))}
      </nav>

      {step === 'documents' ? (
        <DocumentsStep
          docs={docs}
          uploading={uploading}
          jobProgress={jobProgress}
          actions={documentActions}
          onContinue={continueToDetails}
          continuing={working}
        />
      ) : (
        <div className="space-y-6">
          {justSaved && (
            <div role="status">
              <NextStep
                title={missing.length ? 'Saved so far' : uploaded < DOCUMENTS.length ? 'Details saved' : 'Your application is ready for review'}
                action={
                  missing.length ? null
                    : uploaded < DOCUMENTS.length
                      ? <button type="button" className={nextStepButton} onClick={() => goTo('documents')}>Upload documents</button>
                      : <Link href="/dashboard" className={nextStepButton}>Go to home</Link>
                }
              >
                {missing.length
                  ? `Still empty: ${missing.map((f) => f.label.toLowerCase()).join(', ')}.`
                  : uploaded < DOCUMENTS.length
                    ? `${DOCUMENTS.length - uploaded} of your documents are still missing.`
                    : 'The admissions office checks your documents next. We will notify you if anything needs fixing.'}
              </NextStep>
            </div>
          )}
          {docs.some(isRead) && missing.length > 0 && (
            <Button variant="outline" className="h-10" onClick={fillFromDocuments} disabled={working}>Fill empty details from documents</Button>
          )}
          <DetailsStep
            form={form}
            errors={errors}
            fresh={fresh}
            dirty={dirty}
            saving={working}
            onChange={change}
            onSave={save}
            onBack={() => goTo('documents')}
          />
        </div>
      )}

      <AssistantPanel open={chatOpen} onOpenChange={setChatOpen} userId={user?.id} form={form} onUpdate={applyServerFill} />
    </div>
  )
}

function AdmissionPage() {
  return (
    <AppShell>
      <Suspense fallback={<ListSkeleton rows={7} />}>
        <ApplicationFlow />
      </Suspense>
    </AppShell>
  )
}

export default withStudentRoute(AdmissionPage)
