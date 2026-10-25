'use client'

import { useState, useEffect, useCallback } from 'react'
import { motion } from 'framer-motion'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs'
import { Skeleton } from '@/components/ui/skeleton'
import AppShell from '@/components/AppShell'
import { withAdminRoute } from '@/lib/protected-route'
import {
  FileText, CheckCircle2, XCircle, Eye, Download, User,
  RefreshCw, Loader2, Clock, Bot, AlertCircle, CheckCheck,
  Search, GraduationCap, AlertTriangle, FileCheck,
  Users, X, Shield
} from 'lucide-react'

import { admin as adminApi } from '@/lib/api'

const STATUS_BADGE = {
  verified: 'success',
  rejected: 'destructive',
  uploaded: 'warning',
  processing: 'secondary',
  extraction_completed: 'default',
}

function DocumentReviewCard({ doc, remarks, setRemarks, verifying, onVerify, onView, onDownload }) {
  const mentorReview = doc.verification_details?.mentor_review;
  const isMentorApproved = mentorReview?.status === 'accepted' || mentorReview?.status === 'verified';

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-4">
      <Card className="border-border shadow-sm">
        <CardHeader className="pb-3 border-b border-border/50">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <div>
              <CardTitle className="text-sm font-display font-bold flex items-center gap-2">
                <User className="w-4 h-4 text-primary" /> {doc.student?.full_name || 'Candidate Document'}
              </CardTitle>
              <p className="text-[11px] text-muted-foreground mt-0.5">
                {doc.student?.email} {doc.student?.admission_id ? `· CAP ID: ${doc.student.admission_id}` : ''}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <Button variant="outline" size="sm" onClick={() => onView(doc.id)} className="h-8 text-xs">
                <Eye className="w-3.5 h-3.5 mr-1.5" /> View
              </Button>
              <Button variant="outline" size="sm" onClick={() => onDownload(doc.id, doc.original_filename)} className="h-8 text-xs">
                <Download className="w-3.5 h-3.5 mr-1.5" /> Download
              </Button>
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-4 pt-4">
          {/* Two-step verification banner: Mentor Recommendation */}
          {mentorReview ? (
            <div className={`p-3 rounded-xl border text-xs ${
              isMentorApproved 
                ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-900 dark:text-emerald-300' 
                : 'bg-destructive/10 border-destructive/20 text-destructive'
            }`}>
              <div className="flex items-center justify-between font-semibold">
                <span className="flex items-center gap-1.5">
                  <Shield className="w-3.5 h-3.5" /> Stage 1: Faculty Mentor Scrutiny
                </span>
                <Badge variant={isMentorApproved ? 'success' : 'destructive'} className="text-[10px] uppercase font-mono">
                  {mentorReview.status || 'Reviewed'}
                </Badge>
              </div>
              {mentorReview.notes && (
                <p className="mt-1.5 text-[11px] leading-relaxed text-muted-foreground">
                  <span className="font-semibold text-foreground">Mentor Remarks:</span> {mentorReview.notes}
                </p>
              )}
              {mentorReview.reviewed_at && (
                <p className="mt-1 text-[10px] text-muted-foreground/70">
                  Reviewed on {new Date(mentorReview.reviewed_at).toLocaleString()}
                </p>
              )}
            </div>
          ) : (
            <div className="p-2.5 rounded-lg bg-muted/40 border border-border/40 text-[11px] text-muted-foreground flex items-center justify-between">
              <span className="flex items-center gap-1.5">
                <Clock className="w-3.5 h-3.5 text-muted-foreground" /> Stage 1: Mentor Scrutiny Pending or Direct Submission
              </span>
              <span className="text-[10px] font-mono text-muted-foreground">Rule A-18 Admin Certifier</span>
            </div>
          )}

          {/* Document & Engine Metadata */}
          <div className="grid gap-2 sm:grid-cols-2 text-xs">
            {[
              ['Document Category', doc.document_type_display || doc.document_type?.replace(/_/g, ' ') || '—'],
              ['Source File', doc.original_filename],
              ['Extraction Engine', doc.ocr_engine || 'Multi-Tier Pipeline (PyMuPDF / GLM-OCR)'],
              ['OCR Confidence', doc.ocr_confidence != null ? `${Math.round(doc.ocr_confidence * 100)}%` : 'Direct Digital'],
              ['Classification Score', doc.classification_confidence != null ? `${Math.round(doc.classification_confidence * 100)}%` : '—'],
              ['Uploaded On', doc.created_at ? new Date(doc.created_at).toLocaleDateString() : '—'],
            ].map(([k, v]) => (
              <div key={k} className="p-2.5 rounded-lg bg-muted/40 border border-border/30">
                <p className="text-[10px] uppercase tracking-wider text-muted-foreground font-mono">{k}</p>
                <p className="font-medium text-foreground truncate mt-0.5">{v}</p>
              </div>
            ))}
          </div>

          <div>
            <label className="text-xs font-medium text-foreground mb-1.5 block">
              Official Scrutiny Remarks (Required for Defect Notice / Rejection)
            </label>
            <textarea value={remarks} onChange={e => setRemarks(e.target.value)}
              placeholder="Enter institutional reason or discrepancy notes for the candidate..."
              className="w-full h-20 px-3 py-2 text-xs rounded-lg border border-input bg-background resize-none focus:outline-none focus:ring-2 focus:ring-ring/30 transition-all" />
          </div>

          <div className="flex gap-2.5 pt-1">
            <Button className="flex-1 gap-1.5 text-xs font-semibold h-10" onClick={() => onVerify(doc.id, 'verified')} disabled={!!verifying}>
              {verifying ? <Loader2 className="w-4 h-4 animate-spin" /> : <CheckCheck className="w-4 h-4" />}
              Certify & Approve Document
            </Button>
            <Button variant="outline" className="flex-1 gap-1.5 text-xs font-semibold h-10 text-destructive border-destructive/30 hover:bg-destructive/10"
              onClick={() => onVerify(doc.id, 'rejected')} disabled={!!verifying}>
              <XCircle className="w-4 h-4" /> Reject with Defect Notice
            </Button>
          </div>
        </CardContent>
      </Card>
    </motion.div>
  )
}

