'use client'

import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { Card, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Search, Users, FileText, Eye, Loader2, ArrowLeft, Download, AlertCircle } from 'lucide-react'

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'

export default function AdminStudents() {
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
        const errText = await res.text()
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
        const errText = await res.text()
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

  function formatFileSize(bytes) {
    if (!bytes) return '-'
    if (bytes < 1024) return bytes + ' B'
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
  }

  function getDocStatusVariant(status) {
    switch (status) {
      case 'verified': return 'success'
      case 'rejected': return 'destructive'
      case 'processing': return 'warning'
      default: return 'secondary'
    }
  }

  const filtered = students.filter(s =>
    (s.full_name || '').toLowerCase().includes(search.toLowerCase()) ||
    (s.email || '').toLowerCase().includes(search.toLowerCase())
  )

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Button variant="ghost" size="sm" onClick={() => router.back()}>
            <ArrowLeft className="w-4 h-4 mr-1" /> Back
          </Button>
          <div>
            <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Students</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">Manage enrolled and prospective students</p>
          </div>
        </div>
        <Badge variant="info">{students.length} students</Badge>
      </div>

      <div className="relative max-w-sm">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
        <Input placeholder="Search students..." value={search} onChange={e => setSearch(e.target.value)} className="pl-9" />
      </div>

      <Dialog open={showDocsModal} onOpenChange={setShowDocsModal}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>
              Documents for {selectedStudent?.full_name || selectedStudent?.name}
            </DialogTitle>
          </DialogHeader>
          <div className="mt-4">
            {docsLoading ? (
              <div className="flex items-center justify-center py-8">
                <Loader2 className="w-6 h-6 animate-spin text-slate-400" />
                <span className="ml-2 text-slate-500">Loading documents...</span>
              </div>
            ) : studentDocs.length === 0 ? (
              <div className="text-center py-8">
                <FileText className="w-12 h-12 text-slate-300 dark:text-slate-600 mx-auto mb-3" />
                <p className="text-slate-500">No documents uploaded yet</p>
              </div>
            ) : (
              <div className="space-y-3">
                {studentDocs.map((doc) => (
                  <Card key={doc.id}>
                    <CardContent className="p-4">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-3">
                          <div className="h-10 w-10 rounded-lg bg-blue-100 dark:bg-blue-900/30 flex items-center justify-center">
                            <FileText className="w-5 h-5 text-blue-600 dark:text-blue-400" />
                          </div>
                          <div>
                            <p className="text-sm font-medium text-slate-900 dark:text-white">{doc.original_filename}</p>
                            <p className="text-xs text-slate-500">
                              {doc.document_type || 'Unknown type'} &middot; {formatFileSize(doc.file_size_bytes)} &middot; {doc.created_at?.slice(0, 10)}
                            </p>
                          </div>
                        </div>
                        <div className="flex items-center gap-2">
                          <Badge variant={getDocStatusVariant(doc.status)} className="capitalize">{doc.status}</Badge>
                          <button
                            onClick={() => viewDocumentFile(doc.id, doc.original_filename)}
                            className="inline-flex items-center gap-1 text-xs text-blue-600 dark:text-blue-400 hover:underline"
                          >
                            <Eye className="w-3 h-3" /> View
                          </button>
                          <button
                            onClick={() => downloadDocumentFile(doc.id, doc.original_filename)}
                            className="inline-flex items-center gap-1 text-xs text-blue-600 dark:text-blue-400 hover:underline"
                          >
                            <Download className="w-3 h-3" /> Download
                          </button>
                        </div>
                      </div>
                      {doc.rejection_reason && (
                        <p className="text-xs text-rose-600 dark:text-rose-400 mt-2">Rejection reason: {doc.rejection_reason}</p>
                      )}
                      {doc.ocr_confidence != null && (
                        <p className="text-xs text-slate-500 mt-1">OCR Confidence: {(doc.ocr_confidence * 100).toFixed(1)}%</p>
                      )}
                    </CardContent>
                  </Card>
                ))}
              </div>
            )}

            {fileError && (
              <div className="flex items-start gap-2 p-3 mt-3 rounded-lg bg-rose-50 dark:bg-rose-500/5 border border-rose-200 dark:border-rose-800/50 text-sm">
                <AlertCircle className="w-4 h-4 text-rose-500 flex-shrink-0 mt-0.5" />
                <p className="text-rose-700 dark:text-rose-300">{fileError}</p>
              </div>
            )}
          </div>
        </DialogContent>
      </Dialog>

      <Card>
        <CardContent className="p-0">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/50">
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Name</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Email</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Status</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Stage</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Mentor</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Documents</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((s) => (
                  <tr key={s.id} className="border-b border-slate-100 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800/50">
                    <td className="py-3 px-4 text-slate-900 dark:text-white font-medium">{s.full_name || s.name}</td>
                    <td className="py-3 px-4 text-slate-600 dark:text-slate-400">{s.email}</td>
                    <td className="py-3 px-4">
                      <Badge variant={s.admission_status === 'approved' ? 'success' : s.admission_status === 'rejected' ? 'destructive' : 'warning'}>
                        {s.admission_status || 'pending'}
                      </Badge>
                    </td>
                    <td className="py-3 px-4 text-slate-600 dark:text-slate-400 capitalize">{s.onboarding_stage || s.stage || '-'}</td>
                    <td className="py-3 px-4 text-slate-600 dark:text-slate-400">{s.mentor_name || 'Not assigned'}</td>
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
                      <Users className="w-12 h-12 text-slate-300 dark:text-slate-600 mx-auto mb-3" />
                      <p className="text-slate-500">No students found</p>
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

function Input(props) {
  return (
    <input
      className="flex h-10 w-full rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 px-3 py-2 text-sm placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
      {...props}
    />
  )
}
