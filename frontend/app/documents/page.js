'use client'

import { useState, useEffect, useCallback } from 'react'
import AppShell from '@/components/AppShell'
import { useAuth } from '@/lib/auth'
import { api, documents as docsApi, API_BASE } from '@/lib/api'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from '@/components/ui/dialog'
import { motion, AnimatePresence } from 'framer-motion'
import {
  FileText, Upload, CheckCircle, XCircle, Clock, Loader2,
  AlertCircle, Eye, Shield, ChevronDown, ChevronUp,
  Fingerprint, GraduationCap, Building2, Award, BookOpen,
  Zap, ArrowRight, ArrowLeft, RotateCcw, Download,
  Sparkles, FileCheck, Send, Edit3, RefreshCw, Trash2
} from 'lucide-react'

/* ────────────── Constants ────────────── */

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
    mandatory: true,
    extractedFields: ['Name', 'Gender', 'Address', 'Date of Birth'],
  },
  {
    key: 'ssc_leaving_certificate',
    label: 'School Leaving Certificate',
    description: 'School LC / Transfer Certificate from last school',
    icon: BookOpen,
    mandatory: true,
    extractedFields: ["Mother's Name", 'Caste', 'Last School Attended'],
  },
  {
    key: 'hsc_leaving_certificate',
    label: 'College Leaving Certificate',
    description: 'Junior College / HSC Leaving Certificate',
    icon: Building2,
    mandatory: true,
    extractedFields: ['Last School Attended'],
  },
  {
    key: 'ssc_marksheet',
    label: 'SSC Result',
    description: '10th Board Examination Result',
    icon: Award,
    mandatory: true,
    extractedFields: ['Percentage', 'Total Marks', 'Exam Year'],
  },
  {
    key: 'hsc_marksheet',
    label: 'HSC Result',
    description: '12th Board Examination Result',
    icon: GraduationCap,
    mandatory: true,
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

/* ────────────── Main Component ────────────── */

export default function DocumentsPage() {
  return <AppShell><DocumentsContent /></AppShell>
}

function DocumentsContent() {
  const { user } = useAuth()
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

  /* ── Upload Handler ── */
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
      alert(err.message || 'Upload failed. Please try again.')
    } finally {
      setUploading(null)
      e.target.value = ''
    }
  }

  /* ── Start Extraction ── */
  const handleStartExtraction = async () => {
    setExtracting(true)
    setExtractionResults(null)
    try {
      const res = await docsApi.startExtraction()
      setExtractionResults(res)
      await fetchDocs()
      // If all succeeded, auto-advance to step 2
      if (res.failed === 0 && res.successful > 0) {
        setTimeout(() => setCurrentStep(2), 1500)
      }
    } catch (err) {
      alert(err.message || 'Extraction failed.')
    } finally {
      setExtracting(false)
    }
  }

  /* ── View Document ── */
  const handleView = async (docId) => {
    try {
      const token = localStorage.getItem('token')
      const res = await fetch(`${API_BASE}/documents/${docId}/file`, {
        headers: { Authorization: `Bearer ${token}` }
      })
      if (!res.ok) throw new Error('Failed to load file')
      const blob = await res.blob()
      const url = URL.createObjectURL(blob)
      window.open(url, '_blank')
    } catch (e) {
      alert(`Could not view document: ${e.message}`)
    }
  }

  /* ── Delete Document ── */
  const handleDelete = async (docId) => {
    if (!confirm('Delete this document? You will need to re-upload it.')) return
    try {
      const token = localStorage.getItem('token')
      await fetch(`${API_BASE}/documents/${docId}`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${token}` }
      })
      await fetchDocs()
    } catch (e) {
      alert(`Could not delete: ${e.message}`)
    }
  }

  /* ── Change Type ── */
  const handleChangeType = async (docId, newType) => {
    try {
      await docsApi.changeType(docId, newType)
      await fetchDocs()
      setChangeTypeModal(null)
    } catch (err) {
      alert(err.message || 'Failed to change document type.')
    }
  }

  /* ── Generate Profile ── */
  const handleGenerateProfile = async () => {
    setProfileLoading(true)
    try {
      const res = await docsApi.generateProfile()
      setProfile(res)
    } catch (err) {
      alert(err.message || 'Failed to generate profile.')
    } finally {
      setProfileLoading(false)
    }
  }

  /* ── Field Edit ── */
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
      {/* ── Page Header ── */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5 mb-1">
            <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center shadow-lg shadow-indigo-500/20">
              <FileText className="w-4.5 h-4.5 text-white" />
            </div>
            <h1 className="text-2xl sm:text-3xl font-bold bg-gradient-to-r from-indigo-600 to-purple-600 dark:from-indigo-400 dark:to-purple-400 bg-clip-text text-transparent">
              Admission Portal
            </h1>
          </div>
          <p className="text-muted-foreground text-sm">Upload documents, extract data, and submit your admission profile</p>
        </div>
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <Shield className="w-3.5 h-3.5" />
          <span>AI-Powered OCR Extraction</span>
        </div>
      </div>

      {/* ── Error Banner ── */}
      {fetchError && (
        <div className="p-3 rounded-xl bg-red-50 dark:bg-red-950/20 border border-red-200 dark:border-red-800/50 flex items-start gap-2.5">
          <AlertCircle className="w-4 h-4 text-red-500 flex-shrink-0 mt-0.5" />
          <div className="flex-1">
            <p className="text-xs font-medium text-red-700 dark:text-red-300">{fetchError}</p>
          </div>
          <button onClick={fetchDocs} className="text-xs text-red-600 hover:text-red-800 dark:text-red-400 underline">Retry</button>
        </div>
      )}

      {/* ── Step Indicator ── */}
      <StepIndicator steps={STEPS} current={currentStep} onStepClick={setCurrentStep} allDocsExtracted={allDocsExtracted} />

      {/* ── Step Content ── */}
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
            />
          </motion.div>
        )}
        {currentStep === 2 && (
          <motion.div key="step2" initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -20 }} transition={{ duration: 0.2 }}>
            <ReviewStep
              docs={docs}
              editedFields={editedFields}
              handleFieldChange={handleFieldChange}
              onPrevStep={() => setCurrentStep(1)}
              onNextStep={() => { setCurrentStep(3); handleGenerateProfile() }}
            />
          </motion.div>
        )}
        {currentStep === 3 && (
          <motion.div key="step3" initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -20 }} transition={{ duration: 0.2 }}>
            <SubmitStep
              profile={profile}
              profileLoading={profileLoading}
              onPrevStep={() => setCurrentStep(2)}
              onRegenerate={handleGenerateProfile}
            />
          </motion.div>
        )}
      </AnimatePresence>

      {/* ── Change Type Modal ── */}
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

/* ────────────── Step Indicator ────────────── */

function StepIndicator({ steps, current, onStepClick, allDocsExtracted }) {
  return (
    <div className="relative">
      <div className="flex items-center justify-between bg-card border border-border rounded-2xl p-2 gap-1">
        {steps.map((step, idx) => {
          const isActive = current === step.id
          const isCompleted = current > step.id
          const isClickable = step.id <= current || (step.id === 2 && allDocsExtracted)
          const Icon = step.icon

          return (
            <button
              key={step.id}
              onClick={() => isClickable && onStepClick(step.id)}
              disabled={!isClickable}
              className={`
                flex-1 flex items-center gap-2.5 px-4 py-3 rounded-xl transition-all duration-300
                ${isActive
                  ? 'bg-gradient-to-r from-indigo-500 to-purple-500 text-white shadow-lg shadow-indigo-500/25'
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

/* ────────────── STEP 1: Upload ────────────── */

function UploadStep({
  docs, getDocForType, getDocStatus, uploading, extracting, extractionResults,
  allDocsUploaded, uploadedCount, handleUpload, handleStartExtraction,
  handleView, handleDelete, setChangeTypeModal, onNextStep, allDocsExtracted,
}) {
  return (
    <div className="space-y-6">
      {/* Progress Bar */}
      <Card className="border-dashed border-2 border-indigo-200 dark:border-indigo-800/50 bg-gradient-to-br from-indigo-50/30 to-purple-50/30 dark:from-indigo-950/20 dark:to-purple-950/20">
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
              className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-purple-500"
              initial={{ width: 0 }}
              animate={{ width: `${(uploadedCount / REQUIRED_DOCS.length) * 100}%` }}
              transition={{ duration: 0.5, ease: 'easeOut' }}
            />
          </div>
          <p className="text-xs text-muted-foreground mt-2">
            {allDocsUploaded
              ? '✅ All documents uploaded! Click "Start Extraction" to begin OCR processing.'
              : `Upload all ${REQUIRED_DOCS.length} required documents to proceed.`}
          </p>
        </CardContent>
      </Card>

      {/* Document Cards Grid */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {REQUIRED_DOCS.map((docDef) => {
          const uploadedDoc = getDocForType(docDef.key)
          const status = getDocStatus(docDef.key)
          const statusCfg = STATUS_CONFIG[status] || STATUS_CONFIG.waiting_for_upload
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
                  ? status === 'extraction_completed' ? 'bg-gradient-to-r from-emerald-400 to-teal-400' : 'bg-gradient-to-r from-blue-400 to-cyan-400'
                  : 'bg-gradient-to-r from-slate-200 to-slate-300 dark:from-slate-700 dark:to-slate-800'
                }`} />

                <CardContent className="p-5 space-y-4">
                  {/* Header */}
                  <div className="flex items-start justify-between">
                    <div className="flex items-center gap-3">
                      <div className={`h-10 w-10 rounded-xl flex items-center justify-center ${
                        uploadedDoc
                          ? 'bg-gradient-to-br from-emerald-100 to-teal-100 dark:from-emerald-900/30 dark:to-teal-900/30'
                          : 'bg-gradient-to-br from-slate-100 to-slate-200 dark:from-slate-800 dark:to-slate-900'
                      }`}>
                        <DocIcon className={`w-5 h-5 ${uploadedDoc ? 'text-emerald-600 dark:text-emerald-400' : 'text-muted-foreground'}`} />
                      </div>
                      <div>
                        <h3 className="text-sm font-semibold text-foreground">{docDef.label}</h3>
                        <p className="text-[10px] text-muted-foreground mt-0.5">{docDef.description}</p>
                      </div>
                    </div>
                    {docDef.mandatory && (
                      <Badge className="text-[9px] bg-red-100 text-red-700 dark:bg-red-500/10 dark:text-red-400 border-0 font-bold tracking-wider">
                        MANDATORY
                      </Badge>
                    )}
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
                  </div>

                  {/* Failure reason */}
                  {uploadedDoc && (uploadedDoc.rejection_reason || (status === 'failed' && uploadedDoc.error)) && (
                    <div className="p-2 rounded bg-red-50 dark:bg-red-950/20 border border-red-200 dark:border-red-800/50">
                      <p className="text-[10px] text-red-600 dark:text-red-400">
                        {uploadedDoc.rejection_reason || uploadedDoc.error}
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
                  {uploadedDoc && uploadedDoc.extracted_fields && Object.keys(uploadedDoc.extracted_fields).length > 0 && (
                    <div className="p-3 rounded-lg bg-emerald-50/50 dark:bg-emerald-950/20 border border-emerald-200/50 dark:border-emerald-800/30 space-y-1.5">
                      <p className="text-[10px] font-bold text-emerald-700 dark:text-emerald-400 flex items-center gap-1">
                        <Sparkles className="w-3 h-3" /> OCR Successfully Parsed
                      </p>
                      {Object.entries(uploadedDoc.extracted_fields).map(([key, val]) => {
                        const displayVal = typeof val === 'object' && val?.value !== undefined ? val.value : val
                        if (displayVal == null || displayVal === '') return null
                        return (
                          <div key={key} className="flex justify-between text-[11px]">
                            <span className="text-muted-foreground capitalize">{key.replace(/_/g, ' ')}</span>
                            <span className="text-foreground font-medium truncate ml-2 max-w-[60%] text-right">{String(displayVal)}</span>
                          </div>
                        )
                      })}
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
                          className="flex-1 bg-gradient-to-r from-indigo-500 to-purple-500 hover:from-indigo-600 hover:to-purple-600 text-white shadow-md shadow-indigo-500/20"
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
          <Zap className={`w-5 h-5 ${allDocsUploaded ? 'text-indigo-500' : 'text-muted-foreground'}`} />
          <div>
            <p className="text-sm font-semibold text-foreground">
              {allDocsExtracted ? 'Extraction Complete!' : allDocsUploaded ? 'Ready to Extract' : 'Upload All Documents First'}
            </p>
            <p className="text-xs text-muted-foreground">
              {allDocsExtracted
                ? 'All documents have been processed. Proceed to review.'
                : allDocsUploaded
                  ? 'Click to start AI-powered OCR extraction on all documents.'
                  : `${REQUIRED_DOCS.length - uploadedCount} document(s) still missing.`}
            </p>
          </div>
        </div>
        <div className="flex gap-2">
          {!allDocsExtracted && (
            <Button
              onClick={handleStartExtraction}
              disabled={!allDocsUploaded || extracting}
              className="bg-gradient-to-r from-indigo-500 to-purple-500 hover:from-indigo-600 hover:to-purple-600 text-white px-6 shadow-lg shadow-indigo-500/20"
            >
              {extracting ? <Loader2 className="w-4 h-4 animate-spin mr-2" /> : <Zap className="w-4 h-4 mr-2" />}
              {extracting ? 'Processing...' : 'Start Extraction'}
            </Button>
          )}
          {allDocsExtracted && (
            <Button onClick={onNextStep} className="bg-gradient-to-r from-emerald-500 to-teal-500 text-white px-6">
              <ArrowRight className="w-4 h-4 mr-2" />
              Review & Verify
            </Button>
          )}
        </div>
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

/* ────────────── STEP 2: Review & Verify ────────────── */

function ReviewStep({ docs, editedFields, handleFieldChange, onPrevStep, onNextStep }) {
  const extractedDocs = docs.filter(d =>
    d.extracted_fields && Object.keys(d.extracted_fields).length > 0 &&
    (d.status === 'extraction_completed' || d.status === 'verified')
  )

  return (
    <div className="space-y-6">
      <Card className="bg-gradient-to-br from-indigo-50/30 to-purple-50/30 dark:from-indigo-950/20 dark:to-purple-950/20 border-indigo-200/50 dark:border-indigo-800/50">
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
            <Button variant="outline" className="mt-4" onClick={onPrevStep}>
              <ArrowLeft className="w-4 h-4 mr-2" />
              Back to Upload
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-4">
          {extractedDocs.map(doc => {
            const docDef = REQUIRED_DOCS.find(rd => rd.key === doc.document_type)
            const DocIcon = docDef?.icon || FileText
            const fields = doc.extracted_fields || {}
            const edits = editedFields[doc.id] || {}

            return (
              <Card key={doc.id} className="overflow-hidden">
                <div className="h-1 bg-gradient-to-r from-indigo-400 to-purple-400" />
                <CardHeader className="pb-3">
                  <div className="flex items-center gap-3">
                    <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-indigo-100 to-purple-100 dark:from-indigo-900/30 dark:to-purple-900/30 flex items-center justify-center">
                      <DocIcon className="w-4.5 h-4.5 text-indigo-600 dark:text-indigo-400" />
                    </div>
                    <div>
                      <CardTitle className="text-base">{docDef?.label || doc.document_type_display || doc.document_type}</CardTitle>
                      <CardDescription className="text-[10px]">{doc.original_filename}</CardDescription>
                    </div>
                    {doc.ocr_confidence != null && (
                      <Badge variant="info" className="ml-auto text-[10px]">
                        OCR: {(doc.ocr_confidence * 100).toFixed(0)}%
                      </Badge>
                    )}
                  </div>
                </CardHeader>
                <CardContent className="space-y-3">
                  {Object.entries(fields).map(([key, val]) => {
                    const isStructured = typeof val === 'object' && val?.value !== undefined
                    const displayVal = isStructured ? val.value : val
                    const confidence = isStructured ? val.confidence : null
                    const editedVal = edits[key]

                    if (displayVal == null && editedVal == null) return null

                    return (
                      <div key={key} className="flex items-center gap-3">
                        <label className="text-xs font-medium text-muted-foreground capitalize w-36 flex-shrink-0">
                          {key.replace(/_/g, ' ')}
                        </label>
                        <div className="flex-1 relative">
                          <input
                            type="text"
                            value={editedVal !== undefined ? editedVal : (displayVal || '')}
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
        <Button variant="outline" onClick={onPrevStep}>
          <ArrowLeft className="w-4 h-4 mr-2" />
          Back to Upload
        </Button>
        <Button
          onClick={onNextStep}
          disabled={extractedDocs.length === 0}
          className="bg-gradient-to-r from-indigo-500 to-purple-500 text-white px-6"
        >
          <Send className="w-4 h-4 mr-2" />
          Submit Draft
        </Button>
      </div>
    </div>
  )
}

/* ────────────── STEP 3: Submit Draft ────────────── */

function SubmitStep({ profile, profileLoading, onPrevStep, onRegenerate }) {
  const [copied, setCopied] = useState(false)

  const handleCopy = () => {
    if (profile) {
      navigator.clipboard.writeText(JSON.stringify(profile.profile, null, 2))
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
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
      <Card className="bg-gradient-to-br from-emerald-50/30 to-teal-50/30 dark:from-emerald-950/20 dark:to-teal-950/20 border-emerald-200/50 dark:border-emerald-800/50">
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
                    profile.completeness >= 80 ? 'bg-gradient-to-r from-emerald-400 to-teal-400'
                    : profile.completeness >= 50 ? 'bg-gradient-to-r from-amber-400 to-orange-400'
                    : 'bg-gradient-to-r from-red-400 to-rose-400'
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
        <Button variant="outline" onClick={onPrevStep}>
          <ArrowLeft className="w-4 h-4 mr-2" />
          Back to Review
        </Button>
        <div className="flex gap-2">
          <Button variant="outline" onClick={onRegenerate} disabled={profileLoading}>
            <RefreshCw className={`w-4 h-4 mr-2 ${profileLoading ? 'animate-spin' : ''}`} />
            Regenerate
          </Button>
          {profile && (
            <Button className="bg-gradient-to-r from-emerald-500 to-teal-500 text-white px-6" onClick={handleDownload}>
              <Download className="w-4 h-4 mr-2" />
              Download Profile
            </Button>
          )}
        </div>
      </div>
    </div>
  )
}