'use client'

import { useState, useEffect, useCallback } from 'react'
import { useParams, useRouter } from 'next/navigation'
import { mentor as mentorApi } from '@/lib/api'
import { withMentorRoute } from '@/lib/protected-route'
import AppShell from '@/components/AppShell'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter, DialogDescription } from '@/components/ui/dialog'
import { Skeleton } from '@/components/ui/skeleton'
import { Textarea } from '@/components/ui/textarea'
import {
  User, Mail, Phone, Calendar, MapPin, GraduationCap,
  BookOpen, Target, FileText, CheckCircle2, XCircle, Clock, Eye,
  Download, Globe, Building2, AlertTriangle, TrendingUp, ShieldCheck, Send
} from 'lucide-react'

const STATUS_COLORS = {
  not_applied: 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400',
  applied: 'bg-blue-100 text-blue-700 dark:bg-blue-500/10 dark:text-blue-400',
  documents_uploaded: 'bg-amber-100 text-amber-700 dark:bg-amber-500/10 dark:text-amber-400',
  documents_verified: 'bg-indigo-100 text-indigo-700 dark:bg-indigo-500/10 dark:text-indigo-400',
  approved: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-400',
  rejected: 'bg-red-100 text-red-700 dark:bg-red-500/10 dark:text-red-400',
  enrolled: 'bg-purple-100 text-purple-700 dark:bg-purple-500/10 dark:text-purple-400',
}