function DocListItem({ doc, active, onClick }) {
  return (
    <button onClick={onClick}
      className={`w-full text-left p-3 rounded-xl border transition-all ${
        active 
          ? 'border-primary bg-primary/5 text-primary ring-1 ring-primary/20 shadow-xs' 
          : 'border-border hover:border-primary/30 bg-card hover:bg-accent/30'
      }`}>
      <div className="flex items-center gap-3">
        <div className={`h-9 w-9 rounded-lg flex items-center justify-center flex-shrink-0 ${
          active ? 'bg-primary text-primary-foreground' : 'bg-muted text-muted-foreground'
        }`}>
          <FileText className="w-4 h-4" />
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-xs font-semibold text-foreground truncate">
            {doc.document_type_display || doc.document_type?.replace(/_/g, ' ') || 'Document'}
          </p>
          <div className="flex items-center gap-1.5 mt-0.5">
            <span className="text-[10px] text-muted-foreground truncate font-mono">{doc.original_filename}</span>
            {doc.ocr_engine && (
              <span className="text-[9px] px-1 py-0.2 rounded bg-muted font-mono text-muted-foreground/80 flex-shrink-0">
                {doc.ocr_engine.includes('PyMuPDF') ? 'PDF' : doc.ocr_engine.includes('GLM') ? 'GLM' : 'Paddle'}
              </span>
            )}
          </div>
        </div>
        <Badge variant={STATUS_BADGE[doc.status] || 'secondary'} className="text-[10px] capitalize flex-shrink-0">
          {doc.status?.replace(/_/g, ' ')}
        </Badge>
      </div>
    </button>
  )
}

function AdminDocumentsPage() {
  return <AppShell><AdminDocumentsContent /></AppShell>
}

