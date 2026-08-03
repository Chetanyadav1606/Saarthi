'use client'

import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { Card, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Search, Users, FileText, Eye, Loader2, ArrowLeft, Download, AlertCircle, ChevronRight } from 'lucide-react'
import AppShell from '@/components/AppShell'

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'

function Input(props) {
  return (
    <input className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring/30" {...props} />
  )
}

function getBadgeVariant(status) {
  if (status === 'approved') return 'success'
  if (status === 'rejected') return 'destructive'
  return 'warning'
}

function getDocStatusVariant(status) {
  switch (status) {
    case 'verified': return 'success'
    case 'rejected': return 'destructive'
    case 'processing': return 'warning'
    default: return 'secondary'
  }
}

function formatFileSize(bytes) {
  if (!bytes) return '-'
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
}

function StudentDocsDialog({ open, onOpenChange, student, docs, loading, error, onViewFile, onDownloadFile }) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>Documents for {student?.full_name || student?.name}</DialogTitle>
        </DialogHeader>
        <div className="mt-4">
          {loading ? (
            <div className="flex items-center justify-center py-8">
              <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
              <span className="ml-2 text-muted-foreground">Loading documents...</span>
            </div>
          ) : docs.length === 0 ? (
            <div className="text-center py-8">
              <FileText className="w-12 h-12 text-muted-foreground/40 mx-auto mb-3" />
              <p className="text-muted-foreground">No documents uploaded yet</p>
            </div>
          ) : (
            <div className="space-y-3">
              {docs.map((doc) => (
                <Card key={doc.id}>
                  <CardContent className="p-4">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-3">
                        <div className="h-10 w-10 rounded-lg bg-blue-100 dark:bg-blue-900/30 flex items-center justify-center">
                          <FileText className="w-5 h-5 text-blue-600 dark:text-blue-400" />
                        </div>
                        <div>
                          <p className="text-sm font-medium text-foreground">{doc.original_filename}</p>
                          <p className="text-xs text-muted-foreground">
                            {doc.document_type || 'Unknown type'} &middot; {formatFileSize(doc.file_size_bytes)} &middot; {doc.created_at?.slice(0, 10)}
                          </p>
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge variant={getDocStatusVariant(doc.status)} className="capitalize">{doc.status}</Badge>
                        <button onClick={() => onViewFile(doc.id, doc.original_filename)} className="inline-flex items-center gap-1 text-xs text-primary hover:underline">
                          <Eye className="w-3 h-3" /> View
                        </button>
                        <button onClick={() => onDownloadFile(doc.id, doc.original_filename)} className="inline-flex items-center gap-1 text-xs text-primary hover:underline">
                          <Download className="w-3 h-3" /> Download
                        </button>
                      </div>
                    </div>
                    {doc.rejection_reason && (
                      <p className="text-xs text-destructive mt-2">Rejection reason: {doc.rejection_reason}</p>
                    )}
                    {doc.ocr_confidence != null && (
                      <p className="text-xs text-muted-foreground mt-1">OCR Confidence: {(doc.ocr_confidence * 100).toFixed(1)}%</p>
                    )}
                  </CardContent>
                </Card>
              ))}
            </div>
          )}

          {error && (
            <div className="flex items-start gap-2 p-3 mt-3 rounded-lg bg-destructive/5 border border-destructive/20 text-sm">
              <AlertCircle className="w-4 h-4 text-destructive flex-shrink-0 mt-0.5" />
              <p className="text-destructive">{error}</p>
            </div>
          )}
        </div>
      </DialogContent>
    </Dialog>
  )
}

function StudentCard({ s, onViewDocs }) {
  return (
    <Card>
      <CardContent className="p-4">
        <div className="flex items-start justify-between mb-2">
          <div>
            <p className="text-sm font-medium text-foreground">{s.full_name || s.name}</p>
            <p className="text-xs text-muted-foreground">{s.email}</p>
          </div>
          <Badge variant={getBadgeVariant(s.admission_status)} className="text-[10px]">{s.admission_status || 'pending'}</Badge>
        </div>
        <div className="flex items-center justify-between text-xs text-muted-foreground">
          <div className="flex items-center gap-3">
            <span className="capitalize">Stage: {s.onboarding_stage || s.stage || '-'}</span>
            <span>Mentor: {s.mentor_name || 'Not assigned'}</span>
          </div>
          <Button variant="ghost" size="sm" className="h-7 text-[11px]" onClick={() => onViewDocs(s)}>
            <Eye className="w-3 h-3 mr-1" /> Docs
          </Button>
        </div>
      </CardContent>
    </Card>
  )
}

export default function AdminStudents() {
  return <AppShell><AdminStudentsContent /></AppShell>
}

