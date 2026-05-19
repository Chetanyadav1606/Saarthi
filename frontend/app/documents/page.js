'use client'

import { useState, useEffect } from 'react'
import AppShell from '@/components/AppShell'
import { useAuth } from '@/lib/auth'
import { api, documents as docsApi, API_BASE } from '@/lib/api'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from '@/components/ui/dialog'
import { motion } from 'framer-motion'
import { Trash2 } from 'lucide-react'
import {
  FileText, Upload, CheckCircle, XCircle, Clock, Loader2,
  AlertCircle, Download, Eye, Shield, ChevronDown, ChevronUp,
  BookOpen, Fingerprint, CreditCard, Users, MapPin, Award,
  GraduationCap, UserCheck, Building, FileSpreadsheet, Zap
} from 'lucide-react'

const STATUS_UI = {
  uploaded: { label: 'Uploaded', className: 'text-blue-600 bg-blue-100 dark:bg-blue-500/10', Icon: Clock },
  processing: { label: 'Processing', className: 'text-amber-600 bg-amber-100 dark:bg-amber-500/10', Icon: Loader2 },
  verified: { label: 'Verified', className: 'text-emerald-600 bg-emerald-100 dark:bg-emerald-500/10', Icon: CheckCircle },
  rejected: { label: 'Rejected', className: 'text-red-600 bg-red-100 dark:bg-red-500/10', Icon: XCircle },
}

const CHECKLIST_ICONS = {
  ssc_marksheet: BookOpen,
  hsc_marksheet: GraduationCap,
  jee_scorecard: Award,
  mht_cet_scorecard: Award,
  aadhaar: Fingerprint,
  pan_card: CreditCard,
  domicile: MapPin,
  caste_certificate: Users,
  non_creamy_layer: FileSpreadsheet,
  income_certificate: CreditCard,
  transfer_certificate: Building,
  migration_certificate: Building,
  gap_affidavit: FileText,
  photo: UserCheck,
  signature: FileSpreadsheet,
  ews_certificate: Users,
  previous_degree: BookOpen,
  diploma_marksheet: BookOpen,
}

const DOC_TYPE_DISPLAY = {
  ssc_marksheet: 'SSC (10th) Marksheet',
  hsc_marksheet: 'HSC (12th) Marksheet',
  jee_scorecard: 'JEE Main Scorecard',
  mht_cet_scorecard: 'MHT-CET Scorecard',
  aadhaar: 'Aadhaar Card',
  pan_card: 'PAN Card',
  domicile: 'Domicile Certificate',
  caste_certificate: 'Caste Certificate',
  non_creamy_layer: 'Non-Creamy Layer Certificate',
  income_certificate: 'Income Certificate',
  transfer_certificate: 'Transfer Certificate',
  migration_certificate: 'Migration Certificate',
  gap_affidavit: 'Gap Affidavit',
  photo: 'Passport-size Photo',
  signature: 'Signature',
  ews_certificate: 'EWS Certificate',
  previous_degree: 'Previous Degree Marksheet',
  diploma_marksheet: 'Diploma Marksheet',
}

export default function DocumentsPage() {
  return <AppShell><DocumentsContent /></AppShell>
}

