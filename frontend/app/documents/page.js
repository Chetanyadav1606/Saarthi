'use client'
import { withStudentRoute } from '@/lib/protected-route'

import { useState, useEffect, useCallback, useRef } from 'react'
import { useRouter } from 'next/navigation'
import AppShell from '@/components/AppShell'
import { useAuth } from '@/lib/auth'
import { useSocketEvents } from '@/lib/socket'
import { api, documents as docsApi, admission as admissionApi } from '@/lib/api'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from '@/components/ui/dialog'
import { useToast } from '@/components/ui/Toast'
import { motion, AnimatePresence } from 'framer-motion'
import {
  FileText, Upload, CheckCircle, XCircle, Clock, Loader2,
  AlertCircle, Eye, Shield, ChevronDown, ChevronUp,
  Fingerprint, GraduationCap, Building2, Award, BookOpen,
  Zap, ArrowRight, RotateCcw, Download,
  Sparkles, FileCheck, Send, Edit3, RefreshCw, Trash2, Cpu
} from 'lucide-react'

/* -- Constants -- */

const STEPS = [
  { id: 1, label: 'Upload Documents', icon: Upload, description: 'Upload your admission PDFs' },
  { id: 2, label: 'Review & Verify', icon: FileCheck, description: 'Check extracted data' },
  { id: 3, label: 'Submit Draft', icon: Send, description: 'Finalize your profile' },
]

const REQUIRED_DOCS = [
  {
    key: 'aadhaar',
    label: 'Aadhaar Card',
    description: 'Government issued identity proof',
    icon: Fingerprint,
    mandatory: false,
    extractedFields: ['Name', 'Gender', 'Address', 'Date of Birth'],
  },
  {
    key: 'ssc_leaving_certificate',
    label: 'School Leaving Certificate',
    description: 'School LC / Transfer Certificate from last school',
    icon: BookOpen,
    mandatory: false,
    extractedFields: ["Mother's Name", 'Caste', 'Last School Attended'],
  },
  {
    key: 'hsc_leaving_certificate',
    label: 'College Leaving Certificate',
    description: 'Junior College / HSC Leaving Certificate',
    icon: Building2,
    mandatory: false,
    extractedFields: ['Last School Attended'],
  },
  {
    key: 'ssc_marksheet',
    label: 'SSC Result',
    description: '10th Board Examination Result',
    icon: Award,
    mandatory: false,
    extractedFields: ['Percentage', 'Total Marks', 'Exam Year'],
  },
  {
    key: 'hsc_marksheet',
    label: 'HSC Result',
    description: '12th Board Examination Result',
    icon: GraduationCap,
    mandatory: false,
    extractedFields: ['Percentage', 'Total Marks', 'Exam Year'],
  },
]

const STATUS_CONFIG = {
  waiting_for_upload: { label: 'Waiting For Upload', color: 'text-slate-500 bg-slate-100 dark:bg-slate-500/10', icon: Clock, pulse: false },
  uploaded: { label: 'Uploaded', color: 'text-blue-600 bg-blue-100 dark:bg-blue-500/10', icon: Upload, pulse: false },
  ready: { label: 'Ready', color: 'text-cyan-600 bg-cyan-100 dark:bg-cyan-500/10', icon: CheckCircle, pulse: false },
  processing: { label: 'Processing', color: 'text-amber-600 bg-amber-100 dark:bg-amber-500/10', icon: Loader2, pulse: true },
  ocr_completed: { label: 'OCR Completed', color: 'text-indigo-600 bg-indigo-100 dark:bg-indigo-500/10', icon: FileText, pulse: false },
  extraction_completed: { label: 'Extraction Completed', color: 'text-emerald-600 bg-emerald-100 dark:bg-emerald-500/10', icon: Sparkles, pulse: false },
  failed: { label: 'Failed', color: 'text-red-600 bg-red-100 dark:bg-red-500/10', icon: XCircle, pulse: false },
  verified: { label: 'Verified', color: 'text-emerald-600 bg-emerald-100 dark:bg-emerald-500/10', icon: CheckCircle, pulse: false },
  rejected: { label: 'Rejected', color: 'text-red-600 bg-red-100 dark:bg-red-500/10', icon: XCircle, pulse: false },
}

const DOC_TYPE_OPTIONS = [
  { value: 'aadhaar', label: 'Aadhaar Card' },
  { value: 'ssc_leaving_certificate', label: 'School Leaving Certificate' },
  { value: 'hsc_leaving_certificate', label: 'College Leaving Certificate' },
  { value: 'ssc_marksheet', label: 'SSC Result' },
  { value: 'hsc_marksheet', label: 'HSC Result' },
]

const STAGE_LABELS = {
  pending: 'Queued',
  preparing: 'Preparing',
  ocr_processing: 'Running OCR',
  extracting: 'Extracting Fields',
  completed: 'Extraction Completed',
  failed: 'Extraction Failed',
}

/* -- Main Component -- */

function DocumentsPage() {
  return <AppShell><DocumentsContent /></AppShell>
}