const DOC_STATUS_STYLES = {
  uploaded: { label: 'Uploaded', cls: 'bg-amber-100 text-amber-700 dark:bg-amber-500/10 dark:text-amber-400' },
  processing: { label: 'Processing', cls: 'bg-blue-100 text-blue-700 dark:bg-blue-500/10 dark:text-blue-400' },
  extraction_completed: { label: 'Awaiting Review', cls: 'bg-indigo-100 text-indigo-700 dark:bg-indigo-500/10 dark:text-indigo-400' },
  verified: { label: 'Verified', cls: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-400' },
  rejected: { label: 'Rejected', cls: 'bg-red-100 text-red-700 dark:bg-red-500/10 dark:text-red-400' },
  failed: { label: 'Failed', cls: 'bg-red-100 text-red-700 dark:bg-red-500/10 dark:text-red-400' },
}

const REVIEWABLE = ['extraction_completed', 'rejected', 'failed']

function formatFieldValue(v) {
  if (v === null || v === undefined) return null
  if (typeof v === 'string') return v.trim() || null
  if (typeof v === 'number' || typeof v === 'boolean') return String(v)
  if (Array.isArray(v)) return v.map(formatFieldValue).filter(Boolean).join(', ') || null
  if (typeof v === 'object') {
    if ('value' in v && v.value !== null && v.value !== undefined) return formatFieldValue(v.value)
    const parts = Object.values(v).map(formatFieldValue).filter(Boolean)
    return parts.length ? parts.join(', ') : null
  }
  return null
}

function MentorStudentDetailPage() {
  return <AppShell><MentorStudentDetailContent /></AppShell>
}

function MentorStudentDetailContent() {
  const router = useRouter()
  const params = useParams()
  const studentId = params.id
  const [student, setStudent] = useState(null)
  const [documents, setDocuments] = useState([])
  const [application, setApplication] = useState(null)
  const [applicationMissing, setApplicationMissing] = useState(false)
  const [tasks, setTasks] = useState([])
  const [loading, setLoading] = useState(true)
  const [activeTab, setActiveTab] = useState('overview')
  const [fileError, setFileError] = useState(null)
  const [actionLoading, setActionLoading] = useState(null)
  const [rejectDoc, setRejectDoc] = useState(null)
  const [acceptDoc, setAcceptDoc] = useState(null)
  const [rejectReason, setRejectReason] = useState('')
  const [fixGuidance, setFixGuidance] = useState('')
  const [requestResubmission, setRequestResubmission] = useState(true)
  const [expandFields, setExpandFields] = useState({})

  const loadAll = useCallback(async () => {
    setLoading(true)
    setApplicationMissing(false)
    try {
      const [studentRes, docsRes, appRes, tasksRes] = await Promise.allSettled([
        mentorApi.studentDetail(studentId),
        mentorApi.studentDocuments(studentId),
        mentorApi.studentApplication(studentId),
        mentorApi.studentTasks(studentId),
      ])
      if (studentRes.status === 'fulfilled') setStudent(studentRes.value)
      else if (studentRes.reason?.status === 404) { router.replace('/mentor/students'); return }
      if (docsRes.status === 'fulfilled') setDocuments(docsRes.value || [])
      if (appRes.status === 'fulfilled') setApplication(appRes.value)
      else if (appRes.reason?.status === 404) setApplicationMissing(true)
      if (tasksRes.status === 'fulfilled') setTasks(tasksRes.value || [])
    } catch (e) {
      console.error('Failed to load student detail', e)
    } finally {
      setLoading(false)
    }
  }, [studentId, router])

  useEffect(() => { if (studentId) loadAll() }, [studentId, loadAll]) // eslint-disable-line react-hooks/set-state-in-effect

  async function fetchFile(docId, filename, download = false) {
    setFileError(null)
    try {
      const blob = await mentorApi.viewStudentDocumentBlob(studentId, docId)
      const url = window.URL.createObjectURL(blob)
      if (download) {
        const a = document.createElement('a')
        a.href = url
        a.download = filename || 'document'
        document.body.appendChild(a)
        a.click()
        a.remove()
        window.URL.revokeObjectURL(url)
      } else {
        window.open(url, '_blank')
      }
    } catch (e) {
      console.error('Failed to load document file', e)
      setFileError(`Failed to load "${filename}"`)
    }
  }

  async function handleAccept(doc) {
    setActionLoading(doc.id)
    try {
      await mentorApi.verifyDocument(studentId, doc.id, { status: 'verified' })
      setAcceptDoc(null)
      loadAll()
    } catch (e) {
      console.error('Accept failed', e)
      setFileError(e.message || 'Failed to verify document')
    } finally {
      setActionLoading(null)
    }
  }

  async function handleReject() {
    if (!rejectDoc || actionLoading) return
    setActionLoading(rejectDoc.id)
    try {
      await mentorApi.verifyDocument(studentId, rejectDoc.id, {
        status: 'rejected',
        rejection_reason: rejectReason.trim() || null,
        fix_guidance: fixGuidance.trim() || null,
        request_resubmission: requestResubmission,
      })
      setRejectDoc(null)
      setRejectReason('')
      setFixGuidance('')
      setRequestResubmission(true)
      loadAll()
    } catch (e) {
      console.error('Reject failed', e)
      setFileError(e.message || 'Failed to reject document')
    } finally {
      setActionLoading(null)
    }
  }

  const verifiedCount = documents.filter(d => d.status === 'verified').length
  const pendingCount = documents.filter(d => REVIEWABLE.includes(d.status)).length

  if (loading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-40 rounded-xl" />
        <div className="grid gap-4 sm:grid-cols-2">
          <Skeleton className="h-48 rounded-xl" />
          <Skeleton className="h-48 rounded-xl" />
        </div>
      </div>
    )
  }

  if (!student) return null

  const pendingTasksCount = tasks.filter(t => t.status !== 'completed').length

  const tabs = [
    { key: 'overview', label: 'Overview', icon: User },
    { key: 'tasks', label: 'Tasks', icon: Target, badge: pendingTasksCount },
    { key: 'documents', label: 'Documents', icon: FileText, badge: documents.length },
    { key: 'application', label: 'Admission Form', icon: GraduationCap, badge: application ? undefined : 0 },
  ]

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
        <div className="flex items-start gap-3">
          <div>
            <div className="flex items-center gap-3 mb-1">
              <div className="w-12 h-12 rounded-xl bg-primary flex items-center justify-center text-primary-foreground text-lg font-bold shadow-lg shadow-primary/20">
                {(student.full_name || '?')[0].toUpperCase()}
              </div>
              <div>
                <h1 className="text-xl font-bold text-foreground">{student.full_name}</h1>
                <p className="text-sm text-muted-foreground">{student.email}</p>
              </div>
            </div>
            <div className="flex items-center gap-2 mt-2">
              <Badge className={STATUS_COLORS[student.admission_status] || STATUS_COLORS.not_applied}>
                {student.admission_status?.replace(/_/g, ' ')}
              </Badge>
              {application && (
                <Badge variant="outline" className="gap-1">
                  <TrendingUp className="w-3 h-3" />
                  {application.pipeline_percent}% complete
                </Badge>
              )}
            </div>
          </div>
        </div>
        <Button variant="outline" size="sm" onClick={() => router.push('/messages')} className="gap-1.5">
          <Send className="w-3.5 h-3.5" /> Message Student
        </Button>
      </div>

      {fileError && (
        <div className="flex items-center gap-2 text-xs text-red-600 p-3 rounded-lg bg-red-50 dark:bg-red-500/10">
          <AlertTriangle className="w-4 h-4 flex-shrink-0" /> {fileError}
        </div>
      )}

      {/* Tabs */}
      <div className="flex gap-1 border-b border-border overflow-x-auto">
        {tabs.map(tab => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            className={`flex items-center gap-2 px-4 py-2.5 text-sm font-medium transition-all border-b-2 -mb-px whitespace-nowrap ${
              activeTab === tab.key
                ? 'text-foreground border-primary'
                : 'text-muted-foreground border-transparent hover:text-foreground hover:border-border'
            }`}
          >
            <tab.icon className="w-4 h-4" />
            {tab.label}
            {tab.badge > 0 && (
              <span className="px-1.5 py-0.5 rounded-full bg-accent text-[10px] font-bold">{tab.badge}</span>
            )}
          </button>
        ))}
      </div>

      {activeTab === 'overview' && <OverviewTab student={student} documents={documents} application={application} applicationMissing={applicationMissing} onViewForm={() => setActiveTab('application')} />}
      {activeTab === 'documents' && (
        <DocumentsTab
          documents={documents}
          onPreview={(doc) => fetchFile(doc.id, doc.original_filename)}
          onDownload={(doc) => fetchFile(doc.id, doc.original_filename, true)}
          onAccept={(doc) => setAcceptDoc(doc)}
          onReject={(doc) => { setRejectDoc(doc); setRejectReason(''); setFixGuidance(''); setRequestResubmission(true); }}
          actionLoading={actionLoading}
          expandFields={expandFields}
          onToggleFields={(id) => setExpandFields(prev => ({ ...prev, [id]: !prev[id] }))}
        />
      )}
      {activeTab === 'tasks' && <TasksTab tasks={tasks} />}
      {activeTab === 'application' && <ApplicationTab application={application} missing={applicationMissing} />}

      {/* Accept confirm dialog */}
      <Dialog open={!!acceptDoc} onOpenChange={(open) => { if (!open) setAcceptDoc(null) }}>
        <DialogContent aria-describedby={undefined} className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <CheckCircle2 className="w-5 h-5 text-emerald-500" />
              Recommend Approval
            </DialogTitle>
            <DialogDescription className="sr-only">Recommend this document for approval</DialogDescription>
          </DialogHeader>
          <p className="text-sm text-muted-foreground">
            Recommend <span className="font-medium text-foreground">{acceptDoc?.original_filename}</span> for approval? Final verification stays with the admissions team. The student will be notified.
          </p>
          <DialogFooter className="sm:justify-end">
            <Button variant="outline" onClick={() => setAcceptDoc(null)}>Cancel</Button>
            <Button
              onClick={() => handleAccept(acceptDoc)}
              disabled={actionLoading === acceptDoc?.id}
              className="bg-emerald-600 hover:bg-emerald-700 text-white disabled:opacity-50"
            >
              {actionLoading === acceptDoc?.id ? 'Recording...' : 'Recommend Approval'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Reject dialog */}
      <Dialog open={!!rejectDoc} onOpenChange={(open) => { if (!open) setRejectDoc(null) }}>
        <DialogContent aria-describedby={undefined} className="sm:max-w-lg">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <XCircle className="w-5 h-5 text-red-500" />
              Reject & Request Re-upload
            </DialogTitle>
            <DialogDescription className="sr-only">
              Reject {rejectDoc?.original_filename} with guidance for the student
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium mb-1">Reason for rejection</label>
              <Textarea
                rows={2}
                placeholder="Why is this document rejected? (e.g., the marksheet is blurred and unreadable)"
                value={rejectReason}
                onChange={(e) => setRejectReason(e.target.value)}
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">How to fix it</label>
              <Textarea
                rows={2}
                placeholder="What should the student correct? (e.g., re-upload a clear scan of the full marksheet)"
                value={fixGuidance}
                onChange={(e) => setFixGuidance(e.target.value)}
              />
            </div>
            <label className="flex items-center gap-2 text-sm cursor-pointer">
              <input
                type="checkbox"
                checked={requestResubmission}
                onChange={(e) => setRequestResubmission(e.target.checked)}
                className="w-4 h-4 rounded border-border accent-primary"
              />
              Ask the student to fix it and re-upload
            </label>
          </div>
          <DialogFooter className="sm:justify-end">
            <Button variant="outline" onClick={() => setRejectDoc(null)}>Cancel</Button>
            <Button
              onClick={handleReject}
              disabled={actionLoading === rejectDoc?.id || (!rejectReason.trim() && !fixGuidance.trim())}
              className="bg-red-600 hover:bg-red-700 text-white disabled:opacity-50"
            >
              {actionLoading === rejectDoc?.id ? 'Rejecting...' : 'Reject Document'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}