function DocumentsContent() {
  const { user } = useAuth()
  const [docs, setDocs] = useState([])
  const [checklist, setChecklist] = useState([])
  const [loading, setLoading] = useState(true)
  const [checklistLoading, setChecklistLoading] = useState(true)
  const [uploading, setUploading] = useState(false)
  const [expandedDoc, setExpandedDoc] = useState(null)
  const [uploadModalOpen, setUploadModalOpen] = useState(false)
  const [selectedDocType, setSelectedDocType] = useState(null)
  const [uploadError, setUploadError] = useState(null)
  const [fetchError, setFetchError] = useState(null)

  const fetchAll = async () => {
    try {
      setFetchError(null)
      const [docsList, checklistData] = await Promise.all([
        docsApi.listMine(),
        docsApi.checklist(),
      ])
      setDocs(docsList)
      setChecklist(checklistData)
    } catch (err) {
      console.error(err)
      setFetchError('Could not load your documents. Make sure the backend server is running.')
    } finally {
      setLoading(false)
      setChecklistLoading(false)
    }
  }

  useEffect(() => {
    fetchAll()
  }, [])

  const handleUpload = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    setUploading(true)
    setUploadError(null)
    try {
      const formData = new FormData()
      formData.append('file', file)
      if (selectedDocType) {
        formData.append('document_type', selectedDocType)
      }
      await docsApi.upload(formData)
      setSelectedDocType(null)
      fetchAll()
      setUploadModalOpen(false)
    } catch (err) {
      setUploadError(err.message || 'Upload failed. Please try again.')
    } finally {
      setUploading(false)
      e.target.value = ''
    }
  }

  const handleView = async (docId) => {
    try {
      const token = localStorage.getItem('token')
      const res = await fetch(`${API_BASE}/documents/${docId}/file`, {
        headers: { Authorization: `Bearer ${token}` }
      })
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}))
        throw new Error(errData.detail || 'Failed to load file from server')
      }
      const blob = await res.blob()
      const url = URL.createObjectURL(blob)
      window.open(url, '_blank')
    } catch (e) {
      console.error('View Document Error:', e)
      alert(`Could not view document: ${e.message}`)
    }
  }

  const handleDelete = async (docId) => {
    if (!confirm('Are you sure you want to delete this document? You will need to re-upload it.')) return
    try {
      const token = localStorage.getItem('token')
      const res = await fetch(`${API_BASE}/documents/${docId}`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${token}` }
      })
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}))
        throw new Error(errData.detail || 'Failed to delete from server')
      }
      fetchAll()
    } catch (e) {
      console.error('Delete Document Error:', e)
      alert(`Could not delete document: ${e.message}`)
    }
  }

  const handleProcessOCR = async (docId) => {
    try {
      await docsApi.processOCR(docId)
      fetchAll()
    } catch (err) {
      console.error(err)
    }
  }

  if (loading && checklistLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-48" />
        <div className="grid gap-4 md:grid-cols-4">
          {[...Array(4)].map((_, i) => <Skeleton key={i} className="h-24 rounded-xl" />)}
        </div>
        <Skeleton className="h-64 rounded-xl" />
      </div>
    )
  }

  const verified = docs.filter((d) => d.status === 'verified').length
  const pending = docs.filter((d) => d.status !== 'verified').length
  const completionPct = checklist?.completion_percentage ?? 0
  const missingCount = checklist?.required_documents?.filter(d => d.status === 'missing').length ?? 0
  const uploadedCount = docs.length

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5 mb-1">
            <div className="h-8 w-8 rounded-lg bg-gradient-to-br from-blue-500 to-cyan-600 flex items-center justify-center">
              <FileText className="w-4 h-4 text-white" />
            </div>
            <h1 className="text-2xl sm:text-3xl font-bold text-foreground">My Documents</h1>
          </div>
          <p className="text-muted-foreground">Upload and manage your admission documents</p>
        </div>
        <div>
          <input id="doc-upload" type="file" className="hidden" onChange={handleUpload} accept=".pdf,.jpg,.jpeg,.png,.webp" disabled={uploading} />
          <Button 
            className="relative" 
            disabled={uploading} 
            onClick={() => setUploadModalOpen(true)}
          >
            {uploading ? <Loader2 className="w-4 h-4 animate-spin mr-1.5" /> : <Upload className="w-4 h-4 mr-1.5" />}
            {uploading ? 'Uploading...' : 'Upload Document'}
          </Button>
        </div>
      </div>

      {fetchError && (
        <div className="p-3 rounded-xl bg-red-50 dark:bg-red-950/20 border border-red-200 dark:border-red-800/50 flex items-start gap-2.5">
          <AlertCircle className="w-4 h-4 text-red-500 flex-shrink-0 mt-0.5" />
          <div className="flex-1">
            <p className="text-xs font-medium text-red-700 dark:text-red-300">{fetchError}</p>
            <p className="text-[10px] text-red-600/70 dark:text-red-400/70 mt-0.5">
              The API server may be offline. Check that <code className="text-[10px] bg-red-100 dark:bg-red-900/30 px-1 rounded">backend</code> is running on port 8000.
            </p>
          </div>
          <button onClick={fetchAll} className="text-[10px] text-red-600 hover:text-red-800 dark:text-red-400 underline flex-shrink-0">
            Retry
          </button>
        </div>
      )}

      {uploadError && (
        <div className="p-3 rounded-xl bg-red-50 dark:bg-red-950/20 border border-red-200 dark:border-red-800/50 flex items-start gap-2.5">
          <AlertCircle className="w-4 h-4 text-red-500 flex-shrink-0 mt-0.5" />
          <p className="text-xs text-red-700 dark:text-red-300">{uploadError}</p>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-4">
        <div className="stats-card">
          <div className="flex items-center gap-3">
            <div className="h-10 w-10 rounded-xl bg-blue-100 dark:bg-blue-500/10 flex items-center justify-center">
              <FileText className="w-5 h-5 text-blue-600 dark:text-blue-400" />
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Total</p>
              <p className="text-xl font-bold text-foreground">{uploadedCount}</p>
            </div>
          </div>
        </div>
        <div className="stats-card">
          <div className="flex items-center gap-3">
            <div className="h-10 w-10 rounded-xl bg-emerald-100 dark:bg-emerald-500/10 flex items-center justify-center">
              <CheckCircle className="w-5 h-5 text-emerald-600 dark:text-emerald-400" />
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Verified</p>
              <p className="text-xl font-bold text-foreground">{verified}</p>
            </div>
          </div>
        </div>
        <div className="stats-card">
          <div className="flex items-center gap-3">
            <div className="h-10 w-10 rounded-xl bg-amber-100 dark:bg-amber-500/10 flex items-center justify-center">
              <Clock className="w-5 h-5 text-amber-600 dark:text-amber-400" />
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Pending</p>
              <p className="text-xl font-bold text-foreground">{pending}</p>
            </div>
          </div>
        </div>
        <div className="stats-card">
          <div className="flex items-center gap-3">
            <div className={`h-10 w-10 rounded-xl flex items-center justify-center ${
              completionPct === 100
                ? 'bg-emerald-100 dark:bg-emerald-500/10'
                : 'bg-violet-100 dark:bg-violet-500/10'
            }`}>
              <Zap className={`w-5 h-5 ${
                completionPct === 100
                  ? 'text-emerald-600 dark:text-emerald-400'
                  : 'text-violet-600 dark:text-violet-400'
              }`} />
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Checklist</p>
              <p className="text-xl font-bold text-foreground">{completionPct}%</p>
            </div>
          </div>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <div className="lg:col-span-3 space-y-6">
          {checklist && checklist.required_documents && checklist.required_documents.length > 0 && (
            <Card>
              <CardHeader className="pb-3">
                <div className="flex items-center justify-between">
                  <div>
                    <CardTitle>Required Documents Checklist</CardTitle>
                    <CardDescription>
                      {completionPct < 100
                        ? `${missingCount} document(s) still needed`
                        : 'All required documents uploaded!'}
                    </CardDescription>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <div className="w-24 h-2 rounded-full bg-accent overflow-hidden">
                      <div
                        className={`h-full rounded-full transition-all ${
                          completionPct === 100 ? 'bg-emerald-500' : 'bg-primary'
                        }`}
                        style={{ width: `${completionPct}%` }}
                      />
                    </div>
                    <span className="text-xs font-medium text-muted-foreground">{completionPct}%</span>
                  </div>
                </div>
              </CardHeader>
              <CardContent className="p-0">
                <div className="divide-y divide-border">
                  {checklist.required_documents.map((item) => {
                    const Icon = CHECKLIST_ICONS[item.type] || FileText
                    const isUploaded = item.status !== 'missing'
                    const isVerified = item.status === 'verified'
                    const isRejected = item.status === 'rejected'
                    return (
                      <div
                        key={item.type}
                        className={`flex items-center gap-3 p-3.5 transition-colors ${
                          isUploaded ? 'hover:bg-accent/30' : ''
                        }`}
                      >
                        <div className={`flex-shrink-0 w-5 h-5 rounded border-2 flex items-center justify-center ${
                          (isVerified || isUploaded)
                            ? 'border-emerald-500 bg-emerald-500'
                            : 'border-muted-foreground/30'
                        }`}>
                          {(isVerified || isUploaded) ? (
                            <CheckCircle className="w-3.5 h-3.5 text-white" />
                          ) : null}
                        </div>
                        <div className="h-8 w-8 rounded-lg bg-accent/50 flex items-center justify-center flex-shrink-0">
                          <Icon className="w-4 h-4 text-muted-foreground" />
                        </div>
                        <div className="flex-1 min-w-0">
                          <p className={`text-sm font-medium ${isUploaded ? 'text-foreground' : 'text-muted-foreground'}`}>
                            {item.display_name}
                          </p>
                          <p className="text-[10px] text-muted-foreground">
                            {item.status === 'verified' && 'Verified'}
                            {item.status === 'uploaded' && 'Uploaded — Awaiting verification'}
                            {item.status === 'rejected' && 'Rejected — upload again'}
                            {item.status === 'missing' && 'Remaining'}
                          </p>
                        </div>
                        {isRejected && (
                          <Badge variant="destructive" className="text-[10px]">Rejected</Badge>
                        )}
                      </div>
                    )
                  })}
                </div>
              </CardContent>
            </Card>
          )}

          <Card>
            <CardHeader>
              <CardTitle>Uploaded Documents</CardTitle>
              <CardDescription>Documents submitted for admission verification</CardDescription>
            </CardHeader>
            <CardContent className="p-0">
              {docs.length === 0 ? (
                <div className="py-12 text-center">
                  <FileText className="w-12 h-12 text-muted-foreground/30 mx-auto mb-3" />
                  <p className="text-sm font-medium text-foreground">No documents uploaded yet</p>
                  <p className="text-xs text-muted-foreground mt-1">Upload your marksheets, certificates, and ID proof</p>
                </div>
              ) : (
                <div className="divide-y divide-border">
                  {docs.map((doc) => {
                    const status = STATUS_UI[doc.status] || STATUS_UI.uploaded
                    const Icon = status.Icon
                    const isExpanded = expandedDoc === doc.id
                    const fields = doc.extracted_fields || {}
                    const hasFields = Object.keys(fields).length > 0
                    return (
                      <div key={doc.id}>
                        <div className="flex items-center gap-4 p-4 hover:bg-accent/30 transition-colors">
                          <div className="h-10 w-10 rounded-xl bg-gradient-to-br from-slate-100 to-slate-200 dark:from-slate-800 dark:to-slate-900 flex items-center justify-center flex-shrink-0">
                            <FileText className="w-5 h-5 text-muted-foreground" />
                          </div>
                          <div className="flex-1 min-w-0">
                            <p className="text-sm font-medium text-foreground truncate">
                              {doc.type_display || doc.original_filename || doc.filename || 'Document'}
                            </p>
                            <p className="text-xs text-muted-foreground">
                              {doc.original_filename}
                              {doc.file_size_bytes ? ` · ${(doc.file_size_bytes / 1024).toFixed(1)} KB` : ''}
                            </p>
                            {doc.classification_confidence != null && (
                              <p className="text-[10px] text-muted-foreground mt-0.5">
                                Classified as: <span className="font-medium">{doc.type_display || doc.document_type}</span>
                                {doc.classification_confidence && ` (${(doc.classification_confidence * 100).toFixed(0)}% confidence)`}
                              </p>
                            )}
                          </div>
                          <div className="flex items-center gap-2">
                            <span className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium ${status.className}`}>
                              <Icon className={`w-3 h-3 ${doc.status === 'processing' ? 'animate-spin' : ''}`} />
                              {status.label}
                            </span>
                            {doc.status === 'rejected' && doc.rejection_reason && (
                              <Badge variant="outline" className="text-[10px]">{doc.rejection_reason}</Badge>
                            )}
                          </div>
                          <div className="flex items-center gap-1 ml-2">
                            <Button 
                              variant="ghost" 
                              size="icon-sm" 
                              onClick={() => handleView(doc.id)}
                              title="View Document"
                            >
                              <Eye className="w-4 h-4 text-slate-500" />
                            </Button>
                            {doc.status !== 'verified' && (
                              <Button 
                                variant="ghost" 
                                size="icon-sm" 
                                onClick={() => handleDelete(doc.id)}
                                title="Delete Document"
                              >
                                <Trash2 className="w-4 h-4 text-red-500" />
                              </Button>
                            )}
                            {hasFields && (
                              <Button
                                variant="ghost"
                                size="icon-sm"
                                onClick={() => setExpandedDoc(isExpanded ? null : doc.id)}
                                title="Toggle Extracted Fields"
                              >
                                {isExpanded ? <ChevronUp className="w-4 h-4 text-slate-500" /> : <ChevronDown className="w-4 h-4 text-slate-500" />}
                              </Button>
                            )}
                          </div>
                        </div>
                        {isExpanded && hasFields && (
                          <div className="px-4 pb-4 pt-0">
                            <div className="ml-14 p-3 rounded-lg bg-accent/30 border border-border">
                              <p className="text-xs font-medium text-muted-foreground mb-2">Extracted Information</p>
                              <div className="grid grid-cols-2 gap-x-4 gap-y-1.5">
                                {Object.entries(fields).map(([key, value]) => (
                                  value != null && value !== '' && (
                                    <div key={key} className="flex items-center gap-1.5">
                                      <span className="text-[10px] font-medium text-muted-foreground capitalize">
                                        {key.replace(/_/g, ' ')}:
                                      </span>
                                      <span className="text-xs text-foreground truncate">
                                        {String(value)}
                                      </span>
                                    </div>
                                  )
                                ))}
                              </div>
                              <div className="mt-2 flex gap-2">
                                {doc.ocr_confidence != null && (
                                  <Badge variant="info" className="text-[10px]">
                                    OCR: {(doc.ocr_confidence * 100).toFixed(0)}%
                                  </Badge>
                                )}
                                {doc.classification_confidence != null && (
                                  <Badge variant="info" className="text-[10px]">
                                    Classification: {(doc.classification_confidence * 100).toFixed(0)}%
                                  </Badge>
                                )}
                              </div>
                            </div>
                          </div>
                        )}
                      </div>
                    )
                  })}
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        <div className="lg:col-span-2 space-y-4">
          <Card className="bg-gradient-to-br from-blue-50/50 to-indigo-50/50 dark:from-blue-950/20 dark:to-indigo-950/20 border-blue-200/50 dark:border-blue-800/50">
            <CardContent className="p-5">
              <div className="flex items-start gap-3">
                <Shield className="w-5 h-5 text-blue-500 flex-shrink-0 mt-0.5" />
                <div>
                  <h3 className="text-sm font-semibold text-foreground">AI Document Verification</h3>
                  <p className="text-xs text-muted-foreground mt-1 leading-relaxed">
                    Uploaded documents are automatically scanned using AI-powered OCR. The system classifies,
                    extracts key information, and marks them for admin verification.
                  </p>
                  <div className="flex flex-wrap gap-1.5 mt-2">
                    <Badge variant="success" className="text-[10px]">Auto-classified</Badge>
                    <Badge variant="info" className="text-[10px]">Field Extraction</Badge>
                  </div>
                </div>
              </div>
            </CardContent>
          </Card>

          {docs.filter(d => d.extracted_fields && Object.keys(d.extracted_fields).length > 0).length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Extracted Data Summary</CardTitle>
                <CardDescription>Information extracted from your documents</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {docs.filter(d => d.extracted_fields && Object.keys(d.extracted_fields).length > 0).map((doc) => {
                  const fields = doc.extracted_fields
                  return (
                    <div key={doc.id} className="p-3 rounded-lg bg-accent/30 space-y-1">
                      <p className="text-xs font-medium text-foreground">{doc.type_display || doc.document_type}</p>
                      {Object.entries(fields).slice(0, 4).map(([key, value]) => (
                        value != null && value !== '' && (
                          <div key={key} className="flex justify-between text-xs">
                            <span className="text-muted-foreground capitalize">{key.replace(/_/g, ' ')}</span>
                            <span className="text-foreground font-medium truncate ml-2">{String(value)}</span>
                          </div>
                        )
                      ))}
                    </div>
                  )
                })}
              </CardContent>
            </Card>
          )}

          <Card>
            <CardHeader>
              <CardTitle>Quick Tips</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs text-muted-foreground">
              <p>• Upload clear, legible scans (not photos of screens)</p>
              <p>• Accepted formats: PDF, JPG, PNG</p>
              <p>• Max file size: 10 MB per document</p>
              <p>• All documents should be in portrait orientation</p>
              <p>• Self-attested copies are acceptable for upload</p>
            </CardContent>
          </Card>
        </div>
      </div>

      <Dialog open={uploadModalOpen} onOpenChange={setUploadModalOpen}>
        <DialogContent aria-describedby={undefined} className="sm:max-w-xl">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <Upload className="w-5 h-5 text-indigo-500" />
              Upload Documents
            </DialogTitle>
            <DialogDescription>
              Select the specific document you wish to upload or re-upload from the checklist below.
            </DialogDescription>
          </DialogHeader>
          <div className="max-h-[60vh] overflow-y-auto pr-2">
            <div className="space-y-3">
              {checklist?.required_documents?.map((item) => {
                const isUploaded = item.status !== 'missing'
                const isVerified = item.status === 'verified'
                const uploadedDoc = docs.find((d) => d.document_type === item.type)
                
                return (
                  <div key={item.type} className="flex items-center justify-between p-3 rounded-lg border border-border bg-card">
                    <div>
                      <p className="text-sm font-medium text-foreground">{item.display_name}</p>
                      <p className="text-xs text-muted-foreground mt-0.5">
                        {isVerified ? 'Verified' : isUploaded ? 'Uploaded' : 'Remaining'}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      {isUploaded ? (
                        <>
                          <Button 
                            variant="ghost" 
                            size="icon" 
                            onClick={() => handleView(uploadedDoc?.id)}
                            title="View Document"
                          >
                            <Eye className="w-4 h-4 text-slate-500" />
                          </Button>
                          {!isVerified && (
                            <Button 
                              variant="ghost" 
                              size="icon" 
                              onClick={() => handleDelete(uploadedDoc?.id)}
                              title="Delete Document"
                            >
                              <Trash2 className="w-4 h-4 text-red-500" />
                            </Button>
                          )}
                        </>
                      ) : (
                        <Button 
                          variant="default" 
                          size="sm"
                          onClick={() => {
                            setSelectedDocType(item.type)
                            document.getElementById('doc-upload').click()
                          }}
                          disabled={uploading}
                        >
                          {uploading && selectedDocType === item.type ? (
                            <Loader2 className="w-3 h-3 animate-spin mr-2" />
                          ) : (
                            <Upload className="w-3 h-3 mr-2" />
                          )}
                          Upload
                        </Button>
                      )}
                    </div>
                  </div>
                )
              })}
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </motion.div>
  )
}