function AdminStudentsContent() {
  const router = useRouter()
  const [students, setStudents] = useState([])
  const [search, setSearch] = useState('')
  const [showDocsModal, setShowDocsModal] = useState(false)
  const [selectedStudent, setSelectedStudent] = useState(null)
  const [studentDocs, setStudentDocs] = useState([])
  const [docsLoading, setDocsLoading] = useState(false)
  const [fileError, setFileError] = useState(null)

  useEffect(() => {
    async function load() {
      try {
        const token = localStorage.getItem('token')
        const res = await fetch(`${API_BASE}/admin/users?role=student`, { headers: { Authorization: `Bearer ${token}` } })
        if (res.ok) setStudents(await res.json())
      } catch (e) { console.error(e) }
    }
    load()
  }, [])

  async function viewDocuments(student) {
    setSelectedStudent(student)
    setShowDocsModal(true)
    setDocsLoading(true)
    setFileError(null)
    try {
      const token = localStorage.getItem('token')
      const res = await fetch(`${API_BASE}/admin/students/${student.id}/documents`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (res.ok) {
        const data = await res.json()
        setStudentDocs(data.documents || [])
      }
    } catch (e) {
      console.error('Failed to load documents', e)
      setStudentDocs([])
    } finally {
      setDocsLoading(false)
    }
  }

  async function viewDocumentFile(docId, filename) {
    setFileError(null)
    try {
      const token = localStorage.getItem('token')
      const res = await fetch(`${API_BASE}/admin/documents/${docId}/file`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (!res.ok) {
        setFileError(`"${filename}" — file not available on server. The uploaded file may have been deleted.`)
        return
      }
      const blob = await res.blob()
      const url = window.URL.createObjectURL(blob)
      window.open(url, '_blank')
    } catch (e) {
      console.error('Failed to view document', e)
      setFileError(`Failed to view "${filename}"`)
    }
  }

  async function downloadDocumentFile(docId, filename) {
    setFileError(null)
    try {
      const token = localStorage.getItem('token')
      const res = await fetch(`${API_BASE}/admin/documents/${docId}/file`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (!res.ok) {
        setFileError(`"${filename}" — file not available on server. The uploaded file may have been deleted.`)
        return
      }
      const blob = await res.blob()
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = filename || 'document'
      document.body.appendChild(a)
      a.click()
      a.remove()
      window.URL.revokeObjectURL(url)
    } catch (e) {
      console.error('Failed to download document', e)
      setFileError(`Failed to download "${filename}"`)
    }
  }

  const filtered = students.filter(s =>
    (s.full_name || '').toLowerCase().includes(search.toLowerCase()) ||
    (s.email || '').toLowerCase().includes(search.toLowerCase())
  )

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Button variant="ghost" size="sm" onClick={() => router.back()}>
            <ArrowLeft className="w-4 h-4 mr-1" /> Back
          </Button>
          <div>
            <h1 className="text-2xl font-bold text-foreground">Students</h1>
            <p className="text-sm text-muted-foreground">Manage enrolled and prospective students</p>
          </div>
        </div>
        <Badge variant="info">{students.length} students</Badge>
      </div>

      <div className="relative max-w-sm">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
        <Input placeholder="Search students..." value={search} onChange={e => setSearch(e.target.value)} className="pl-9" />
      </div>

      <StudentDocsDialog
        open={showDocsModal}
        onOpenChange={setShowDocsModal}
        student={selectedStudent}
        docs={studentDocs}
        loading={docsLoading}
        error={fileError}
        onViewFile={viewDocumentFile}
        onDownloadFile={downloadDocumentFile}
      />

      {/* Mobile card list */}
      <div className="md:hidden space-y-3">
        {filtered.length === 0 ? (
          <div className="text-center py-12">
            <Users className="w-12 h-12 text-muted-foreground/40 mx-auto mb-3" />
            <p className="text-muted-foreground">No students found</p>
          </div>
        ) : filtered.map(s => <StudentCard key={s.id} s={s} onViewDocs={viewDocuments} />)}
      </div>

      {/* Desktop table */}
      <Card className="hidden md:block">
        <CardContent className="p-0">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border bg-muted/50">
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Name</th>
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Email</th>
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Status</th>
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Stage</th>
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Mentor</th>
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Documents</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((s) => (
                  <tr key={s.id} className="border-b border-border/50 hover:bg-accent/30 transition-colors">
                    <td className="py-3 px-4 text-foreground font-medium">{s.full_name || s.name}</td>
                    <td className="py-3 px-4 text-muted-foreground">{s.email}</td>
                    <td className="py-3 px-4">
                      <Badge variant={getBadgeVariant(s.admission_status)}>
                        {s.admission_status || 'pending'}
                      </Badge>
                    </td>
                    <td className="py-3 px-4 text-muted-foreground capitalize">{s.onboarding_stage || s.stage || '-'}</td>
                    <td className="py-3 px-4 text-muted-foreground">{s.mentor_name || 'Not assigned'}</td>
                    <td className="py-3 px-4">
                      <Button variant="ghost" size="sm" onClick={() => viewDocuments(s)}>
                        <Eye className="w-4 h-4 mr-1" /> View
                      </Button>
                    </td>
                  </tr>
                ))}
                {filtered.length === 0 && (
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
    </div>
  )
}
