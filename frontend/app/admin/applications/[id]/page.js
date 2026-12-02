'use client'

import { useState, useEffect, useCallback } from 'react'
import { useParams } from 'next/navigation'
import { admin as adminApi, api } from '@/lib/api'
import AppShell from '@/components/AppShell'
import { withAdminRoute } from '@/lib/protected-route'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { motion } from 'framer-motion'
import {
  User, Mail, Phone, Calendar, MapPin, GraduationCap,
  BookOpen, Target, FileText, CheckCircle2, XCircle, AlertTriangle,
  Clock, Eye, Download, Shield, Sparkles, Building2, Users as UsersIcon,
  Globe, ClipboardCheck, AlertCircle, TrendingUp, Zap, RefreshCw
} from 'lucide-react'

const fadeUp = { hidden: { opacity: 0, y: 12 }, show: { opacity: 1, y: 0 } }
const container = { hidden: { opacity: 0 }, show: { opacity: 1, transition: { staggerChildren: 0.05 } } }

const STATUS_COLORS = {
  not_applied: 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400',
  applied: 'bg-blue-100 text-blue-700 dark:bg-blue-500/10 dark:text-blue-400',
  documents_uploaded: 'bg-amber-100 text-amber-700 dark:bg-amber-500/10 dark:text-amber-400',
  documents_verified: 'bg-indigo-100 text-indigo-700 dark:bg-indigo-500/10 dark:text-indigo-400',
  approved: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-400',
  rejected: 'bg-red-100 text-red-700 dark:bg-red-500/10 dark:text-red-400',
  enrolled: 'bg-purple-100 text-purple-700 dark:bg-purple-500/10 dark:text-purple-400',
}

function ApplicationDetailPage() {
  return <AppShell><ApplicationDetailContent /></AppShell>
}