function DocumentsContent() {
  const { user } = useAuth()
  const { addToast } = useToast()
  const [currentStep, setCurrentStep] = useState(1)
  const [docs, setDocs] = useState([])
  const [loading, setLoading] = useState(true)
  const [uploading, setUploading] = useState(null) // which doc key is uploading
  const [extracting, setExtracting] = useState(false)
  const [extractionResults, setExtractionResults] = useState(null)
  const [editedFields, setEditedFields] = useState({})
  const [profile, setProfile] = useState(null)
  const [profileLoading, setProfileLoading] = useState(false)
  const [fetchError, setFetchError] = useState(null)
  const [changeTypeModal, setChangeTypeModal] = useState(null) // doc id
  const [jobProgress, setJobProgress] = useState({})

  const fetchDocs = useCallback(async () => {
    try {
      setFetchError(null)
      const docsList = await docsApi.listMine()
      setDocs(docsList)
    } catch (err) {
      console.error(err)
      setFetchError('Could not load documents. Make sure the backend server is running.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { fetchDocs() }, [fetchDocs]) // eslint-disable-line react-hooks/set-state-in-effect

  const handleJobProgress = useCallback((payload) => {
    if (!payload || !payload.document_id) return
    setJobProgress((prev) => ({
      ...prev,
      [payload.document_id]: payload,
    }))
    if (payload.status === 'completed' || payload.status === 'failed') {
      fetchDocs()
    }
  }, [fetchDocs])

  useSocketEvents({
    document_job_progress: handleJobProgress,
  })

  const handleRetryDocument = async (docId) => {
    try {
      await docsApi.startExtraction([docId])
      addToast('Extraction re-queued for document.', 'info')
      await fetchDocs()
    } catch (err) {
      addToast(err.message || 'Failed to retry extraction.', 'error')
    }
  }

  const autoTriggeredRef = useRef(false)

  // Map uploaded docs to their types
  const getDocForType = (typeKey) => {
    return docs.find(d => d.document_type === typeKey)
  }

  const getDocStatus = (typeKey) => {
    const doc = getDocForType(typeKey)
    if (!doc) return 'waiting_for_upload'
    return doc.status
  }

  const allDocsUploaded = REQUIRED_DOCS.every(rd => {
    const doc = getDocForType(rd.key)
    return doc != null
  })

  const allDocsExtracted = REQUIRED_DOCS.every(rd => {
    const doc = getDocForType(rd.key)
    return doc && (doc.status === 'extraction_completed' || doc.status === 'verified')
  })

  const uploadedCount = REQUIRED_DOCS.filter(rd => getDocForType(rd.key)).length

  /* -- Upload Handler -- */
  const handleUpload = async (e, docTypeKey) => {
    const file = e.target.files?.[0]
    if (!file) return
    setUploading(docTypeKey)
    try {
      const formData = new FormData()
      formData.append('file', file)
      formData.append('document_type', docTypeKey)
      await docsApi.upload(formData)
      await fetchDocs()
    } catch (err) {
      addToast(err.message || 'Upload failed. Please try again.', 'error')
    } finally {
      setUploading(null)
      e.target.value = ''
    }
  }

  /* -- Start Extraction -- */
  const handleStartExtraction = async () => {
    setExtracting(true)
    setExtractionResults(null)
    try {
      const res = await docsApi.startExtraction()
      setExtractionResults(res)
      if (res?.total_queued > 0) {
        addToast(res.message || `Started extraction for ${res.total_queued} document(s).`, 'info')
      } else {
        addToast(res?.message || 'No pending documents to extract.', 'info')
      }
      await fetchDocs()
    } catch (err) {
      addToast(err.message || 'Extraction failed.', 'error')
    } finally {
      setExtracting(false)
    }
  }

  /* -- View Document -- */
  const handleView = async (docId) => {
    try {
      const blob = await docsApi.viewFileBlob(docId)
      const url = URL.createObjectURL(blob)
      window.open(url, '_blank')
    } catch (e) {
      addToast(`Could not view document: ${e.message}`, 'error')
    }
  }

  /* -- Delete Document -- */
  const handleDelete = async (docId) => {
    try {
      await docsApi.deleteDocument(docId)
      await fetchDocs()
      addToast('Document deleted successfully', 'success')
    } catch (e) {
      addToast(`Could not delete: ${e.message}`, 'error')
    }
  }

  /* -- Change Type -- */
  const handleChangeType = async (docId, newType) => {
    try {
      await docsApi.changeType(docId, newType)
      await fetchDocs()
      setChangeTypeModal(null)
    } catch (err) {
      addToast(err.message || 'Failed to change document type.', 'error')
    }
  }

  /* -- Clear All Documents -- */
  const [confirmClear, setConfirmClear] = useState(false)
  const handleClearDocuments = async () => {
    try {
      await docsApi.clearAll()
      setDocs([])
      setEditedFields({})
      setProfile(null)
      setExtractionResults(null)
      setCurrentStep(1)
      autoTriggeredRef.current = false
      addToast('All documents cleared successfully.', 'success')
    } catch (err) {
      addToast(err.message || 'Failed to clear documents.', 'error')
    }
    setConfirmClear(false)
  }

  // Auto-trigger extraction when all docs uploaded
  useEffect(() => {
    if (allDocsUploaded && !extracting && uploadedCount > 0 && !autoTriggeredRef.current) {
      autoTriggeredRef.current = true
      handleStartExtraction()
    }
  })

  /* -- Generate Profile -- */
  const handleGenerateProfile = async () => {
    setProfileLoading(true)
    try {
      const res = await docsApi.generateProfile()
      setProfile(res)
    } catch (err) {
      addToast(err.message || 'Failed to generate profile.', 'error')
    } finally {
      setProfileLoading(false)
    }
  }

  /* -- Field Edit -- */
  const handleFieldChange = (docId, fieldKey, newValue) => {
    setEditedFields(prev => ({
      ...prev,
      [docId]: {
        ...(prev[docId] || {}),
        [fieldKey]: newValue,
      }
    }))
  }

  if (loading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-64" />
        <div className="grid gap-4 md:grid-cols-3">
          {[...Array(3)].map((_, i) => <Skeleton key={i} className="h-12 rounded-xl" />)}
        </div>
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {[...Array(5)].map((_, i) => <Skeleton key={i} className="h-48 rounded-2xl" />)}
        </div>
      </div>
    )
  }

  return (
    <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      {/* -- Page Header -- */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5 mb-1">
            <div className="h-9 w-9 rounded-xl bg-primary flex items-center justify-center shadow-lg shadow-primary/20">
              <FileText className="w-4.5 h-4.5 text-primary-foreground" />
            </div>
            <h1 className="text-2xl sm:text-3xl font-bold text-primary">
              Admission Portal
            </h1>
          </div>
          <p className="text-muted-foreground text-sm">Upload documents, extract data, and submit your admission profile</p>
        </div>
      </div>

      {/* -- Error Banner -- */}
      {fetchError && (
        <div className="p-3 rounded-xl bg-red-50 dark:bg-red-950/20 border border-red-200 dark:border-red-800/50 flex items-start gap-2.5">
          <AlertCircle className="w-4 h-4 text-red-500 flex-shrink-0 mt-0.5" />
          <div className="flex-1">
            <p className="text-xs font-medium text-red-700 dark:text-red-300">{fetchError}</p>
          </div>
          <button onClick={fetchDocs} className="text-xs text-red-600 hover:text-red-800 dark:text-red-400 underline">Retry</button>
        </div>
      )}

      {/* -- Step Indicator -- */}
      <StepIndicator steps={STEPS} current={currentStep} onStepClick={setCurrentStep} allDocsExtracted={allDocsExtracted} />

      {/* -- Step Content -- */}
      <AnimatePresence mode="wait">
        {currentStep === 1 && (
          <motion.div key="step1" initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -20 }} transition={{ duration: 0.2 }}>
            <UploadStep
              docs={docs}
              getDocForType={getDocForType}
              getDocStatus={getDocStatus}
              uploading={uploading}
              extracting={extracting}
              extractionResults={extractionResults}
              allDocsUploaded={allDocsUploaded}
              uploadedCount={uploadedCount}
              handleUpload={handleUpload}
              handleStartExtraction={handleStartExtraction}
              handleView={handleView}
              handleDelete={handleDelete}
              setChangeTypeModal={setChangeTypeModal}
              onNextStep={() => setCurrentStep(2)}
              allDocsExtracted={allDocsExtracted}
              confirmClear={confirmClear}
              setConfirmClear={setConfirmClear}
              handleClearDocuments={handleClearDocuments}
              jobProgress={jobProgress}
              handleRetryDocument={handleRetryDocument}
            />
          </motion.div>
        )}
        {currentStep === 2 && (
          <motion.div key="step2" initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -20 }} transition={{ duration: 0.2 }}>
            <ReviewStep
              docs={docs}
              editedFields={editedFields}
              handleFieldChange={handleFieldChange}
              onNextStep={() => { setCurrentStep(3); handleGenerateProfile() }}
            />
          </motion.div>
        )}
        {currentStep === 3 && (
          <motion.div key="step3" initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -20 }} transition={{ duration: 0.2 }}>
            <SubmitStep
              profile={profile}
              profileLoading={profileLoading}
              onRegenerate={handleGenerateProfile}
            />
          </motion.div>
        )}
      </AnimatePresence>

      {/* -- Change Type Modal -- */}
      <Dialog open={!!changeTypeModal} onOpenChange={() => setChangeTypeModal(null)}>
        <DialogContent aria-describedby={undefined}>
          <DialogHeader>
            <DialogTitle>Change Document Type</DialogTitle>
            <DialogDescription>Select the correct document type for this file.</DialogDescription>
          </DialogHeader>
          <div className="space-y-2 mt-2">
            {DOC_TYPE_OPTIONS.map(opt => (
              <button
                key={opt.value}
                className="w-full text-left p-3 rounded-lg border border-border hover:bg-accent/50 hover:border-primary/30 transition-all text-sm font-medium"
                onClick={() => handleChangeType(changeTypeModal, opt.value)}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </DialogContent>
      </Dialog>
    </motion.div>
  )
}

/* -- Step Indicator -- */

function StepIndicator({ steps, current, onStepClick, allDocsExtracted }) {
  return (
    <div className="relative">
      <div className="flex items-center justify-between bg-card border border-border rounded-2xl p-2 gap-1">
        {steps.map((step, idx) => {
          const isActive = current === step.id
          const isCompleted = current > step.id
          const isClickable = step.id <= current || step.id === 2
          const Icon = step.icon

          return (
            <button
              key={step.id}
              onClick={() => isClickable && onStepClick(step.id)}
              disabled={!isClickable}
              className={`
                flex-1 flex items-center gap-2.5 px-4 py-3 rounded-xl transition-all duration-300
                ${isActive
                  ? 'bg-primary text-primary-foreground shadow-lg shadow-primary/25'
                  : isCompleted
                    ? 'bg-emerald-50 dark:bg-emerald-500/10 text-emerald-700 dark:text-emerald-400'
                    : 'text-muted-foreground hover:bg-accent/50'}
                ${!isClickable ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'}
              `}
            >
              <div className={`
                h-8 w-8 rounded-lg flex items-center justify-center flex-shrink-0
                ${isActive ? 'bg-white/20' : isCompleted ? 'bg-emerald-200/50 dark:bg-emerald-500/20' : 'bg-accent'}
              `}>
                {isCompleted ? (
                  <CheckCircle className="w-4 h-4" />
                ) : (
                  <Icon className="w-4 h-4" />
                )}
              </div>
              <div className="text-left min-w-0">
                <p className="text-xs font-bold tracking-tight truncate">Step {step.id}</p>
                <p className={`text-[10px] truncate ${isActive ? 'text-white/80' : 'text-muted-foreground'}`}>
                  {step.label}
                </p>
              </div>
            </button>
          )
        })}
      </div>
    </div>
  )
}

/* -- STEP 1: Upload -- */

function UploadStep({
  docs, getDocForType, getDocStatus, uploading, extracting, extractionResults,
  allDocsUploaded, uploadedCount, handleUpload, handleStartExtraction,
  handleView, handleDelete, setChangeTypeModal, onNextStep, allDocsExtracted,
  confirmClear, setConfirmClear, handleClearDocuments,
  jobProgress = {}, handleRetryDocument,
}) {
  return (
    <div className="space-y-6">
      {/* Progress Bar */}
      <Card className="border-dashed border-2 border-indigo-200 dark:border-indigo-800/50 bg-card">
        <CardContent className="p-5">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-indigo-500" />
              <span className="text-sm font-semibold text-foreground">Upload Progress</span>
            </div>
            <span className="text-sm font-bold text-indigo-600 dark:text-indigo-400">
              {uploadedCount} / {REQUIRED_DOCS.length}
            </span>
          </div>
          <div className="w-full h-3 rounded-full bg-indigo-100 dark:bg-indigo-900/30 overflow-hidden">
            <motion.div
              className="h-full rounded-full bg-primary"
              initial={{ width: 0 }}
              animate={{ width: `${(uploadedCount / REQUIRED_DOCS.length) * 100}%` }}
              transition={{ duration: 0.5, ease: 'easeOut' }}
            />
          </div>
          <p className="text-xs text-muted-foreground mt-2">
            {allDocsUploaded
              ? 'All documents uploaded! Click "Start Extraction" to begin OCR processing.'
              : `Uploaded ${uploadedCount} of ${REQUIRED_DOCS.length}. Start extraction anytime.`}
          </p>
        </CardContent>
      </Card>

      {/* Document Cards Grid */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {REQUIRED_DOCS.map((docDef) => {
          const uploadedDoc = getDocForType(docDef.key)
          const docProg = uploadedDoc ? jobProgress[uploadedDoc.id] : null
          const isProcessing = (uploadedDoc?.status === 'processing') || (docProg?.status === 'running') || (docProg?.status === 'pending')
          const isFailed = (uploadedDoc?.status === 'failed') || (docProg?.status === 'failed')
          const effectiveStatus = isProcessing
            ? 'processing'
            : isFailed
              ? 'failed'
              : (docProg?.status === 'completed' ? 'extraction_completed' : getDocStatus(docDef.key))
          const statusCfg = STATUS_CONFIG[effectiveStatus] || STATUS_CONFIG.waiting_for_upload
          const StatusIcon = statusCfg.icon
          const isUploading = uploading === docDef.key
          const DocIcon = docDef.icon

          return (
            <motion.div
              key={docDef.key}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: REQUIRED_DOCS.indexOf(docDef) * 0.05 }}
            >
              <Card className={`relative overflow-hidden transition-all duration-300 hover:shadow-lg hover:shadow-indigo-500/5 group ${
                uploadedDoc ? 'border-emerald-200 dark:border-emerald-800/50' : 'border-border hover:border-indigo-300 dark:hover:border-indigo-700'
              }`}>
                {/* Gradient accent at top */}
                <div className={`h-1 ${uploadedDoc
                  ? 'bg-primary'
                  : 'bg-muted'
                }`} />

                <CardContent className="p-5 space-y-4">
                  {/* Header */}
                  <div className="flex items-start justify-between">
                    <div className="flex items-center gap-3">
                      <div className={`h-10 w-10 rounded-xl flex items-center justify-center ${
                        uploadedDoc
                          ? 'bg-emerald-100 dark:bg-emerald-900/30'
                          : 'bg-accent'
                      }`}>
                        <DocIcon className={`w-5 h-5 ${uploadedDoc ? 'text-emerald-600 dark:text-emerald-400' : 'text-muted-foreground'}`} />
                      </div>
                      <div>
                        <h3 className="text-sm font-semibold text-foreground">{docDef.label}</h3>
                        <p className="text-[10px] text-muted-foreground mt-0.5">{docDef.description}</p>
                      </div>
                    </div>

                  </div>

                  {/* Status Badge */}
                  <div className="flex items-center gap-2">
                    <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-medium ${statusCfg.color}`}>
                      <StatusIcon className={`w-3 h-3 ${statusCfg.pulse ? 'animate-spin' : ''}`} />
                      {statusCfg.label}
                    </span>
                    {uploadedDoc && uploadedDoc.classification_confidence != null && uploadedDoc.classification_confidence < 0.8 && (
                      <Badge variant="outline" className="text-[9px] text-amber-600 border-amber-300 dark:border-amber-700">
                        Low Confidence
                      </Badge>
                    )}
                    {uploadedDoc?.ocr_engine ? (
                      <div className="flex items-center gap-1.5 text-xs text-muted-foreground mt-1">
                        <Cpu className="w-3.5 h-3.5 text-primary/70" />
                        <span>Engine:</span>
                        <span className="font-mono text-foreground font-medium">
                          {uploadedDoc.ocr_engine}
                        </span>
                      </div>
                    ) : (uploadedDoc?.status === 'extraction_completed' || uploadedDoc?.status === 'verified') ? (
                      <div className="flex items-center gap-1.5 text-xs text-muted-foreground mt-1">
                        <Cpu className="w-3.5 h-3.5 text-primary/70" />
                        <span>Engine:</span>
                        <span className="font-mono text-foreground font-medium">
                          Ollama GLM-OCR (Auto)
                        </span>
                      </div>
                    ) : null}
                  </div>

                  {/* Real-time Progress Bar & Stage Indicator */}
                  {isProcessing && (
                    <div className="space-y-1.5 p-2.5 rounded-lg bg-indigo-50/60 dark:bg-indigo-950/20 border border-indigo-200/60 dark:border-indigo-800/40">
                      <div className="flex items-center justify-between text-[11px]">
                        <span className="font-medium text-indigo-700 dark:text-indigo-300 flex items-center gap-1.5">
                          <Loader2 className="w-3 h-3 animate-spin text-indigo-500" />
                          {STAGE_LABELS[docProg?.stage] || 'Processing...'}
                        </span>
                        <span className="font-mono font-semibold text-indigo-600 dark:text-indigo-400">
                          {docProg?.progress ?? 20}%
                        </span>
                      </div>
                      <div className="w-full h-1.5 rounded-full bg-indigo-100 dark:bg-indigo-900/40 overflow-hidden">
                        <motion.div
                          className="h-full rounded-full bg-primary"
                          initial={{ width: 0 }}
                          animate={{ width: `${docProg?.progress ?? 20}%` }}
                          transition={{ duration: 0.3 }}
                        />
                      </div>
                    </div>
                  )}

                  {/* Failure reason */}
                  {uploadedDoc && (uploadedDoc.rejection_reason || (isFailed && (uploadedDoc.error || docProg?.error))) && (
                    <div className="p-2 rounded bg-red-50 dark:bg-red-950/20 border border-red-200 dark:border-red-800/50">
                      <p className="text-[10px] text-red-600 dark:text-red-400">
                        {uploadedDoc.rejection_reason || uploadedDoc.error || docProg?.error || 'Extraction failed.'}
                      </p>
                    </div>
                  )}

                  {/* Extracted Fields Preview */}
                  <div className="space-y-1">
                    <p className="text-[10px] font-medium text-muted-foreground uppercase tracking-wider">Extracted Fields</p>
                    <div className="flex flex-wrap gap-1">
                      {docDef.extractedFields.map(f => (
                        <span key={f} className="text-[10px] px-2 py-0.5 rounded-md bg-accent/50 text-muted-foreground">
                          {f}
                        </span>
                      ))}
                    </div>
                  </div>

                  {/* Extracted Data (after OCR) */}
                  {uploadedDoc && uploadedDoc.extracted_fields && uploadedDoc.extracted_fields.fields && typeof uploadedDoc.extracted_fields.fields === 'object' && Object.keys(uploadedDoc.extracted_fields.fields).length > 0 && (
                    <div className="p-3 rounded-lg bg-emerald-50/50 dark:bg-emerald-950/20 border border-emerald-200/50 dark:border-emerald-800/30 space-y-1.5">
                      <p className="text-[10px] font-bold text-emerald-700 dark:text-emerald-400 flex items-center gap-1">
                        <Sparkles className="w-3 h-3" /> OCR Successfully Parsed
                      </p>
                      {(() => {
                        const raw = uploadedDoc.extracted_fields
                        const f = raw.fields && typeof raw.fields === 'object' && !Array.isArray(raw.fields) ? raw.fields : raw
                        const entries = []
                        for (const [k, v] of Object.entries(f)) {
                          if (v && typeof v === 'object' && !Array.isArray(v) && v.value === undefined) {
                            for (const [sk, sv] of Object.entries(v)) {
                              const dv = typeof sv === 'object' && sv?.value !== undefined ? sv.value : sv
                              if (dv != null && dv !== '') entries.push({ key: `${k} ${sk}`, val: dv })
                            }
                          } else {
                            const dv = typeof v === 'object' && v?.value !== undefined ? v.value : v
                            if (dv != null && dv !== '') entries.push({ key: k, val: dv })
                          }
                        }
                        return entries.map(({ key, val }) => (
                          <div key={key} className="flex justify-between text-[11px]">
                            <span className="text-muted-foreground capitalize">{key.replace(/_/g, ' ').replace(/([A-Z])/g, ' $1').trim()}</span>
                            <span className="text-foreground font-medium truncate ml-2 max-w-[60%] text-right">{String(val)}</span>
                          </div>
                        ))
                      })()}
                    </div>
                  )}

                  {/* Action Buttons */}
                  <div className="flex items-center gap-2 pt-1">
                    {!uploadedDoc ? (
                      <>
                        <input
                          id={`upload-${docDef.key}`}
                          type="file"
                          className="hidden"
                          accept=".pdf"
                          onChange={(e) => handleUpload(e, docDef.key)}
                          disabled={isUploading}
                        />
                        <Button
                          className="flex-1 bg-primary hover:bg-primary/90 text-primary-foreground shadow-md shadow-primary/20"
                          size="sm"
                          onClick={() => document.getElementById(`upload-${docDef.key}`).click()}
                          disabled={isUploading}
                        >
                          {isUploading ? <Loader2 className="w-3.5 h-3.5 animate-spin mr-1.5" /> : <Upload className="w-3.5 h-3.5 mr-1.5" />}
                          {isUploading ? 'Uploading...' : 'Upload PDF'}
                        </Button>
                      </>
                    ) : (
                      <>
                        <Button variant="ghost" size="icon" className="h-8 w-8" onClick={() => handleView(uploadedDoc.id)} title="View">
                          <Eye className="w-3.5 h-3.5 text-slate-500" />
                        </Button>
                        {uploadedDoc.status !== 'verified' && (
                          <Button variant="ghost" size="icon" className="h-8 w-8" onClick={() => handleDelete(uploadedDoc.id)} title="Delete">
                            <Trash2 className="w-3.5 h-3.5 text-red-500" />
                          </Button>
                        )}
                        {uploadedDoc.classification_confidence != null && uploadedDoc.classification_confidence < 0.8 && (
                          <Button
                            variant="outline"
                            size="sm"
                            className="text-[10px]"
                            onClick={() => setChangeTypeModal(uploadedDoc.id)}
                          >
                            <RefreshCw className="w-3 h-3 mr-1" />
                            Change Type
                          </Button>
                        )}
                        {/* Retry button if failed */}
                        {isFailed && (
                          <Button
                            variant="outline"
                            size="sm"
                            className="text-[10px] text-amber-600 border-amber-300 dark:border-amber-700 hover:bg-amber-50 dark:hover:bg-amber-950/20"
                            onClick={() => handleRetryDocument?.(uploadedDoc.id)}
                          >
                            <RotateCcw className="w-3 h-3 mr-1" />
                            Retry
                          </Button>
                        )}
                        {/* Re-upload */}
                        {uploadedDoc.status !== 'verified' && (
                          <>
                            <input
                              id={`reupload-${docDef.key}`}
                              type="file"
                              className="hidden"
                              accept=".pdf"
                              onChange={async (e) => {
                                await handleDelete(uploadedDoc.id)
                                handleUpload(e, docDef.key)
                              }}
                              disabled={isUploading}
                            />
                            <Button
                              variant="outline"
                              size="sm"
                              className="text-[10px]"
                              onClick={() => document.getElementById(`reupload-${docDef.key}`).click()}
                              disabled={isUploading}
                            >
                              <RotateCcw className="w-3 h-3 mr-1" />
                              Re-upload
                            </Button>
                          </>
                        )}
                      </>
                    )}
                  </div>
                </CardContent>
              </Card>
            </motion.div>
          )
        })}
      </div>

      {/* Start Extraction Button */}
      <div className="flex flex-col sm:flex-row items-center justify-between gap-4 p-5 rounded-2xl bg-card border border-border">
        <div className="flex items-center gap-3">
          <Zap className={`w-5 h-5 ${uploadedCount > 0 ? 'text-indigo-500' : 'text-muted-foreground'}`} />
          <div>
            <p className="text-sm font-semibold text-foreground">
              {allDocsExtracted ? 'Extraction Complete!' : uploadedCount > 0 ? 'Ready to Extract' : 'No Documents Uploaded'}
            </p>
            <p className="text-xs text-muted-foreground">
              {allDocsExtracted
                ? 'All documents have been processed. Proceed to review.'
                : `${uploadedCount} of ${REQUIRED_DOCS.length} documents uploaded. Click to start extraction.`}
            </p>
          </div>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" className="text-red-600 border-red-200 hover:bg-red-50 dark:border-red-800/30 dark:hover:bg-red-950/20"
            onClick={() => setConfirmClear(true)} disabled={docs.length === 0}>
            <Trash2 className="w-4 h-4 mr-1.5" />
            Reset All
          </Button>
          <Button
            onClick={handleStartExtraction}
            disabled={uploadedCount === 0 || extracting}
            className="bg-primary hover:bg-primary/90 text-primary-foreground px-6 shadow-lg shadow-primary/20"
          >
            {extracting ? <Loader2 className="w-4 h-4 animate-spin mr-2" /> : <Zap className="w-4 h-4 mr-2" />}
            {extracting ? 'Processing...' : 'Start Extraction'}
          </Button>
          <Button onClick={onNextStep} disabled={!allDocsExtracted} className="bg-primary text-primary-foreground px-6">
            <ArrowRight className="w-4 h-4 mr-2" />
            Review & Verify
          </Button>
        </div>

      {/* Clear All Confirmation */}
      <Dialog open={confirmClear} onOpenChange={setConfirmClear}>
        <DialogContent aria-describedby={undefined}>
          <DialogHeader>
            <DialogTitle>Clear All Documents?</DialogTitle>
            <DialogDescription>
              This will permanently delete all uploaded files and extracted data. This action cannot be undone.
            </DialogDescription>
          </DialogHeader>
          <div className="flex justify-end gap-3 pt-2">
            <Button variant="outline" onClick={() => setConfirmClear(false)}>Cancel</Button>
            <Button variant="destructive" onClick={handleClearDocuments}>
              <Trash2 className="w-4 h-4 mr-2" />
              Delete Everything
            </Button>
          </div>
        </DialogContent>
      </Dialog>
      </div>

      {/* Extraction Results */}
      {extractionResults && (
        <Card className="border-indigo-200 dark:border-indigo-800/50">
          <CardContent className="p-4">
            <div className="flex items-center gap-2 mb-3">
              <Sparkles className="w-4 h-4 text-indigo-500" />
              <span className="text-sm font-semibold">Extraction Results</span>
            </div>
            <div className="grid grid-cols-3 gap-3 text-center">
              <div className="p-2 rounded-lg bg-blue-50 dark:bg-blue-950/20">
                <p className="text-lg font-bold text-blue-600">{extractionResults.total_processed}</p>
                <p className="text-[10px] text-muted-foreground">Total</p>
              </div>
              <div className="p-2 rounded-lg bg-emerald-50 dark:bg-emerald-950/20">
                <p className="text-lg font-bold text-emerald-600">{extractionResults.successful}</p>
                <p className="text-[10px] text-muted-foreground">Successful</p>
              </div>
              <div className="p-2 rounded-lg bg-red-50 dark:bg-red-950/20">
                <p className="text-lg font-bold text-red-600">{extractionResults.failed}</p>
                <p className="text-[10px] text-muted-foreground">Failed</p>
              </div>
            </div>
            {/* Per-document engine breakdown */}
            {extractionResults?.results?.length > 0 && (
              <div className="mt-3 pt-3 border-t border-border space-y-1">
                <p className="text-[10px] font-medium text-muted-foreground">Engine per document:</p>
                {extractionResults.results.filter(r => r.ocr_engine).map(r => (
                  <div key={r.document_id} className="flex items-center gap-2 text-[11px]">
                    <span className="text-muted-foreground">{r.document_type_display || r.document_type}:</span>
                    <Badge variant={r.ocr_engine.startsWith('vlm') ? 'info' : 'secondary'} className="text-[9px] py-0.5">
                      {r.ocr_engine}
                    </Badge>
                  </div>
                ))}
              </div>
            )}

            {/* Per-document errors */}
            {extractionResults.results && extractionResults.results.filter(r => r.error).length > 0 && (
              <div className="mt-3 space-y-1.5">
                <p className="text-xs font-medium text-red-600 dark:text-red-400">Errors:</p>
                {extractionResults.results.filter(r => r.error).map((r, i) => (
                  <div key={i} className="p-2 rounded bg-red-50 dark:bg-red-950/20 border border-red-200 dark:border-red-800/50">
                    <p className="text-xs font-medium text-red-700 dark:text-red-300">
                      {r.document_type_display || r.document_type || 'Document'}:
                    </p>
                    <p className="text-[11px] text-red-600 dark:text-red-400 mt-0.5">{r.error}</p>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  )
}

/* -- STEP 2: Review & Verify -- */

function ReviewStep({ docs, editedFields, handleFieldChange, onNextStep }) {
  const { addToast } = useToast()
  const [saving, setSaving] = useState(false)
  const [saveStatus, setSaveStatus] = useState('idle') // idle | saved | error

  const extractedDocs = docs.filter(d =>
    d.extracted_fields &&
    (d.status === 'extraction_completed' || d.status === 'verified')
  )

  const saveFieldEdits = async () => {
    setSaving(true)
    setSaveStatus('idle')
    try {
      for (const docId of Object.keys(editedFields)) {
        if (Object.keys(editedFields[docId]).length > 0) {
          await docsApi.updateFields(docId, editedFields[docId])
        }
      }
      setSaveStatus('saved')
      addToast('Field changes saved successfully.', 'success')
    } catch (err) {
      setSaveStatus('error')
      addToast(err.message || 'Failed to save field changes.', 'error')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="space-y-6">
      <Card className="bg-card border-indigo-200/50 dark:border-indigo-800/50">
        <CardContent className="p-5">
          <div className="flex items-center gap-3">
            <FileCheck className="w-5 h-5 text-indigo-500" />
            <div>
              <h3 className="text-sm font-semibold text-foreground">Review Extracted Information</h3>
              <p className="text-xs text-muted-foreground mt-0.5">
                Verify and correct any OCR mistakes before final submission. Confidence scores are shown beside each field.
              </p>
            </div>
          </div>
        </CardContent>
      </Card>

      {extractedDocs.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center">
            <AlertCircle className="w-12 h-12 text-muted-foreground/30 mx-auto mb-3" />
            <p className="text-sm font-medium text-foreground">No extracted data found</p>
            <p className="text-xs text-muted-foreground mt-1">Go back and run extraction first.</p>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-4">
          {extractedDocs.map(doc => {
            const docDef = REQUIRED_DOCS.find(rd => rd.key === doc.document_type)
            const DocIcon = docDef?.icon || FileText
            const raw = doc.extracted_fields || {}
            const edits = editedFields[doc.id] || {}

            // Support both old (flat) and new (nested with schemaVersion/documentMatch) formats
            const fields = raw.fields && typeof raw.fields === 'object' && !Array.isArray(raw.fields)
              ? raw.fields
              : raw

            function flattenFields(obj, prefix = '') {
              const entries = []
              for (const [k, v] of Object.entries(obj)) {
                const key = prefix ? `${prefix}.${k}` : k
                if (v && typeof v === 'object' && !Array.isArray(v) && v.value === undefined) {
                  entries.push(...flattenFields(v, key))
                } else if (Array.isArray(v)) {
                  v.forEach((item, i) => {
                    if (item && typeof item === 'object') {
                      entries.push(...flattenFields(item, `${key}[${i}]`))
                    } else if (item != null && (typeof item !== 'string' || item.trim() !== '')) {
                      entries.push({ key: `${key}[${i}]`, val: item })
                    }
                  })
                } else {
                  if (v == null || (typeof v === 'string' && v.trim() === '')) continue
                  entries.push({ key, val: v })
                }
              }
              return entries
            }

            function fieldLabel(key) {
              const last = key.split('.').pop()
              return last
                .replace(/_/g, ' ')
                .replace(/([A-Z])/g, ' $1')
                .replace(/^./, s => s.toUpperCase())
                .trim()
            }

            const flatFields = flattenFields(fields)

            return (
              <Card key={doc.id} className="overflow-hidden">
                <div className="h-1 bg-primary" />
                <CardHeader className="pb-3">
                  <div className="flex items-center gap-3">
                    <div className="h-9 w-9 rounded-xl bg-accent flex items-center justify-center">
                      <DocIcon className="w-4.5 h-4.5 text-indigo-600 dark:text-indigo-400" />
                    </div>
                    <div>
                      <CardTitle className="text-base">{docDef?.label || doc.document_type_display || doc.document_type}</CardTitle>
                      <CardDescription className="text-[10px]">{doc.original_filename}</CardDescription>
                    </div>
                    {raw.confidence != null && raw.confidence > 0 && (
                      <Badge variant="info" className="ml-auto text-[10px]">
                        {raw.confidence}%
                      </Badge>
                    )}
                  </div>
                </CardHeader>
                <CardContent className="space-y-3">
                  {flatFields.length === 0 ? (
                    <div className="py-3 text-center">
                      <AlertCircle className="w-8 h-8 text-muted-foreground/30 mx-auto mb-2" />
                      <p className="text-xs text-muted-foreground">No fields could be extracted from this document.</p>
                      <p className="text-[10px] text-muted-foreground/60 mt-1">The document may be unreadable or an unsupported type.</p>
                    </div>
                  ) : flatFields.map(({ key, val }) => {
                    const isStructured = typeof val === 'object' && val !== null && val.value !== undefined
                    const displayVal = isStructured ? val.value : val
                    const confidence = isStructured ? val.confidence : null
                    const isMinorVariation = isStructured && val.minor_variation
                    const isConflict = isStructured && val.conflict_flag
                    const sources = isStructured ? val.sources : null
                    const warning = isStructured ? val.warning : null
                    const editedVal = edits[key]

                    return (
                      <div key={key} className="space-y-1">
                        <div className="flex items-center gap-3">
                          <label className="text-xs font-medium text-muted-foreground w-36 flex-shrink-0" title={key}>
                            {fieldLabel(key)}
                          </label>
                          <div className="flex-1 relative">
                            <input
                              type="text"
                              value={editedVal !== undefined ? editedVal : (displayVal != null ? String(displayVal) : '')}
                              onChange={(e) => handleFieldChange(doc.id, key, e.target.value)}
                              className="w-full px-3 py-2 text-sm rounded-lg border border-border bg-background focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-400 transition-all"
                            />
                          </div>
                          {confidence != null && confidence > 0 && (
                            <span className={`text-[10px] font-bold px-2 py-1 rounded-md flex-shrink-0 ${
                              confidence >= 0.9 ? 'text-emerald-700 bg-emerald-100 dark:bg-emerald-500/10 dark:text-emerald-400'
                              : confidence >= 0.7 ? 'text-amber-700 bg-amber-100 dark:bg-amber-500/10 dark:text-amber-400'
                              : 'text-red-700 bg-red-100 dark:bg-red-500/10 dark:text-red-400'
                            }`}>
                              {(confidence * 100).toFixed(0)}%
                            </span>
                          )}
                        </div>

                        {/* Minor spelling variation warning */}
                        {isMinorVariation && warning && (
                          <div className="ml-36 pl-3 text-[10px] text-amber-600 dark:text-amber-400 font-medium">
                            {warning}
                          </div>
                        )}

                        {/* Real conflict with options */}
                        {isConflict && sources && (
                          <div className="ml-36 pl-3 space-y-1">
                            <p className="text-[10px] text-red-500 font-medium">
                              Mismatched values found. Click to select correct value:
                            </p>
                            <div className="flex flex-wrap gap-1.5">
                              {sources.map((src, sIdx) => (
                                <button
                                  key={sIdx}
                                  type="button"
                                  onClick={() => handleFieldChange(doc.id, key, src.value)}
                                  className="text-[9px] font-medium px-2 py-1 rounded-md bg-accent hover:bg-primary hover:text-primary-foreground border border-border transition-all"
                                >
                                  &quot;{src.value}&quot; ({src.document_type_display || src.document_type})
                                </button>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    )
                  })}
                </CardContent>
              </Card>
            )
          })}
        </div>
      )}

      {/* Navigation */}
      <div className="flex justify-between items-center p-4 rounded-2xl bg-card border border-border">
        <div className="flex gap-2">
          <Button
            variant="secondary"
            onClick={saveFieldEdits}
            disabled={saving || Object.keys(editedFields).length === 0}
          >
            {saving ? (
              <Loader2 className="w-4 h-4 mr-2 animate-spin" />
            ) : (
              <FileCheck className="w-4 h-4 mr-2" />
            )}
            Save Changes
          </Button>
          <Button
            onClick={onNextStep}
            disabled={extractedDocs.length === 0}
            className="bg-primary text-primary-foreground px-6"
          >
            <Send className="w-4 h-4 mr-2" />
            Submit Draft
          </Button>
        </div>
      </div>
    </div>
  )
}

/* -- STEP 3: Submit Draft -- */

function SubmitStep({ profile, profileLoading, onRegenerate }) {
  const [copied, setCopied] = useState(false)
  const [saving, setSaving] = useState(false)
  const [saveResult, setSaveResult] = useState(null)
  const [saveError, setSaveError] = useState(null)
  const { addToast } = useToast()
  const router = useRouter()

  const handleCopy = () => {
    if (profile) {
      navigator.clipboard.writeText(JSON.stringify(profile.profile, null, 2))
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    }
  }

  const handleSaveToApplication = async () => {
    if (!profile) return
    setSaving(true)
    setSaveError(null)
    setSaveResult(null)
    try {
      const res = await admissionApi.applyProfile(profile.profile)
      setSaveResult(res)
      addToast(`Profile saved to application  ${res.auto_filled_fields.length} fields auto-filled.`, 'success')
    } catch (e) {
      setSaveError(e.message || 'Failed to save profile')
      addToast(`Save failed: ${e.message || 'Something went wrong'}`, 'error')
    } finally {
      setSaving(false)
    }
  }

  const handleDownload = () => {
    if (profile) {
      const blob = new Blob([JSON.stringify(profile.profile, null, 2)], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = 'admission_profile.json'
      a.click()
      URL.revokeObjectURL(url)
    }
  }

  return (
    <div className="space-y-6">
      <Card className="bg-card border-emerald-200/50 dark:border-emerald-800/50">
        <CardContent className="p-5">
          <div className="flex items-center gap-3">
            <Send className="w-5 h-5 text-emerald-500" />
            <div>
              <h3 className="text-sm font-semibold text-foreground">Consolidated Admission Profile</h3>
              <p className="text-xs text-muted-foreground mt-0.5">
                Your extracted data has been compiled into a structured admission profile.
              </p>
            </div>
          </div>
        </CardContent>
      </Card>

      {profileLoading ? (
        <Card>
          <CardContent className="py-16 text-center">
            <Loader2 className="w-8 h-8 animate-spin text-indigo-500 mx-auto mb-3" />
            <p className="text-sm font-medium text-foreground">Generating profile...</p>
          </CardContent>
        </Card>
      ) : profile ? (
        <>
          {/* Completeness Indicator */}
          <Card>
            <CardContent className="p-5">
              <div className="flex items-center justify-between mb-3">
                <span className="text-sm font-semibold text-foreground">Profile Completeness</span>
                <span className={`text-sm font-bold ${profile.completeness >= 80 ? 'text-emerald-600' : profile.completeness >= 50 ? 'text-amber-600' : 'text-red-600'}`}>
                  {profile.completeness}%
                </span>
              </div>
              <div className="w-full h-3 rounded-full bg-accent overflow-hidden">
                <motion.div
                  className={`h-full rounded-full ${
                    profile.completeness >= 80 ? 'bg-emerald-500'
                    : profile.completeness >= 50 ? 'bg-amber-500'
                    : 'bg-red-500'
                  }`}
                  initial={{ width: 0 }}
                  animate={{ width: `${profile.completeness}%` }}
                  transition={{ duration: 0.8, ease: 'easeOut' }}
                />
              </div>
              {profile.missing_fields.length > 0 && (
                <div className="mt-3">
                  <p className="text-[10px] font-medium text-muted-foreground mb-1">Missing Fields:</p>
                  <div className="flex flex-wrap gap-1">
                    {profile.missing_fields.map(f => (
                      <span key={f} className="text-[9px] px-2 py-0.5 rounded-md bg-red-100 dark:bg-red-500/10 text-red-600 dark:text-red-400">
                        {f}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Section Overview */}
          <Card>
            <CardContent className="p-5 space-y-3">
              <h4 className="text-xs font-semibold text-foreground uppercase tracking-wider">Extracted Sections</h4>
              {Object.entries(profile.profile).map(([section, fields]) => {
                const sectionLabel = section.replace(/_/g, ' ').replace(/\b\w/g, s => s.toUpperCase())
                const entries = Object.entries(fields).filter(([_, v]) => v && String(v).trim())
                const filled = entries.length
                const total = Object.keys(fields).length
                return (
                  <div key={section} className="flex items-center gap-3 p-2.5 rounded-xl bg-accent/50">
                    <div className={`w-1.5 h-8 rounded-full ${filled > 0 ? 'bg-emerald-500' : 'bg-muted-foreground/30'}`} />
                    <div className="flex-1 min-w-0">
                      <p className="text-xs font-semibold text-foreground">{sectionLabel}</p>
                      {filled > 0 ? (
                        <p className="text-[10px] text-muted-foreground truncate">
                          {entries.map(([k, v]) => `${k.replace(/([A-Z])/g, ' $1').replace(/^./, s => s.toUpperCase()).trim()}: ${v}`).join(' | ')}
                        </p>
                      ) : (
                        <p className="text-[10px] text-muted-foreground/50 italic">No data extracted - fill in Step 2</p>
                      )}
                    </div>
                    <span className={`text-[10px] font-bold px-2 py-0.5 rounded-md ${filled === total ? 'text-emerald-600 bg-emerald-100 dark:bg-emerald-500/10 dark:text-emerald-400' : 'text-amber-600 bg-amber-100 dark:bg-amber-500/10 dark:text-amber-400'}`}>
                      {filled}/{total}
                    </span>
                  </div>
                )
              })}
            </CardContent>
          </Card>

          {/* Save to Application Form */}
      <Card className="border-emerald-200/50 dark:border-emerald-800/50">
        <CardContent className="p-5">
          <div className="flex items-center justify-between gap-4 flex-wrap">
            <div>
              <h4 className="text-sm font-semibold text-foreground">Save to Application Form</h4>
              <p className="text-xs text-muted-foreground mt-0.5">
                Pre-fill the final admission application with this profile. Your manual edits in the form are never overwritten.
              </p>
            </div>
            <Button onClick={handleSaveToApplication} disabled={saving}>
              {saving ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <Send className="w-4 h-4 mr-2" />}
              {saving ? 'Saving...' : saveResult ? 'Saved' : 'Save to Application Form'}
            </Button>
          </div>
          {saveResult && (
            <div className="mt-3 rounded-xl bg-emerald-50 dark:bg-emerald-500/10 border border-emerald-200/50 dark:border-emerald-800/50 p-3 text-xs">
              <p className="font-semibold text-emerald-700 dark:text-emerald-400">
                Saved! {saveResult.auto_filled_fields.length} fields auto-filled - application now {saveResult.application.pipeline_percent}% complete.
              </p>
              {saveResult.auto_filled_fields.length > 0 && (
                <p className="mt-1 text-muted-foreground">
                  Filled: {saveResult.auto_filled_fields.map(f => f.replace(/_/g, ' ')).join(' | ')}
                </p>
              )}
              <button
                className="mt-2 inline-flex items-center gap-1 font-semibold text-emerald-700 dark:text-emerald-400 hover:underline"
                onClick={() => router.push('/admission')}
              >
                Open application form <ArrowRight className="w-3 h-3" />
              </button>
            </div>
          )}
          {saveError && (
            <p className="mt-3 text-xs text-red-600 dark:text-red-400">{saveError}</p>
          )}
        </CardContent>
      </Card>

      {/* JSON Preview */}
          <Card>
            <CardHeader className="pb-2">
              <div className="flex items-center justify-between">
                <CardTitle className="text-base">Admission Profile JSON</CardTitle>
                <div className="flex gap-2">
                  <Button variant="outline" size="sm" onClick={handleCopy}>
                    {copied ? <CheckCircle className="w-3 h-3 mr-1 text-emerald-500" /> : <Edit3 className="w-3 h-3 mr-1" />}
                    {copied ? 'Copied!' : 'Copy'}
                  </Button>
                  <Button variant="outline" size="sm" onClick={handleDownload}>
                    <Download className="w-3 h-3 mr-1" />
                    Download
                  </Button>
                </div>
              </div>
            </CardHeader>
            <CardContent>
              <pre className="p-4 rounded-xl bg-slate-950 text-emerald-400 text-xs font-mono overflow-x-auto max-h-[400px] overflow-y-auto leading-relaxed">
                {JSON.stringify(profile.profile, null, 2)}
              </pre>
            </CardContent>
          </Card>
        </>
      ) : (
        <Card>
          <CardContent className="py-12 text-center">
            <AlertCircle className="w-12 h-12 text-muted-foreground/30 mx-auto mb-3" />
            <p className="text-sm font-medium">No profile generated yet</p>
            <Button variant="outline" className="mt-4" onClick={onRegenerate}>
              <RefreshCw className="w-4 h-4 mr-2" />
              Generate Profile
            </Button>
          </CardContent>
        </Card>
      )}

      {/* Navigation */}
      <div className="flex justify-between items-center p-4 rounded-2xl bg-card border border-border">
        <div className="flex gap-2">
          <Button variant="outline" onClick={onRegenerate} disabled={profileLoading}>
            <RefreshCw className={`w-4 h-4 mr-2 ${profileLoading ? 'animate-spin' : ''}`} />
            Regenerate
          </Button>
          {profile && (
            <Button className="bg-primary text-primary-foreground px-6" onClick={handleDownload}>
              <Download className="w-4 h-4 mr-2" />
              Download Profile
            </Button>
          )}
        </div>
      </div>
    </div>
  )
}

export default withStudentRoute(DocumentsPage)
