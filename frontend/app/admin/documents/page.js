'use client'

import { useState, useEffect, useCallback } from 'react'
import { motion } from 'framer-motion'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs'
import { Skeleton } from '@/components/ui/skeleton'
import AppShell from '@/components/AppShell'
import {
  FileText, CheckCircle2, XCircle, Eye, Download, User,
  RefreshCw, Loader2, Clock, Bot, AlertCircle, CheckCheck,
  Search, GraduationCap, Shield, AlertTriangle, FileCheck,
  Scan, ChevronRight, ExternalLink
} from 'lucide-react'

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'

function authHeader() {
  const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null
  return token ? { Authorization: `Bearer ${token}` } : {}
}

const STATUS_BADGE = {
  verified: 'success',
  rejected: 'destructive',
  uploaded: 'warning',
  processing: 'secondary',
}

export default function AdminDocumentsPage() {
  return <AppShell><AdminDocumentsContent /></AppShell>
}

function AdminDocumentsContent() {
  const [allDocs, setAllDocs] = useState([])
  const [loading, setLoading] = useState(true)
  const [selectedDoc, setSelectedDoc] = useState(null)
  const [verifying, setVerifying] = useState(null)
  const [remarks, setRemarks] = useState('')
  const [tab, setTab] = useState('queue')

  // Board result lookup state
  const [seatNumber, setSeatNumber] = useState('')
  const [motherName, setMotherName] = useState('')
  const [lookupLoading, setLookupLoading] = useState(false)
  const [lookupResult, setLookupResult] = useState(null)

  const loadDocs = useCallback(async () => {
    setLoading(true)
    try {
      const res = await fetch(`${API_BASE}/admin/all-documents`, { headers: authHeader() })
      if (res.ok) setAllDocs(await res.json())
    } catch (e) { console.error(e) }
    finally { setLoading(false) }
  }, [])

  useEffect(() => { loadDocs() }, [loadDocs]) // eslint-disable-line react-hooks/set-state-in-effect

  const handleVerify = async (docId, status) => {
    setVerifying(docId)
    try {
      const res = await fetch(`${API_BASE}/documents/${docId}/verify`, {
        method: 'PATCH',
        headers: { ...authHeader(), 'Content-Type': 'application/json' },
        body: JSON.stringify({ status, rejection_reason: remarks || undefined }),
      })
      if (res.ok) {
        const updated = await res.json()
        setAllDocs(prev => prev.map(d => d.id === docId ? { ...d, status: updated.status } : d))
        setSelectedDoc(null)
        setRemarks('')
      }
    } catch (e) { console.error(e) }
    finally { setVerifying(null) }
  }

  const handleBoardLookup = async () => {
    if (!seatNumber.trim() || !motherName.trim()) return
    setLookupLoading(true)
    setLookupResult(null)
    try {
      const res = await fetch(`${API_BASE}/admin/board-result/lookup`, {
        method: 'POST',
        headers: { ...authHeader(), 'Content-Type': 'application/json' },
        body: JSON.stringify({ seat_number: seatNumber, mother_name: motherName }),
      })
      if (res.ok) setLookupResult(await res.json())
    } catch (e) { console.error(e) }
    finally { setLookupLoading(false) }
  }

  const handleViewDoc = (docId) => {
    // Open file with auth — fetch and create object URL
    fetch(`${API_BASE}/admin/documents/${docId}/file`, { headers: authHeader() })
      .then(r => r.blob())
      .then(blob => {
        const url = URL.createObjectURL(blob)
        window.open(url, '_blank')
      })
      .catch(console.error)
  }

  const handleDownloadDoc = async (docId, filename) => {
    const res = await fetch(`${API_BASE}/admin/documents/${docId}/download`, { headers: authHeader() })
    if (!res.ok) return
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename || 'document'
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  }

  if (loading) return (
    <div className="space-y-6">
      <Skeleton className="h-8 w-64" />
      <div className="grid gap-4 md:grid-cols-3">{[...Array(3)].map((_, i) => <Skeleton key={i} className="h-28 rounded-xl" />)}</div>
    </div>
  )

  const pending = allDocs.filter(d => d.status === 'uploaded' || d.status === 'processing')
  const verified = allDocs.filter(d => d.status === 'verified')
  const rejected = allDocs.filter(d => d.status === 'rejected')

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5 mb-1">
            <div className="h-8 w-8 rounded-lg bg-gradient-to-br from-amber-500 to-orange-600 flex items-center justify-center">
              <FileCheck className="w-4 h-4 text-white" />
            </div>
            <h1 className="text-2xl sm:text-3xl font-bold text-foreground">Document Verification</h1>
          </div>
          <p className="text-muted-foreground">View, download and verify student documents</p>
        </div>
        <Button variant="outline" size="sm" onClick={loadDocs}>
          <RefreshCw className="w-3.5 h-3.5 mr-1.5" /> Refresh
        </Button>
      </div>

      {/* Stats */}
      <div className="grid gap-4 sm:grid-cols-3">
        {[
          { label: 'Pending Review', value: pending.length, color: 'text-amber-600', bg: 'bg-amber-100 dark:bg-amber-500/10', Icon: Clock },
          { label: 'Verified', value: verified.length, color: 'text-emerald-600', bg: 'bg-emerald-100 dark:bg-emerald-500/10', Icon: CheckCircle2 },
          { label: 'Rejected', value: rejected.length, color: 'text-rose-600', bg: 'bg-rose-100 dark:bg-rose-500/10', Icon: XCircle },
        ].map(({ label, value, color, bg, Icon }) => (
          <div key={label} className="rounded-xl border border-border bg-card p-4 flex items-center gap-3">
            <div className={`h-10 w-10 rounded-xl ${bg} flex items-center justify-center`}>
              <Icon className={`w-5 h-5 ${color}`} />
            </div>
            <div>
              <p className="text-xs text-muted-foreground">{label}</p>
              <p className="text-xl font-bold text-foreground">{value}</p>
            </div>
          </div>
        ))}
      </div>

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList>
          <TabsTrigger value="queue" className="gap-1.5">
            <Clock className="w-3.5 h-3.5" /> Pending Queue
            {pending.length > 0 && <Badge variant="warning" className="ml-1 text-[10px]">{pending.length}</Badge>}
          </TabsTrigger>
          <TabsTrigger value="all" className="gap-1.5">
            <FileText className="w-3.5 h-3.5" /> All Documents
          </TabsTrigger>
          <TabsTrigger value="board" className="gap-1.5">
            <Search className="w-3.5 h-3.5" /> Board Result Lookup
          </TabsTrigger>
        </TabsList>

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
                  className={`w-full text-left p-3 rounded-lg border transition-all ${selectedDoc?.id === doc.id ? 'border-indigo-300 dark:border-indigo-700 bg-indigo-50/50 dark:bg-indigo-500/5' : 'border-border hover:border-indigo-200 bg-card'}`}>
                  <div className="flex items-center gap-3">
                    <div className="h-9 w-9 rounded-lg bg-amber-100 dark:bg-amber-500/10 flex items-center justify-center flex-shrink-0">
                      <FileText className="w-4 h-4 text-amber-600" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium text-foreground truncate">{doc.document_type_display || doc.document_type?.replace(/_/g, ' ') || 'Document'}</p>
                      <p className="text-xs text-muted-foreground truncate">{doc.student?.full_name || 'Unknown'}</p>
                      <p className="text-[10px] text-muted-foreground truncate">{doc.original_filename}</p>
                    </div>
                    <Badge variant="warning" className="text-[10px] flex-shrink-0">Pending</Badge>
                  </div>
                </button>
              ))}
            </div>

            <div className="lg:col-span-2">
              {selectedDoc ? (
                <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-4">
                  <Card>
                    <CardHeader className="pb-3">
                      <div className="flex items-center justify-between flex-wrap gap-2">
                        <CardTitle className="text-sm flex items-center gap-2">
                          <User className="w-4 h-4" /> {selectedDoc.student?.full_name || 'Unknown Student'}
                        </CardTitle>
                        <div className="flex items-center gap-2">
                          <Button variant="outline" size="sm" onClick={() => handleViewDoc(selectedDoc.id)}>
                            <Eye className="w-3.5 h-3.5 mr-1.5" /> View
                          </Button>
                          <Button variant="outline" size="sm" onClick={() => handleDownloadDoc(selectedDoc.id, selectedDoc.original_filename)}>
                            <Download className="w-3.5 h-3.5 mr-1.5" /> Download
                          </Button>
                        </div>
                      </div>
                    </CardHeader>
                    <CardContent className="space-y-4">
                      <div className="grid gap-2 sm:grid-cols-2 text-xs">
                        {[
                          ['Type', selectedDoc.document_type_display || selectedDoc.document_type?.replace(/_/g,'  ') || '—'],
                          ['File', selectedDoc.original_filename],
                          ['Student Email', selectedDoc.student?.email || '—'],
                          ['OCR Confidence', selectedDoc.ocr_confidence != null ? `${Math.round(selectedDoc.ocr_confidence * 100)}%` : '—'],
                          ['AI Confidence', selectedDoc.classification_confidence != null ? `${Math.round(selectedDoc.classification_confidence * 100)}%` : '—'],
                          ['Uploaded', selectedDoc.created_at ? new Date(selectedDoc.created_at).toLocaleDateString() : '—'],
                        ].map(([k, v]) => (
                          <div key={k} className="p-2 rounded-lg bg-accent/30">
                            <p className="text-muted-foreground">{k}</p>
                            <p className="font-medium text-foreground truncate">{v}</p>
                          </div>
                        ))}
                      </div>

                      <div>
                        <label className="text-xs font-medium text-muted-foreground mb-1.5 block">Rejection Reason (if rejecting)</label>
                        <textarea value={remarks} onChange={e => setRemarks(e.target.value)}
                          placeholder="Optional reason for rejection..."
                          className="w-full h-16 px-3 py-2 text-sm rounded-lg border border-input bg-background resize-none focus:outline-none focus:ring-2 focus:ring-ring/30" />
                      </div>

                      <div className="flex gap-2">
                        <Button className="flex-1 gap-1.5" onClick={() => handleVerify(selectedDoc.id, 'verified')} disabled={!!verifying}>
                          {verifying ? <Loader2 className="w-4 h-4 animate-spin" /> : <CheckCheck className="w-4 h-4" />}
                          Approve & Verify
                        </Button>
                        <Button variant="outline" className="flex-1 gap-1.5 text-rose-600 border-rose-200 hover:bg-rose-50 dark:border-rose-800 dark:hover:bg-rose-500/10"
                          onClick={() => handleVerify(selectedDoc.id, 'rejected')} disabled={!!verifying}>
                          <XCircle className="w-4 h-4" /> Reject
                        </Button>
                      </div>
                    </CardContent>
                  </Card>
                </motion.div>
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
        </TabsContent>

        {/* ALL DOCUMENTS TAB */}
        <TabsContent value="all" className="mt-4">
          <Card>
            <CardHeader>
              <CardTitle>All Student Documents</CardTitle>
              <CardDescription>{allDocs.length} total documents</CardDescription>
            </CardHeader>
            <CardContent className="p-0">
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border bg-muted/50">
                      {['Student', 'Document Type', 'File', 'Status', 'Confidence', 'Actions'].map(h => (
                        <th key={h} className="text-left py-3 px-4 font-medium text-muted-foreground whitespace-nowrap">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {allDocs.map(doc => (
                      <tr key={doc.id} className="border-b border-border hover:bg-accent/30 transition-colors">
                        <td className="py-3 px-4">
                          <p className="font-medium text-foreground">{doc.student?.full_name || '—'}</p>
                          <p className="text-xs text-muted-foreground">{doc.student?.email}</p>
                        </td>
                        <td className="py-3 px-4 capitalize text-foreground">{doc.document_type_display || doc.document_type?.replace(/_/g, ' ') || '—'}</td>
                        <td className="py-3 px-4 text-muted-foreground text-xs max-w-[160px] truncate">{doc.original_filename}</td>
                        <td className="py-3 px-4">
                          <Badge variant={STATUS_BADGE[doc.status] || 'secondary'} className="capitalize">{doc.status}</Badge>
                        </td>
                        <td className="py-3 px-4">
                          {doc.ocr_confidence != null ? (
                            <div className="flex items-center gap-2">
                              <div className="w-16 h-1.5 rounded-full bg-accent overflow-hidden">
                                <div className="h-full rounded-full bg-emerald-500" style={{ width: `${Math.round(doc.ocr_confidence * 100)}%` }} />
                              </div>
                              <span className="text-xs text-muted-foreground">{Math.round(doc.ocr_confidence * 100)}%</span>
                            </div>
                          ) : '—'}
                        </td>
                        <td className="py-3 px-4">
                          <div className="flex items-center gap-1">
                            <Button variant="ghost" size="sm" onClick={() => handleViewDoc(doc.id)} title="View">
                              <Eye className="w-3.5 h-3.5" />
                            </Button>
                            <Button variant="ghost" size="sm" onClick={() => handleDownloadDoc(doc.id, doc.original_filename)} title="Download">
                              <Download className="w-3.5 h-3.5" />
                            </Button>
                            {(doc.status === 'uploaded' || doc.status === 'processing') && (
                              <Button variant="ghost" size="sm" onClick={() => { setSelectedDoc(doc); setTab('queue') }}>
                                Review
                              </Button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                    {allDocs.length === 0 && (
                      <tr><td colSpan={6} className="py-10 text-center text-muted-foreground">No documents found</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        {/* BOARD RESULT LOOKUP TAB */}
        <TabsContent value="board" className="mt-4">
          <div className="max-w-xl mx-auto space-y-6">
            <Card className="bg-gradient-to-br from-indigo-50/50 to-purple-50/50 dark:from-indigo-950/20 dark:to-purple-950/20 border-indigo-200/50 dark:border-indigo-800/50">
              <CardHeader>
                <div className="flex items-center gap-2">
                  <GraduationCap className="w-5 h-5 text-indigo-500" />
                  <CardTitle>Board Result Verification</CardTitle>
                </div>
                <CardDescription>
                  Enter a student&apos;s seat number and mother&apos;s name to automatically fetch and verify their board result from uploaded documents.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-3">
                  <div>
                    <label className="text-xs font-medium text-muted-foreground block mb-1.5">Seat Number / Roll Number</label>
                    <input value={seatNumber} onChange={e => setSeatNumber(e.target.value)}
                      placeholder="e.g. A123456 or 12345678"
                      className="w-full h-10 px-3 rounded-lg border border-input bg-background text-sm focus:outline-none focus:ring-2 focus:ring-ring/30" />
                  </div>
                  <div>
                    <label className="text-xs font-medium text-muted-foreground block mb-1.5">Mother&apos;s Name</label>
                    <input value={motherName} onChange={e => setMotherName(e.target.value)}
                      placeholder="e.g. Sunita Sharma"
                      onKeyDown={e => e.key === 'Enter' && handleBoardLookup()}
                      className="w-full h-10 px-3 rounded-lg border border-input bg-background text-sm focus:outline-none focus:ring-2 focus:ring-ring/30" />
                  </div>
                  <Button className="w-full gap-2" onClick={handleBoardLookup} disabled={lookupLoading || !seatNumber.trim() || !motherName.trim()}>
                    {lookupLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
                    Lookup Board Result
                  </Button>
                </div>

                {lookupResult && (
                  <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="mt-4">
                    {lookupResult.found ? (
                      <div className="space-y-3">
                        <div className={`flex items-center gap-2 p-3 rounded-lg ${lookupResult.verification_status === 'matched' ? 'bg-emerald-50 dark:bg-emerald-500/10 border border-emerald-200/50' : 'bg-amber-50 dark:bg-amber-500/10 border border-amber-200/50'}`}>
                          {lookupResult.verification_status === 'matched'
                            ? <CheckCircle2 className="w-5 h-5 text-emerald-500 flex-shrink-0" />
                            : <AlertTriangle className="w-5 h-5 text-amber-500 flex-shrink-0" />}
                          <div>
                            <p className="text-sm font-semibold">{lookupResult.verification_status === 'matched' ? 'Matched via OCR' : 'Partial Match'}</p>
                            {lookupResult.note && <p className="text-xs text-muted-foreground">{lookupResult.note}</p>}
                          </div>
                        </div>

                        <div className="grid gap-2">
                          <p className="text-xs font-semibold text-foreground">Student Info</p>
                          {[
                            ['Name', lookupResult.student?.full_name],
                            ['Email', lookupResult.student?.email],
                            ['Admission Status', lookupResult.student?.admission_status],
                          ].map(([k, v]) => v ? (
                            <div key={k} className="flex justify-between py-1.5 border-b border-border/50 text-xs">
                              <span className="text-muted-foreground">{k}</span>
                              <span className="font-medium text-foreground capitalize">{v?.replace(/_/g, ' ')}</span>
                            </div>
                          ) : null)}

                          <p className="text-xs font-semibold text-foreground mt-2">Board Data</p>
                          {[
                            ['Seat Number', lookupResult.board_data?.seat_number],
                            ['Student Name', lookupResult.board_data?.student_name],
                            ['Mother Name', lookupResult.board_data?.mother_name],
                            ['Board', lookupResult.board_data?.board],
                            ['Percentage', lookupResult.board_data?.percentage],
                            ['Marks', lookupResult.board_data?.marks],
                            ['Year', lookupResult.board_data?.year],
                            ['Result', lookupResult.board_data?.result],
                          ].map(([k, v]) => v ? (
                            <div key={k} className="flex justify-between py-1.5 border-b border-border/50 text-xs">
                              <span className="text-muted-foreground">{k}</span>
                              <span className="font-medium text-foreground">{v}</span>
                            </div>
                          ) : null)}
                        </div>
                      </div>
                    ) : (
                      <div className="p-4 rounded-lg bg-rose-50 dark:bg-rose-500/10 border border-rose-200/50 dark:border-rose-800/50 flex items-start gap-3">
                        <XCircle className="w-5 h-5 text-rose-500 flex-shrink-0 mt-0.5" />
                        <div>
                          <p className="text-sm font-semibold text-rose-700 dark:text-rose-300">Not Found</p>
                          <p className="text-xs text-muted-foreground mt-1">{lookupResult.message}</p>
                        </div>
                      </div>
                    )}
                  </motion.div>
                )}
              </CardContent>
            </Card>

            <div className="p-4 rounded-xl border border-border bg-card/50">
              <div className="flex items-start gap-3">
                <Bot className="w-5 h-5 text-indigo-500 flex-shrink-0 mt-0.5" />
                <div>
                  <p className="text-sm font-semibold text-foreground">How it works</p>
                  <ul className="text-xs text-muted-foreground mt-1.5 space-y-1">
                    <li>• Searches OCR-extracted data from uploaded marksheets</li>
                    <li>• Fuzzy-matches mother&apos;s name for partial matches</li>
                    <li>• Falls back to application guardian name if no OCR match</li>
                    <li>• Students must have uploaded their marksheet for exact match</li>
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