function ApplicationDetailContent() {
  const params = useParams()
  const userId = params.id
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [actionLoading, setActionLoading] = useState(null)
  const [activeTab, setActiveTab] = useState('overview')

  const load = useCallback(async () => {
    try {
      const detail = await adminApi.applicationDetail(userId)
      setData(detail)
    } catch (e) {
      console.error('Failed to load application detail', e)
    } finally {
      setLoading(false)
    }
  }, [userId])

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (userId) void load()
  }, [userId, load])

  const handleAction = async (action) => {
    setActionLoading(action)
    try {
      if (action === 'approve') await adminApi.approveApplication(userId)
      else if (action === 'reject') await adminApi.rejectApplication(userId)
      else if (action === 'reupload') await adminApi.requestReupload(userId)
      const detail = await adminApi.applicationDetail(userId)
      setData(detail)
    } catch (e) {
      console.error('Action failed', e)
    } finally {
      setActionLoading(null)
    }
  }

  if (loading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-64" />
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="lg:col-span-2 space-y-4">
            <Skeleton className="h-48 rounded-xl" />
            <Skeleton className="h-64 rounded-xl" />
          </div>
          <Skeleton className="h-96 rounded-xl" />
        </div>
      </div>
    )
  }

  if (!data) {
    return (
      <div className="flex flex-col items-center justify-center py-20">
        <AlertCircle className="w-12 h-12 text-muted-foreground mb-4" />
        <h2 className="text-lg font-semibold">Application not found</h2>
      </div>
    )
  }

  const { student, application, documents, ai_verification } = data
  const confidence = ai_verification?.overall_confidence || 0
  const recommendation = ai_verification?.recommendation || 'UNKNOWN'

  const recColors = {
    APPROVE: { bg: 'bg-emerald-50 dark:bg-emerald-500/10', text: 'text-emerald-700 dark:text-emerald-400', border: 'border-emerald-200 dark:border-emerald-800' },
    REVIEW_MANUALLY: { bg: 'bg-amber-50 dark:bg-amber-500/10', text: 'text-amber-700 dark:text-amber-400', border: 'border-amber-200 dark:border-amber-800' },
    REJECT: { bg: 'bg-red-50 dark:bg-red-500/10', text: 'text-red-700 dark:text-red-400', border: 'border-red-200 dark:border-red-800' },
  }
  const rc = recColors[recommendation] || recColors.REVIEW_MANUALLY

  const tabs = [
    { key: 'overview', label: 'Overview', icon: User },
    { key: 'documents', label: 'Documents', icon: FileText, badge: documents?.length },
    { key: 'verification', label: 'AI Verification', icon: Shield },
  ]

  return (
    <motion.div variants={container} initial="hidden" animate="show" className="space-y-6">
      {/* Header */}
      <motion.div variants={fadeUp} className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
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
              {student.screening_status && (
                // W7-02: the coordinator's recommendation; admin approval is still required.
                <Badge
                  variant="outline"
                  title="Department coordinator's screening recommendation. Final approval is yours."
                  className={student.screening_status === 'REJECTED' ? 'text-destructive border-destructive/30' : 'text-emerald-700 dark:text-emerald-400 border-emerald-500/30'}
                >
                  Coordinator: {student.screening_status === 'REJECTED' ? 'not recommended' : 'recommended'}
                </Badge>
              )}
            </div>
          </div>
        </div>

        {/* Action Buttons */}
        <div className="flex items-center gap-2 flex-wrap">
          <Button
            size="sm"
            variant="outline"
            className="gap-1.5 text-amber-600 border-amber-200 hover:bg-amber-50 dark:text-amber-400 dark:border-amber-800 dark:hover:bg-amber-500/10"
            onClick={() => handleAction('reupload')}
            disabled={actionLoading !== null}
          >
            <RefreshCw className={`w-3.5 h-3.5 ${actionLoading === 'reupload' ? 'animate-spin' : ''}`} />
            Request Re-upload
          </Button>
          <Button
            size="sm"
            variant="outline"
            className="gap-1.5 text-red-600 border-red-200 hover:bg-red-50 dark:text-red-400 dark:border-red-800 dark:hover:bg-red-500/10"
            onClick={() => handleAction('reject')}
            disabled={actionLoading !== null}
          >
            <XCircle className="w-3.5 h-3.5" />
            Reject
          </Button>
          <Button
            size="sm"
            className="gap-1.5 bg-emerald-600 hover:bg-emerald-700 text-white"
            onClick={() => handleAction('approve')}
            disabled={actionLoading !== null}
          >
            <CheckCircle2 className="w-3.5 h-3.5" />
            {actionLoading === 'approve' ? 'Approving...' : 'Approve'}
          </Button>
        </div>
      </motion.div>

      {/* AI Recommendation Banner */}
      <motion.div variants={fadeUp}>
        <div className={`rounded-xl p-4 border ${rc.bg} ${rc.border}`}>
          <div className="flex items-center gap-3">
            <div className="h-10 w-10 rounded-xl bg-primary flex items-center justify-center flex-shrink-0 shadow-sm">
              <Zap className="w-5 h-5 text-primary-foreground" />
            </div>
            <div className="flex-1">
              <div className="flex items-center gap-2 mb-0.5">
                <span className={`text-sm font-semibold ${rc.text}`}>
                  AI Recommendation: {recommendation.replace(/_/g, ' ')}
                </span>
                <Badge variant="outline" className="text-xs">{confidence}% confidence</Badge>
              </div>
              <p className="text-xs text-muted-foreground">
                {recommendation === 'APPROVE' && 'Application data is consistent. All key fields verified.'}
                {recommendation === 'REVIEW_MANUALLY' && 'Some discrepancies detected. Manual review recommended before approval.'}
                {recommendation === 'REJECT' && 'Multiple issues detected. Application may need corrections.'}
              </p>
            </div>
            <div className="hidden sm:block">
              <svg className="w-14 h-14 -rotate-90" viewBox="0 0 56 56">
                <circle cx="28" cy="28" r="24" fill="none" stroke="hsl(var(--muted))" strokeWidth="4" />
                <circle
                  cx="28" cy="28" r="24" fill="none"
                  stroke={confidence >= 85 ? '#10b981' : confidence >= 60 ? '#f59e0b' : '#ef4444'}
                  strokeWidth="4" strokeLinecap="round"
                  strokeDasharray={`${2 * Math.PI * 24}`}
                  strokeDashoffset={`${2 * Math.PI * 24 * (1 - confidence / 100)}`}
                />
              </svg>
            </div>
          </div>
        </div>
      </motion.div>

      {/* Tabs */}
      <motion.div variants={fadeUp} className="flex gap-1 border-b border-border">
        {tabs.map(tab => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            className={`flex items-center gap-2 px-4 py-2.5 text-sm font-medium transition-all border-b-2 -mb-px ${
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
      </motion.div>

      {/* Tab Content */}
      {activeTab === 'overview' && <OverviewTab student={student} application={application} ai={ai_verification} />}
      {activeTab === 'documents' && <DocumentsTab documents={documents} userId={userId} />}
      {activeTab === 'verification' && <VerificationTab ai={ai_verification} application={application} userId={userId} onRefresh={load} />}
    </motion.div>
  )
}

function OverviewTab({ student, application, ai }) {
  if (!application) {
    return (
      <div className="py-12 text-center text-muted-foreground">
        <FileText className="w-12 h-12 mx-auto mb-3 opacity-50" />
        <p className="font-medium">No application submitted yet</p>
      </div>
    )
  }

  const sections = [
    {
      title: 'Personal Information',
      icon: User,
      fields: [
        { label: 'Full Name', value: application.full_name, icon: User },
        { label: 'Email', value: application.email, icon: Mail },
        { label: 'Phone', value: application.phone, icon: Phone },
        { label: 'Date of Birth', value: application.date_of_birth, icon: Calendar },
        { label: 'Guardian Name', value: application.guardian_name, icon: UsersIcon },
        { label: 'Guardian Phone', value: application.guardian_phone, icon: Phone },
      ]
    },
    {
      title: 'Academic Details',
      icon: GraduationCap,
      fields: [
        { label: '10th Board', value: application.board_10, icon: BookOpen },
        { label: '10th Percentage', value: application.percentage_10, icon: Target },
        { label: '12th Board', value: application.board_12, icon: BookOpen },
        { label: '12th Percentage', value: application.percentage_12, icon: Target },
        { label: 'Previous Institution', value: application.previous_institution, icon: Building2 },
        { label: 'Program Choice', value: application.program_choice, icon: GraduationCap },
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
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="grid gap-6 lg:grid-cols-3">
      <div className="lg:col-span-2 space-y-6">
        {sections.map(section => (
          <Card key={section.title}>
            <CardHeader className="pb-3">
              <div className="flex items-center gap-2">
                <section.icon className="w-4 h-4 text-primary" />
                <CardTitle className="text-base">{section.title}</CardTitle>
              </div>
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

      {/* Sidebar Summary */}
      <div className="space-y-4">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base">Quick Summary</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {[
              { label: 'Application', value: `${application.pipeline_percent}%`, color: 'text-primary' },
              { label: 'Completeness', value: `${ai?.completeness_score || 0}%`, color: 'text-emerald-600' },
              { label: 'Doc Confidence', value: `${ai?.document_confidence || 0}%`, color: 'text-blue-600' },
              { label: 'Docs Uploaded', value: ai?.documents_uploaded || 0 },
              { label: 'Docs Verified', value: ai?.documents_verified || 0 },
              { label: 'Missing Docs', value: ai?.missing_documents?.length || 0, color: ai?.missing_documents?.length > 0 ? 'text-red-600' : 'text-emerald-600' },
            ].map(item => (
              <div key={item.label} className="flex items-center justify-between py-1">
                <span className="text-xs text-muted-foreground">{item.label}</span>
                <span className={`text-sm font-semibold ${item.color || 'text-foreground'}`}>{item.value}</span>
              </div>
            ))}
          </CardContent>
        </Card>

        {ai?.missing_documents?.length > 0 && (
          <Card className="border-amber-200 dark:border-amber-800">
            <CardHeader className="pb-2">
              <div className="flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-amber-500" />
                <CardTitle className="text-sm text-amber-700 dark:text-amber-400">Missing Documents</CardTitle>
              </div>
            </CardHeader>
            <CardContent>
              <ul className="space-y-1.5">
                {ai.missing_documents.map(doc => (
                  <li key={doc} className="flex items-center gap-2 text-xs text-muted-foreground">
                    <XCircle className="w-3 h-3 text-red-500 flex-shrink-0" />
                    {doc.replace(/_/g, ' ')}
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>
        )}
      </div>
    </motion.div>
  )
}

function DocumentsTab({ documents, userId }) {
  if (!documents || documents.length === 0) {
    return (
      <div className="py-12 text-center text-muted-foreground">
        <FileText className="w-12 h-12 mx-auto mb-3 opacity-50" />
        <p className="font-medium">No documents uploaded</p>
        <p className="text-sm">Student has not uploaded any documents yet</p>
      </div>
    )
  }

  const statusIcon = {
    uploaded: <Clock className="w-4 h-4 text-amber-500" />,
    processing: <RefreshCw className="w-4 h-4 text-blue-500 animate-spin" />,
    verified: <CheckCircle2 className="w-4 h-4 text-emerald-500" />,
    rejected: <XCircle className="w-4 h-4 text-red-500" />,
  }

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="grid gap-4 sm:grid-cols-2">
      {documents.map(doc => (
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
                <div className="flex items-center gap-2 mt-2">
                  <div className="flex items-center gap-1">
                    {statusIcon[doc.status]}
                    <span className="text-xs font-medium capitalize">{doc.status}</span>
                  </div>
                  {doc.ocr_confidence !== null && doc.ocr_confidence !== undefined && (
                    <Badge variant="outline" className="text-[10px]">
                      OCR: {Math.round(doc.ocr_confidence * 100)}%
                    </Badge>
                  )}
                </div>
                {(doc.rejection_reason || doc.verification_errors) && (
                  <div className="mt-1.5 p-2 rounded bg-red-50 dark:bg-red-500/10">
                    <p className="text-xs text-red-600 dark:text-red-400 font-medium">
                      Reason: {doc.rejection_reason || doc.verification_errors?.reason}
                    </p>
                    {doc.verification_errors?.errors && Object.keys(doc.verification_errors.errors).length > 0 && (
                      <ul className="mt-1 list-disc list-inside text-[11px] text-red-500">
                        {Object.entries(doc.verification_errors.errors).map(([k, v]) => (
                          <li key={k}>{k}: {typeof v === 'string' ? v : JSON.stringify(v)}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                )}
              </div>
            </div>
          </CardContent>
        </Card>
      ))}
    </motion.div>
  )
}

function VerificationTab({ ai, application, userId, onRefresh }) {
  const [resolvingField, setResolvingField] = useState(null)
  const [resolveSuccess, setResolveSuccess] = useState(null)

  const handleResolve = async (field, action, documentValue = null) => {
    setResolvingField(field)
    try {
      await adminApi.resolveDiscrepancy(userId, {
        field,
        action,
        document_value: documentValue,
      })
      setResolveSuccess(`Field "${field.replace(/_/g, ' ')}" resolved via ${action === 'accept_document' ? 'document value' : 'student value'}`)
      if (onRefresh) await onRefresh()
    } catch (err) {
      alert(err.message || 'Failed to resolve discrepancy')
    } finally {
      setResolvingField(null)
    }
  }

  const discrepancies = ai?.discrepancies || []
  const crossDocChecks = ai?.cross_doc_checks || []

  if (!ai || !application) {
    return (
      <div className="py-12 text-center text-muted-foreground">
        <Shield className="w-12 h-12 mx-auto mb-3 opacity-50" />
        <p className="font-medium">No verification data available</p>
      </div>
    )
  }

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-6">
      {/* Scores Overview */}
      <div className="grid gap-4 sm:grid-cols-3">
        {[
          { label: 'Overall Confidence', value: ai.overall_confidence, color: ai.overall_confidence >= 85 ? 'emerald' : ai.overall_confidence >= 50 ? 'amber' : 'red' },
          { label: 'Completeness', value: ai.completeness_score, color: 'blue' },
          { label: 'Doc Confidence', value: ai.document_confidence, color: 'indigo' },
        ].map(score => (
          <Card key={score.label}>
            <CardContent className="p-4 text-center">
              <div className="relative inline-block mb-2">
                <svg className="w-16 h-16 -rotate-90" viewBox="0 0 64 64">
                  <circle cx="32" cy="32" r="28" fill="none" stroke="hsl(var(--muted))" strokeWidth="4" />
                  <circle
                    cx="32" cy="32" r="28" fill="none"
                    stroke={`var(--color-${score.color}-500, hsl(var(--primary)))`}
                    strokeWidth="4" strokeLinecap="round"
                    strokeDasharray={`${2 * Math.PI * 28}`}
                    strokeDashoffset={`${2 * Math.PI * 28 * (1 - (score.value || 0) / 100)}`}
                    className="transition-all duration-700"
                  />
                </svg>
                <span className="absolute inset-0 flex items-center justify-center text-sm font-bold">
                  {score.value || 0}%
                </span>
              </div>
              <p className="text-xs text-muted-foreground">{score.label}</p>
            </CardContent>
          </Card>
        ))}
      </div>

      {resolveSuccess && (
        <div className="p-3 bg-emerald-50 dark:bg-emerald-950/20 border border-emerald-200 dark:border-emerald-800 rounded-lg text-xs text-emerald-700 dark:text-emerald-400 flex items-center justify-between">
          <span>{resolveSuccess}</span>
          <button onClick={() => setResolveSuccess(null)} className="text-xs hover:underline">Dismiss</button>
        </div>
      )}

      {/* Flagged Discrepancies Resolution Section */}
      {discrepancies.length > 0 && (
        <Card className="border-amber-300 dark:border-amber-800 shadow-sm bg-amber-50/20 dark:bg-amber-950/10">
          <CardHeader className="pb-3">
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-5 h-5 text-amber-600" />
              <CardTitle className="text-base text-amber-900 dark:text-amber-300">
                Action Required: {discrepancies.length} Detected Discrepanc{discrepancies.length === 1 ? 'y' : 'ies'}
              </CardTitle>
            </div>
            <CardDescription className="text-xs">
              Mismatches between student self-reported form and official OCR-extracted records. Review and resolve below.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {discrepancies.map((disc, idx) => (
              <div
                key={idx}
                className="p-3.5 rounded-xl border border-amber-200 dark:border-amber-900/50 bg-background flex flex-col md:flex-row md:items-center justify-between gap-3"
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold capitalize text-foreground">
                      {disc.field?.replace(/_/g, ' ')}
                    </span>
                    <Badge variant="outline" className="text-[10px] text-amber-700 border-amber-300">
                      Match: {Math.round((disc.score || 0) * 100)}%
                    </Badge>
                    <span className="text-[11px] text-muted-foreground">
                      (Source: {disc.source_doc?.replace(/_/g, ' ') || 'Document'})
                    </span>
                  </div>
                  <div className="grid grid-cols-2 gap-4 text-xs mt-1">
                    <div>
                      <span className="text-muted-foreground block text-[11px]">Student Claimed:</span>
                      <span className="font-medium text-foreground bg-muted/50 px-2 py-0.5 rounded inline-block mt-0.5">
                        {disc.student_value || 'None'}
                      </span>
                    </div>
                    <div>
                      <span className="text-muted-foreground block text-[11px]">Extracted from Doc:</span>
                      <span className="font-semibold text-emerald-600 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-950/40 px-2 py-0.5 rounded inline-block mt-0.5">
                        {disc.document_value || 'None'}
                      </span>
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-2 pt-2 md:pt-0">
                  <Button
                    size="sm"
                    className="bg-emerald-600 hover:bg-emerald-700 text-white text-xs h-8 gap-1.5"
                    disabled={resolvingField === disc.field}
                    onClick={() => handleResolve(disc.field, 'accept_document', disc.document_value)}
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    Accept Doc Value
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    className="text-xs h-8"
                    disabled={resolvingField === disc.field}
                    onClick={() => handleResolve(disc.field, 'keep_student')}
                  >
                    Keep Student Value
                  </Button>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {/* Cross-Document Checks */}
      {crossDocChecks.length > 0 && (
        <Card>
          <CardHeader className="pb-3">
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-primary" />
              <CardTitle className="text-base">Cross-Document Consistency</CardTitle>
            </div>
            <CardDescription className="text-xs">
              Verification of data consistency across multiple official certificates
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid gap-2 sm:grid-cols-2">
              {crossDocChecks.map((cdc, idx) => (
                <div
                  key={idx}
                  className={`p-3 rounded-lg border flex items-center justify-between text-xs ${
                    cdc.verified
                      ? 'border-emerald-200 bg-emerald-50/30 dark:bg-emerald-950/10'
                      : 'border-amber-200 bg-amber-50/30 dark:bg-amber-950/10'
                  }`}
                >
                  <div className="space-y-0.5">
                    <span className="font-semibold text-foreground capitalize">
                      {cdc.field?.replace(/_/g, ' ') || cdc.check}
                    </span>
                    <p className="text-[11px] text-muted-foreground">
                      {cdc.doc1?.replace(/_/g, ' ')} vs {cdc.doc2?.replace(/_/g, ' ')}
                    </p>
                  </div>
                  <Badge variant={cdc.verified ? 'default' : 'secondary'} className="text-[10px]">
                    {cdc.verified ? '100% Match' : `${Math.round((cdc.score || 0) * 100)}% Match`}
                  </Badge>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Field-by-field verification */}
      <Card>
        <CardHeader className="pb-3">
          <div className="flex items-center gap-2">
            <ClipboardCheck className="w-4 h-4 text-primary" />
            <CardTitle className="text-base">Field Verification</CardTitle>
          </div>
          <CardDescription>AI-verified data consistency check</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-1">
            {(ai.checks || []).map((check, i) => (
              <div key={i} className={`flex items-center gap-3 p-2.5 rounded-lg ${
                check.status === 'verified' ? 'bg-emerald-50/50 dark:bg-emerald-500/5' : 'bg-red-50/50 dark:bg-red-500/5'
              }`}>
                {check.status === 'verified' ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-500 flex-shrink-0" />
                ) : (
                  <XCircle className="w-4 h-4 text-red-500 flex-shrink-0" />
                )}
                <div className="flex-1 min-w-0">
                  <span className="text-sm font-medium text-foreground">{check.field}</span>
                  {check.source_doc && (
                    <span className="text-[11px] text-muted-foreground ml-2">
                      ({check.source_doc.replace(/_/g, ' ')})
                    </span>
                  )}
                </div>
                <div className="text-right">
                  {check.submitted_value ? (
                    <span className="text-xs text-muted-foreground truncate max-w-[200px] inline-block">{check.submitted_value}</span>
                  ) : (
                    <span className="text-xs text-red-500 italic">Missing</span>
                  )}
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </motion.div>
  )
}

export default withAdminRoute(ApplicationDetailPage)