function AdminDocumentsContent() {
  const [allDocs, setAllDocs] = useState([])
  const [summary, setSummary] = useState([])
  const [loading, setLoading] = useState(true)
  const [tab, setTab] = useState('students')

  // Student list / detail state
  const [search, setSearch] = useState('')
  const [selectedStudent, setSelectedStudent] = useState(null)
  const [studentDocs, setStudentDocs] = useState([])
  const [studentLoading, setStudentLoading] = useState(false)
  const [selectedDoc, setSelectedDoc] = useState(null)
  const [verifying, setVerifying] = useState(null)
  const [remarks, setRemarks] = useState('')

  // Board result lookup state
  const [seatNumber, setSeatNumber] = useState('')
  const [motherName, setMotherName] = useState('')
  const [lookupLoading, setLookupLoading] = useState(false)
  const [lookupResult, setLookupResult] = useState(null)

  const loadSummary = useCallback(async () => {
    try {
      setSummary(await adminApi.documentSummary())
    } catch (e) { console.error(e) }
  }, [])

  const loadDocs = useCallback(async () => {
    try {
      setAllDocs(await adminApi.allDocuments())
    } catch (e) { console.error(e) }
  }, [])

  useEffect(() => {
    Promise.all([loadSummary(), loadDocs()]).finally(() => setLoading(false)) // eslint-disable-line react-hooks/set-state-in-effect
  }, [loadSummary, loadDocs])

  const handleRefresh = () => {
    setLoading(true)
    Promise.all([loadSummary(), loadDocs()]).finally(() => setLoading(false))
  }

  const handleVerify = async (docId, status) => {
    setVerifying(docId)
    try {
      const updated = await adminApi.verifyDocument(docId, status, remarks || undefined)
      setAllDocs(prev => prev.map(d => d.id === docId ? { ...d, status: updated.status } : d))
      setStudentDocs(prev => prev.map(d => d.id === docId ? { ...d, status: updated.status } : d))
      setSelectedDoc(null)
      setRemarks('')
      loadSummary()
    } catch (e) { console.error(e) }
    finally { setVerifying(null) }
  }

  const openStudent = async (student) => {
    setSelectedStudent(student)
    setSelectedDoc(null)
    setRemarks('')
    setStudentLoading(true)
    try {
      setStudentDocs(await adminApi.studentDocuments(student.id))
    } catch (e) { console.error(e); setStudentDocs([]) }
    finally { setStudentLoading(false) }
  }

  const closeStudent = () => {
    setSelectedStudent(null)
    setStudentDocs([])
    setSelectedDoc(null)
    setRemarks('')
  }

  const handleViewDoc = (docId) => {
    adminApi.viewDocumentBlob(docId)
      .then(blob => {
        const url = URL.createObjectURL(blob)
        window.open(url, '_blank')
      })
      .catch(console.error)
  }

  const handleDownloadDoc = async (docId, filename) => {
    try {
      const blob = await adminApi.downloadDocumentBlob(docId)
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = filename || 'document'
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      URL.revokeObjectURL(url)
    } catch (e) { console.error(e) }
  }

  const handleBoardLookup = async () => {
    if (!seatNumber.trim() || !motherName.trim()) return
    setLookupLoading(true)
    setLookupResult(null)
    try {
      setLookupResult(await adminApi.boardResultLookup(seatNumber, motherName))
    } catch (e) { console.error(e) }
    finally { setLookupLoading(false) }
  }

  const pending = allDocs.filter(d => d.status === 'uploaded' || d.status === 'processing' || d.status === 'extraction_completed')

  const stats = {
    pending: summary.reduce((acc, s) => acc + (s.documents_pending || 0), 0),
    verified: summary.reduce((acc, s) => acc + (s.documents_verified || 0), 0),
    rejected: summary.reduce((acc, s) => acc + (s.documents_rejected || 0), 0),
  }

  const filteredStudents = summary.filter(s =>
    (s.full_name || '').toLowerCase().includes(search.toLowerCase()) ||
    (s.email || '').toLowerCase().includes(search.toLowerCase()) ||
    (s.admission_id || '').toLowerCase().includes(search.toLowerCase())
  )

  if (loading) return (
    <div className="space-y-6">
      <Skeleton className="h-8 w-64" />
      <div className="grid gap-4 md:grid-cols-3">{[...Array(3)].map((_, i) => <Skeleton key={i} className="h-28 rounded-xl" />)}</div>
    </div>
  )

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-6">
      {/* Institutional Scrutiny Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-border/60">
        <div>
          <div className="flex items-center gap-2.5 mb-1">
            <div className="h-8 w-8 rounded-lg bg-primary flex items-center justify-center shadow-sm">
              <FileCheck className="w-4 h-4 text-primary-foreground" />
            </div>
            <h1 className="text-2xl sm:text-3xl font-display font-bold tracking-tight text-foreground">
              Document Scrutiny & Verification Desk
            </h1>
          </div>
          <p className="text-sm text-muted-foreground font-sans">
            Administrative scrutiny desk for candidate dossiers, multi-tier OCR validation, and board reconciliation
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={handleRefresh} className="h-9">
          <RefreshCw className="w-3.5 h-3.5 mr-1.5" /> Refresh
        </Button>
      </div>

      {/* Institutional Status Counters */}
      <div className="grid gap-4 sm:grid-cols-3">
        {[
          { label: 'Pending Administrative Scrutiny', value: stats.pending, color: 'text-amber-600 dark:text-amber-400', bg: 'bg-amber-500/10', Icon: Clock },
          { label: 'Officially Certified Verified', value: stats.verified, color: 'text-emerald-600 dark:text-emerald-400', bg: 'bg-emerald-500/10', Icon: CheckCircle2 },
          { label: 'Defect Notices / Rejected', value: stats.rejected, color: 'text-destructive', bg: 'bg-destructive/10', Icon: XCircle },
        ].map(({ label, value, color, bg, Icon }) => (
          <div key={label} className="rounded-xl border border-border bg-card p-4 flex items-center gap-3.5 shadow-xs">
            <div className={`h-10 w-10 rounded-xl ${bg} flex items-center justify-center flex-shrink-0`}>
              <Icon className={`w-5 h-5 ${color}`} />
            </div>
            <div>
              <p className="text-xs text-muted-foreground font-medium">{label}</p>
              <p className="text-xl font-display font-bold text-foreground mt-0.5">{value}</p>
            </div>
          </div>
        ))}
      </div>

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList className="bg-muted/70 p-1 rounded-xl">
          <TabsTrigger value="students" className="gap-1.5 text-xs font-medium">
            <Users className="w-3.5 h-3.5" /> Candidates
          </TabsTrigger>
          <TabsTrigger value="queue" className="gap-1.5 text-xs font-medium">
            <Clock className="w-3.5 h-3.5" /> Pending Scrutiny Queue
            {pending.length > 0 && <Badge variant="warning" className="ml-1 text-[10px] px-1.5 py-0">{pending.length}</Badge>}
          </TabsTrigger>
          <TabsTrigger value="board" className="gap-1.5 text-xs font-medium">
            <Search className="w-3.5 h-3.5" /> Board Result Reconciliation
          </TabsTrigger>
        </TabsList>

        {/* STUDENTS TAB */}
        <TabsContent value="students" className="mt-4">
          {selectedStudent ? (
            <div className="space-y-4">
              <Card>
                <CardHeader className="pb-3">
                  <div className="flex items-start justify-between flex-wrap gap-2">
                    <div>
                      <CardTitle className="text-lg flex items-center gap-2">
                        <User className="w-4 h-4" /> {selectedStudent.full_name}
                      </CardTitle>
                      <CardDescription className="mt-1">
                        {selectedStudent.email}
                        {selectedStudent.admission_id ? ` · ${selectedStudent.admission_id}` : ''}
                      </CardDescription>
                    </div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <Badge variant="info" className="text-[10px] capitalize">{selectedStudent.admission_status || 'pending'}</Badge>
                      <Badge variant="secondary" className="text-[10px]">
                        {selectedStudent.documents_verified}/{selectedStudent.documents_total} verified
                      </Badge>
                      {selectedStudent.documents_pending > 0 && (
                        <Badge variant="warning" className="text-[10px]">{selectedStudent.documents_pending} pending</Badge>
                      )}
                      {selectedStudent.documents_rejected > 0 && (
                        <Badge variant="destructive" className="text-[10px]">{selectedStudent.documents_rejected} rejected</Badge>
                      )}
                      <button onClick={closeStudent} className="p-1.5 -mr-1 rounded-lg text-muted-foreground hover:text-foreground hover:bg-accent transition-colors" aria-label="Close student view">
                        <X className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                </CardHeader>
              </Card>

              {studentLoading ? (
                <div className="space-y-2">
                  {[...Array(3)].map((_, i) => <Skeleton key={i} className="h-16 rounded-lg" />)}
                </div>
              ) : studentDocs.length === 0 ? (
                <div className="h-64 flex items-center justify-center border border-dashed border-border rounded-xl">
                  <div className="text-center">
                    <FileText className="w-10 h-10 text-muted-foreground/30 mx-auto mb-2" />
                    <p className="text-sm text-muted-foreground">No documents uploaded yet</p>
                  </div>
                </div>
              ) : (
                <div className="grid gap-6 lg:grid-cols-3">
                  <div className="lg:col-span-1 space-y-2">
                    <h2 className="text-sm font-semibold text-foreground mb-2">Documents ({studentDocs.length})</h2>
                    {studentDocs.map(doc => (
                      <DocListItem key={doc.id} doc={doc} active={selectedDoc?.id === doc.id} onClick={() => setSelectedDoc(doc)} />
                    ))}
                  </div>

                  <div className="lg:col-span-2">
                    {selectedDoc ? (
                      <DocumentReviewCard
                        doc={{ ...selectedDoc, student: selectedStudent }}
                        remarks={remarks}
                        setRemarks={setRemarks}
                        verifying={verifying}
                        onVerify={handleVerify}
                        onView={handleViewDoc}
                        onDownload={handleDownloadDoc}
                      />
                    ) : (
                      <div className="h-64 flex items-center justify-center border border-dashed border-border rounded-xl">
                        <div className="text-center">
                          <Eye className="w-10 h-10 text-muted-foreground/30 mx-auto mb-2" />
                          <p className="text-sm text-muted-foreground">Select a document to review</p>
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <Card>
              <CardHeader>
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div>
                    <CardTitle>Students</CardTitle>
                    <CardDescription>{summary.length} students with document uploads</CardDescription>
                  </div>
                  <div className="relative w-full sm:w-72">
                    <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
                    <input value={search} onChange={e => setSearch(e.target.value)}
                      placeholder="Search by name, email, admission ID..."
                      className="w-full h-10 pl-9 pr-3 rounded-lg border border-input bg-background text-sm focus:outline-none focus:ring-2 focus:ring-ring/30" />
                  </div>
                </div>
              </CardHeader>
              <CardContent className="p-0">
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-border bg-muted/50">
                        {['Student', 'Email', 'Admission ID', 'Documents', 'Status', ''].map(h => (
                          <th key={h} className="text-left py-3 px-4 font-medium text-muted-foreground whitespace-nowrap">{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {filteredStudents.map(s => (
                        <tr key={s.id} onClick={() => openStudent(s)}
                          className="border-b border-border hover:bg-accent/30 transition-colors cursor-pointer">
                          <td className="py-3 px-4">
                            <p className="font-medium text-foreground">{s.full_name}</p>
                          </td>
                          <td className="py-3 px-4 text-muted-foreground">{s.email}</td>
                          <td className="py-3 px-4 text-muted-foreground">{s.admission_id || '—'}</td>
                          <td className="py-3 px-4">
                            {s.documents_total === 0 ? (
                              <span className="text-xs text-muted-foreground">No documents</span>
                            ) : (
                              <div className="flex items-center gap-2 flex-wrap">
                                <span className="text-xs text-muted-foreground whitespace-nowrap">{s.documents_verified}/{s.documents_total} verified</span>
                                {s.documents_pending > 0 && <Badge variant="warning" className="text-[10px]">{s.documents_pending} pending</Badge>}
                                {s.documents_rejected > 0 && <Badge variant="destructive" className="text-[10px]">{s.documents_rejected} rejected</Badge>}
                              </div>
                            )}
                          </td>
                          <td className="py-3 px-4">
                            <Badge variant="info" className="text-[10px] capitalize">{s.admission_status || 'pending'}</Badge>
                          </td>
                          <td className="py-3 px-4">
                            <Button variant="ghost" size="sm" onClick={(e) => { e.stopPropagation(); openStudent(s) }}>
                              Review
                            </Button>
                          </td>
                        </tr>
                      ))}
                      {filteredStudents.length === 0 && (
                        <tr>
                          <td colSpan={6} className="py-12 text-center">
                            <Users className="w-12 h-12 text-muted-foreground/40 mx-auto mb-3" />
                            <p className="text-muted-foreground">No students found</p>
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>
          )}
        </TabsContent>

        {/* PENDING QUEUE TAB */}
        <TabsContent value="queue" className="mt-4">
          <div className="grid gap-6 lg:grid-cols-3">
            <div className="lg:col-span-1 space-y-2">
              <h2 className="text-sm font-semibold text-foreground mb-2">Awaiting Review ({pending.length})</h2>
              {pending.length === 0 ? (
                <div className="text-center py-10">
                  <FileCheck className="w-10 h-10 text-emerald-500 mx-auto mb-2" />
                  <p className="text-sm text-muted-foreground">All clear!</p>
                </div>
              ) : pending.map(doc => (
                <button key={doc.id} onClick={() => setSelectedDoc(doc)}
                  className={`w-full text-left p-3 rounded-xl border transition-all ${
                    selectedDoc?.id === doc.id 
                      ? 'border-primary bg-primary/5 text-primary ring-1 ring-primary/20 shadow-xs' 
                      : 'border-border hover:border-primary/30 bg-card hover:bg-accent/30'
                  }`}>
                  <div className="flex items-center gap-3">
                    <div className={`h-9 w-9 rounded-lg flex items-center justify-center flex-shrink-0 ${
                      selectedDoc?.id === doc.id ? 'bg-primary text-primary-foreground' : 'bg-amber-500/10 text-amber-600 dark:text-amber-400'
                    }`}>
                      <FileText className="w-4 h-4" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-xs font-semibold text-foreground truncate">{doc.document_type_display || doc.document_type?.replace(/_/g, ' ') || 'Document'}</p>
                      <p className="text-[11px] text-muted-foreground truncate">{doc.student?.full_name || 'Candidate'}</p>
                      <div className="flex items-center gap-1.5 mt-0.5">
                        <span className="text-[10px] text-muted-foreground truncate font-mono">{doc.original_filename}</span>
                        {doc.ocr_engine && (
                          <span className="text-[9px] px-1 py-0.2 rounded bg-muted font-mono text-muted-foreground/80 flex-shrink-0">
                            {doc.ocr_engine.includes('PyMuPDF') ? 'PDF' : doc.ocr_engine.includes('GLM') ? 'GLM' : 'Paddle'}
                          </span>
                        )}
                      </div>
                    </div>
                    <Badge variant="warning" className="text-[10px] flex-shrink-0">Pending Scrutiny</Badge>
                  </div>
                </button>
              ))}
            </div>

            <div className="lg:col-span-2">
              {selectedDoc ? (
                <DocumentReviewCard
                  doc={selectedDoc}
                  remarks={remarks}
                  setRemarks={setRemarks}
                  verifying={verifying}
                  onVerify={handleVerify}
                  onView={handleViewDoc}
                  onDownload={handleDownloadDoc}
                />
              ) : (
                <div className="h-64 flex items-center justify-center border border-dashed border-border rounded-xl">
                  <div className="text-center">
                    <Eye className="w-10 h-10 text-muted-foreground/30 mx-auto mb-2" />
                    <p className="text-xs font-medium text-muted-foreground">Select a dossier from the queue to initiate scrutiny</p>
                  </div>
                </div>
              )}
            </div>
          </div>
        </TabsContent>

        {/* BOARD RESULT LOOKUP TAB */}
        <TabsContent value="board" className="mt-4">
          <div className="max-w-xl mx-auto space-y-6">
            <Card className="bg-card border-border shadow-sm">
              <CardHeader>
                <div className="flex items-center gap-2">
                  <GraduationCap className="w-5 h-5 text-primary" />
                  <CardTitle className="font-display">State Board Result Reconciliation</CardTitle>
                </div>
                <CardDescription className="text-xs">
                  Query OCR-extracted marksheet records and cross-verify Maharashtra State Board HSC/SSC ledger data.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-3">
                  <div>
                    <label className="text-xs font-medium text-muted-foreground block mb-1.5">Candidate Seat / Roll Number</label>
                    <input value={seatNumber} onChange={e => setSeatNumber(e.target.value)}
                      placeholder="e.g. M012845 or A123456"
                      className="w-full h-10 px-3 rounded-lg border border-input bg-background text-xs focus:outline-none focus:ring-2 focus:ring-ring/30" />
                  </div>
                  <div>
                    <label className="text-xs font-medium text-muted-foreground block mb-1.5">Mother&apos;s Name (As per Admit Card)</label>
                    <input value={motherName} onChange={e => setMotherName(e.target.value)}
                      placeholder="e.g. Sunita"
                      onKeyDown={e => e.key === 'Enter' && handleBoardLookup()}
                      className="w-full h-10 px-3 rounded-lg border border-input bg-background text-xs focus:outline-none focus:ring-2 focus:ring-ring/30" />
                  </div>
                  <Button className="w-full gap-2 text-xs font-semibold h-10" onClick={handleBoardLookup} disabled={lookupLoading || !seatNumber.trim() || !motherName.trim()}>
                    {lookupLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
                    Reconcile Board Record
                  </Button>
                </div>

                {lookupResult && (
                  <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="mt-4">
                    {lookupResult.found ? (
                      <div className="space-y-3">
                        <div className={`flex items-center gap-3 p-3 rounded-lg ${lookupResult.verification_status === 'matched' ? 'bg-emerald-500/10 border border-emerald-500/20 text-emerald-900 dark:text-emerald-300' : 'bg-amber-500/10 border border-amber-500/20 text-amber-900 dark:text-amber-300'}`}>
                          {lookupResult.verification_status === 'matched'
                            ? <CheckCircle2 className="w-5 h-5 text-emerald-600 dark:text-emerald-400 flex-shrink-0" />
                            : <AlertTriangle className="w-5 h-5 text-amber-600 dark:text-amber-400 flex-shrink-0" />}
                          <div>
                            <p className="text-xs font-semibold">{lookupResult.verification_status === 'matched' ? 'OCR & Ledger Match Confirmed' : 'Partial Match — Manual Scrutiny Recommended'}</p>
                            {lookupResult.note && <p className="text-[11px] text-muted-foreground">{lookupResult.note}</p>}
                          </div>
                        </div>

                        <div className="grid gap-2 p-3 rounded-lg bg-muted/40 border border-border/40">
                          <p className="text-xs font-semibold text-foreground">Candidate Identity</p>
                          {[
                            ['Full Name', lookupResult.student?.full_name],
                            ['Email', lookupResult.student?.email],
                            ['Admission Status', lookupResult.student?.admission_status],
                          ].map(([k, v]) => v ? (
                            <div key={k} className="flex justify-between py-1 border-b border-border/40 text-xs">
                              <span className="text-muted-foreground">{k}</span>
                              <span className="font-medium text-foreground capitalize">{v?.replace(/_/g, ' ')}</span>
                            </div>
                          ) : null)}

                          <p className="text-xs font-semibold text-foreground mt-2">Board Record Ledger</p>
                          {[
                            ['Seat Number', lookupResult.board_data?.seat_number],
                            ['Student Name', lookupResult.board_data?.student_name],
                            ['Mother Name', lookupResult.board_data?.mother_name],
                            ['Board / Division', lookupResult.board_data?.board],
                            ['Aggregate Percentage', lookupResult.board_data?.percentage],
                            ['Total Marks', lookupResult.board_data?.marks],
                            ['Passing Year', lookupResult.board_data?.year],
                            ['Result Status', lookupResult.board_data?.result],
                          ].map(([k, v]) => v ? (
                            <div key={k} className="flex justify-between py-1 border-b border-border/40 text-xs">
                              <span className="text-muted-foreground">{k}</span>
                              <span className="font-mono font-medium text-foreground">{v}</span>
                            </div>
                          ) : null)}
                        </div>
                      </div>
                    ) : (
                      <div className="p-4 rounded-lg bg-destructive/10 border border-destructive/20 flex items-start gap-3">
                        <XCircle className="w-5 h-5 text-destructive flex-shrink-0 mt-0.5" />
                        <div>
                          <p className="text-xs font-semibold text-destructive">Record Reconciliation Not Found</p>
                          <p className="text-[11px] text-muted-foreground mt-1">{lookupResult.message}</p>
                        </div>
                      </div>
                    )}
                  </motion.div>
                )}
              </CardContent>
            </Card>

            <div className="p-4 rounded-xl border border-border bg-card/60 shadow-xs">
              <div className="flex items-start gap-3">
                <FileCheck className="w-5 h-5 text-primary flex-shrink-0 mt-0.5" />
                <div>
                  <p className="text-xs font-semibold text-foreground">Multi-Tier Reconciliation Logic</p>
                  <ul className="text-[11px] text-muted-foreground mt-1.5 space-y-1">
                    <li>• Searches structured OCR extractions from candidate-uploaded marksheets</li>
                    <li>• Performs fuzzy-matching against guardian and mother names to tolerate transliteration drift</li>
                    <li>• Cross-checks passing criteria and percentage totals before administrative sign-off</li>
                  </ul>
                </div>
              </div>
            </div>
          </div>
        </TabsContent>
      </Tabs>
    </motion.div>
  )
}

export default withAdminRoute(AdminDocumentsPage)