function OverviewTab({ student, documents, application, applicationMissing, onViewForm }) {
  const total = documents.length
  const verified = documents.filter(d => d.status === 'verified').length
  const rejected = documents.filter(d => d.status === 'rejected').length
  const pending = total - verified - rejected

  const info = [
    { label: 'Phone', value: student.phone, icon: Phone },
    { label: 'Email', value: student.email, icon: Mail },
    { label: 'Stage', value: student.stage?.replace(/_/g, ' '), icon: Clock },
    { label: 'Admission Status', value: student.admission_status?.replace(/_/g, ' '), icon: GraduationCap },
  ]

  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <div className="lg:col-span-2 space-y-6">
        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center gap-2">
              <User className="w-4 h-4 text-primary" />
              <CardTitle className="text-base">Student Profile</CardTitle>
            </div>
          </CardHeader>
          <CardContent>
            <div className="grid gap-3 sm:grid-cols-2">
              {info.map(field => (
                <div key={field.label} className="flex items-start gap-3 p-2.5 rounded-lg bg-accent/30">
                  <field.icon className="w-4 h-4 text-muted-foreground mt-0.5 flex-shrink-0" />
                  <div className="min-w-0">
                    <p className="text-xs text-muted-foreground">{field.label}</p>
                    <p className={`text-sm font-medium ${field.value ? 'text-foreground' : 'text-muted-foreground/50 italic'}`}>
                      {field.value || 'Not provided'}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center gap-2">
              <FileText className="w-4 h-4 text-primary" />
              <CardTitle className="text-base">Admission Application</CardTitle>
            </div>
          </CardHeader>
          <CardContent>
            {applicationMissing ? (
              <p className="text-sm text-muted-foreground">Student has not submitted an admission application yet.</p>
            ) : application ? (
              <div className="space-y-2 text-sm">
                <div className="flex items-center justify-between py-1">
                  <span className="text-muted-foreground">Program choice</span>
                  <span className="font-medium">{application.program_choice || '—'}</span>
                </div>
                <div className="flex items-center justify-between py-1">
                  <span className="text-muted-foreground">12th Board / Percentage</span>
                  <span className="font-medium">{application.board_12 || '—'} / {application.percentage_12 || '—'}</span>
                </div>
                <div className="flex items-center justify-between py-1">
                  <span className="text-muted-foreground">Completion</span>
                  <span className="font-semibold text-primary">{application.pipeline_percent}%</span>
                </div>
                <Button variant="ghost" size="sm" className="mt-2 -ml-2" onClick={onViewForm}>
                  View full form
                </Button>
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">Loading application…</p>
            )}
          </CardContent>
        </Card>
      </div>

      <Card className="h-fit">
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Document Summary</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {[
            { label: 'Total Uploaded', value: total, cls: 'text-foreground' },
            { label: 'Verified', value: verified, cls: 'text-emerald-600' },
            { label: 'Pending Review', value: pending, cls: 'text-amber-600' },
            { label: 'Rejected', value: rejected, cls: rejected > 0 ? 'text-red-600' : 'text-foreground' },
          ].map(item => (
            <div key={item.label} className="flex items-center justify-between py-1">
              <span className="text-xs text-muted-foreground">{item.label}</span>
              <span className={`text-sm font-semibold ${item.cls}`}>{item.value}</span>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  )
}

function DocumentsTab({ documents, onPreview, onDownload, onAccept, onReject, actionLoading, expandFields, onToggleFields }) {
  if (!documents || documents.length === 0) {
    return (
      <div className="py-12 text-center text-muted-foreground">
        <FileText className="w-12 h-12 mx-auto mb-3 opacity-50" />
        <p className="font-medium">No documents uploaded</p>
        <p className="text-sm">The student has not uploaded any documents yet</p>
      </div>
    )
  }

  return (
    <div className="grid gap-4 sm:grid-cols-2">
      {documents.map(doc => {
        const style = DOC_STATUS_STYLES[doc.status] || DOC_STATUS_STYLES.uploaded
        const fields = doc.extracted_fields?.fields || doc.extracted_fields || {}
        const fieldEntries = Object.entries(fields).map(([k, v]) => [k, formatFieldValue(v)]).filter(([, v]) => v !== null)
        const reviewable = REVIEWABLE.includes(doc.status)

        return (
          <Card key={doc.id} className="hover:shadow-elevated transition-shadow">
            <CardContent className="p-4">
              <div className="flex items-start gap-3">
                <div className="w-10 h-10 rounded-xl bg-blue-100 dark:bg-blue-500/10 flex items-center justify-center flex-shrink-0">
                  <FileText className="w-5 h-5 text-blue-600 dark:text-blue-400" />
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium text-foreground truncate">{doc.original_filename}</p>
                  <p className="text-xs text-muted-foreground mt-0.5">
                    {doc.document_type?.replace(/_/g, ' ') || 'General'} · {(doc.file_size_bytes / 1024).toFixed(0)} KB
                  </p>
                  <div className="flex items-center gap-2 mt-2 flex-wrap">
                    <Badge className={style.cls}>{style.label}</Badge>
                    {doc.ocr_confidence !== null && doc.ocr_confidence !== undefined && (
                      <Badge variant="outline" className="text-[10px]">OCR: {Math.round(doc.ocr_confidence * 100)}%</Badge>
                    )}
                  </div>
                  {doc.rejection_reason && (
                    <p className="text-xs text-red-600 mt-1.5 p-2 rounded whitespace-pre-line bg-red-50 dark:bg-red-500/10">
                      {doc.rejection_reason}
                    </p>
                  )}
                </div>
              </div>

              {fieldEntries.length > 0 && (
                <div className="mt-3 pt-3 border-t border-border">
                  <button
                    onClick={() => onToggleFields(doc.id)}
                    className="text-xs font-medium text-indigo-500 hover:text-indigo-600 dark:hover:text-indigo-400"
                  >
                    {expandFields[doc.id] ? 'Hide extracted data' : 'Show extracted data'}
                  </button>
                  {expandFields[doc.id] && (
                    <div className="mt-2 space-y-1">
                      {fieldEntries.map(([key, value]) => (
                        <div key={key} className="flex items-start justify-between gap-3 text-xs">
                          <span className="text-muted-foreground capitalize shrink-0">{key.replace(/([A-Z])/g, ' $1').trim()}</span>
                          <span className="font-medium text-right break-words">{value}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              <div className="mt-3 pt-3 border-t border-border flex items-center gap-2 flex-wrap">
                <Button variant="outline" size="sm" onClick={() => onPreview(doc)} className="gap-1">
                  <Eye className="w-3.5 h-3.5" /> Preview
                </Button>
                <Button variant="ghost" size="sm" onClick={() => onDownload(doc)} className="gap-1">
                  <Download className="w-3.5 h-3.5" /> Download
                </Button>
                {reviewable && (
                  <div className="ml-auto flex items-center gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      className="gap-1 text-red-600 border-red-200 hover:bg-red-50 dark:text-red-400 dark:border-red-800 dark:hover:bg-red-500/10"
                      onClick={() => onReject(doc)}
                      disabled={actionLoading === doc.id}
                    >
                      <XCircle className="w-3.5 h-3.5" /> Reject
                    </Button>
                    <Button
                      size="sm"
                      className="gap-1 bg-emerald-600 hover:bg-emerald-700 text-white disabled:opacity-50"
                      onClick={() => onAccept(doc)}
                      disabled={actionLoading === doc.id}
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      {actionLoading === doc.id ? 'Saving...' : 'Accept'}
                    </Button>
                  </div>
                )}
              </div>
            </CardContent>
          </Card>
        )
      })}
    </div>
  )
}

function ApplicationTab({ application, missing }) {
  if (missing) {
    return (
      <div className="py-12 text-center text-muted-foreground">
        <GraduationCap className="w-12 h-12 mx-auto mb-3 opacity-50" />
        <p className="font-medium">No admission application yet</p>
        <p className="text-sm">The student has not filled their admission form</p>
      </div>
    )
  }
  if (!application) return null

  const sections = [
    {
      title: 'Personal Information',
      icon: User,
      fields: [
        { label: 'Full Name', value: application.full_name, icon: User },
        { label: 'Email', value: application.email, icon: Mail },
        { label: 'Phone', value: application.phone, icon: Phone },
        { label: 'Date of Birth', value: application.date_of_birth, icon: Calendar },
        { label: 'Gender', value: application.gender, icon: User },
        { label: 'Aadhaar', value: application.aadhaar_masked, icon: ShieldCheck },
        { label: 'Nationality', value: application.nationality, icon: Globe },
        { label: 'Category', value: application.category, icon: User },
        { label: 'Guardian Name', value: application.guardian_name, icon: Building2 },
        { label: 'Guardian Phone', value: application.guardian_phone, icon: Phone },
      ]
    },
    {
      title: 'Academic Details',
      icon: GraduationCap,
      fields: [
        { label: 'Program Choice', value: application.program_choice, icon: GraduationCap },
        { label: 'Previous Institution', value: application.previous_institution, icon: Building2 },
        { label: '10th Board', value: application.board_10, icon: BookOpen },
        { label: '10th Percentage', value: application.percentage_10, icon: Target },
        { label: '10th Seat No', value: application.seat_no_10, icon: BookOpen },
        { label: '12th Board', value: application.board_12, icon: BookOpen },
        { label: '12th Percentage', value: application.percentage_12, icon: Target },
        { label: '12th Seat No', value: application.seat_no_12, icon: BookOpen },
        { label: 'Stream', value: application.stream, icon: GraduationCap },
      ]
    },
    {
      title: 'Address',
      icon: MapPin,
      fields: [
        { label: 'Address', value: application.address_line1, icon: MapPin },
        { label: 'City', value: application.city, icon: Building2 },
        { label: 'State', value: application.state, icon: MapPin },
        { label: 'Postal Code', value: application.postal_code, icon: MapPin },
        { label: 'Country', value: application.country, icon: Globe },
      ]
    },
  ]

  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <div className="lg:col-span-2 space-y-6">
        {sections.map(section => (
          <Card key={section.title}>
            <CardHeader className="pb-3">
              <div className="flex items-center gap-2">
                <section.icon className="w-4 h-4 text-primary" />
                <CardTitle className="text-base">{section.title}</CardTitle>
              </div>
              <CardDescription>As filled by the student (read-only for mentors)</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="grid gap-3 sm:grid-cols-2">
                {section.fields.map(field => (
                  <div key={field.label} className="flex items-start gap-3 p-2.5 rounded-lg bg-accent/30">
                    <field.icon className="w-4 h-4 text-muted-foreground mt-0.5 flex-shrink-0" />
                    <div className="min-w-0">
                      <p className="text-xs text-muted-foreground">{field.label}</p>
                      <p className={`text-sm font-medium ${field.value ? 'text-foreground' : 'text-muted-foreground/50 italic'}`}>
                        {field.value || 'Not provided'}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
      <Card className="h-fit">
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Form Progress</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="text-4xl font-bold text-primary">{application.pipeline_percent}%</div>
          <p className="text-xs text-muted-foreground mt-1">Pipeline completion</p>
          <div className="mt-4 h-2 rounded-full bg-accent overflow-hidden">
            <div className="h-full bg-primary rounded-full transition-all duration-500" style={{ width: `${application.pipeline_percent}%` }} />
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

function TasksTab({ tasks }) {
  if (!tasks || tasks.length === 0) {
    return (
      <Card>
        <CardContent className="py-12 text-center text-muted-foreground text-sm">
          No onboarding tasks assigned to this student.
        </CardContent>
      </Card>
    )
  }

  const completedCount = tasks.filter(t => t.status === 'completed').length
  const pct = Math.round((completedCount / tasks.length) * 100)

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader className="pb-3">
          <div className="flex items-center justify-between">
            <div>
              <CardTitle className="text-base">Onboarding Checklist</CardTitle>
              <CardDescription>Read-only task status for tracking student onboarding</CardDescription>
            </div>
            <Badge variant="outline" className="font-mono text-xs">
              {completedCount} / {tasks.length} Completed ({pct}%)
            </Badge>
          </div>
        </CardHeader>
        <CardContent>
          <div className="h-2 rounded-full bg-accent overflow-hidden mb-6">
            <div
              className="h-full bg-primary rounded-full transition-all duration-500"
              style={{ width: `${pct}%` }}
            />
          </div>
          <div className="space-y-3">
            {tasks.map((ut) => {
              const status = ut.status || 'pending'
              const isDone = status === 'completed'
              const isOverdue = status === 'overdue'
              const isInProgress = status === 'in_progress'

              return (
                <div
                  key={ut.id}
                  className="flex items-start justify-between gap-4 p-3 rounded-lg border border-border bg-card/50 hover:bg-accent/20 transition-colors"
                >
                  <div className="flex items-start gap-3 min-w-0">
                    <div className="mt-0.5 flex-shrink-0">
                      {isDone ? (
                        <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                      ) : isOverdue ? (
                        <AlertTriangle className="w-4 h-4 text-red-600" />
                      ) : (
                        <Clock className="w-4 h-4 text-muted-foreground" />
                      )}
                    </div>
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <p className={`text-sm font-medium ${isDone ? 'line-through text-muted-foreground' : 'text-foreground'}`}>
                          {ut.task?.title || 'Untitled Task'}
                        </p>
                        {ut.task?.is_mandatory && (
                          <span className="text-[10px] text-destructive font-semibold">Mandatory</span>
                        )}
                      </div>
                      {ut.task?.description && (
                        <p className="text-xs text-muted-foreground mt-0.5">{ut.task.description}</p>
                      )}
                      {ut.task?.deadline && (
                        <p className="text-[11px] text-muted-foreground mt-1 flex items-center gap-1">
                          <Calendar className="w-3 h-3" /> Due {new Date(ut.task.deadline).toLocaleDateString()}
                        </p>
                      )}
                    </div>
                  </div>
                  <Badge
                    variant="outline"
                    className={`text-xs capitalize flex-shrink-0 ${
                      isDone
                        ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/10 dark:text-emerald-400'
                        : isOverdue
                        ? 'bg-red-50 text-red-700 border-red-200 dark:bg-red-500/10 dark:text-red-400'
                        : isInProgress
                        ? 'bg-blue-50 text-blue-700 border-blue-200 dark:bg-blue-500/10 dark:text-blue-400'
                        : 'bg-muted text-muted-foreground'
                    }`}
                  >
                    {status.replace('_', ' ')}
                  </Badge>
                </div>
              )
            })}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

export default withMentorRoute(MentorStudentDetailPage)
