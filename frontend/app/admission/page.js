'use client'
import { withStudentRoute } from '@/lib/protected-route'

import { useCallback, useEffect, useState, useRef, Suspense } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import AppShell from '@/components/AppShell'
import { useAuth } from '@/lib/auth'
import { admission as admissionApi, documents as docsApi } from '@/lib/api'
import { useSessionChat } from '@/lib/session-chat'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { Skeleton } from '@/components/ui/skeleton'
import { Card, CardContent } from '@/components/ui/card'
import { useToast } from '@/components/ui/Toast'
import { MarkdownRenderer } from '@/components/MarkdownRenderer'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Send, Loader2, Sparkles, CheckCircle2, Bot, User,
  ChevronRight, ArrowRight, School, FileText, GraduationCap,
  AlertCircle, HelpCircle, Lightbulb, Zap, Target, BookOpen,
  MessageSquare, ClipboardList, Building2, Calendar, Phone,
  Mail, MapPin, Globe, Users, Upload, RefreshCw, X, Check, ShieldAlert, Trash2
} from 'lucide-react'

// Field definitions for rendering form
const FORM_SECTIONS = [
  {
    title: "Personal Details",
    fields: [
      { key: 'full_name', label: 'Full Name', type: 'text', icon: User, placeholder: 'e.g. Rahul Sharma', required: true },
      { key: 'email', label: 'Email Address', type: 'email', icon: Mail, placeholder: 'e.g. rahul@example.com', required: true },
      { key: 'phone', label: 'Mobile Number', type: 'tel', icon: Phone, placeholder: 'e.g. +91 98765 43210', required: true, forceManual: true },
      { key: 'date_of_birth', label: 'Date of Birth', type: 'date', icon: Calendar, required: true },
      { key: 'gender', label: 'Gender', type: 'select', icon: Users, options: ['Male', 'Female', 'Transgender'], placeholder: 'Select Gender', required: true },
      { key: 'nationality', label: 'Nationality', type: 'text', icon: Globe, placeholder: 'e.g. Indian', required: true },
      { key: 'category', label: 'Category / Caste', type: 'select', icon: Target, options: ['General', 'OBC', 'SC', 'ST', 'NT', 'VJNT', 'SBC', 'EWS', 'Other'], placeholder: 'Select Category', required: true },
    ]
  },
  {
    title: "Address",
    fields: [
      { key: 'address_line1', label: 'Address Line 1', type: 'text', icon: MapPin, placeholder: 'e.g. H.No 123, Street 5', required: true },
      { key: 'city', label: 'City', type: 'text', icon: Building2, placeholder: 'e.g. Chandigarh', required: true },
      { key: 'state', label: 'State', type: 'text', icon: MapPin, placeholder: 'e.g. Chandigarh', required: true },
      { key: 'postal_code', label: 'Postal Code', type: 'text', icon: MapPin, placeholder: 'e.g. 160015', required: true },
      { key: 'country', label: 'Country', type: 'text', icon: Globe, placeholder: 'e.g. India', required: true },
    ]
  },
  {
    title: "Academic & Preferences",
    fields: [
      { key: 'program_choice', label: 'Preferred Program / Branch', type: 'text', icon: GraduationCap, placeholder: 'e.g. B.Tech Computer Engineering', required: true },
      { key: 'previous_institution', label: 'Previous Institution (HSC)', type: 'text', icon: School, placeholder: 'e.g. DAV Junior College', required: true },
      { key: 'board_10', label: '10th Board', type: 'text', icon: BookOpen, placeholder: 'e.g. CBSE', required: true },
      { key: 'seat_no_10', label: '10th Seat / Roll Number', type: 'text', icon: FileText, placeholder: 'e.g. S123456', required: true },
      { key: 'passing_year_10', label: '10th Passing Year', type: 'text', icon: Calendar, placeholder: 'e.g. 2021', required: true },
      { key: 'percentage_10', label: '10th Percentage Marks', type: 'text', icon: Target, placeholder: 'e.g. 91.5%', required: true },
      { key: 'board_12', label: '12th Board', type: 'text', icon: BookOpen, placeholder: 'e.g. Maharashtra State Board', required: true },
      { key: 'seat_no_12', label: '12th Seat / Roll Number', type: 'text', icon: FileText, placeholder: 'e.g. H987654', required: true },
      { key: 'passing_year_12', label: '12th Passing Year', type: 'text', icon: Calendar, placeholder: 'e.g. 2023', required: true },
      { key: 'percentage_12', label: '12th Percentage Marks', type: 'text', icon: Target, placeholder: 'e.g. 89.2%', required: true },
      { key: 'stream', label: '12th Stream', type: 'text', icon: BookOpen, placeholder: 'e.g. Science / Commerce / Arts', required: true },
    ]
  },
  {
    title: "Guardian & Other Info",
    fields: [
      { key: 'guardian_name', label: 'Guardian / Parent Name', type: 'text', icon: Users, placeholder: 'e.g. Manoj Sharma', required: true },
      { key: 'guardian_phone', label: 'Guardian Contact Number', type: 'tel', icon: Phone, placeholder: 'e.g. +91 98765 43211', required: true },
      { key: 'extracurriculars', label: 'Extracurriculars & Achievements', type: 'textarea', icon: Target, placeholder: 'e.g. State level chess player, CET percentile: 92', required: false },
      { key: 'statement_of_purpose', label: 'Statement of Purpose (SOP)', type: 'textarea', icon: FileText, placeholder: 'Write a brief summary explaining why you want to apply for this course.', required: false },
    ]
  }
]

function AdmissionPage() {
  return (
    <AppShell>
      <Suspense fallback={null}>
        <AdmissionContent />
      </Suspense>
    </AppShell>
  )
}

function AdmissionContent() {
  const { user } = useAuth()
  const router = useRouter()
  const { addToast } = useToast()
  const searchParams = useSearchParams()
  const stepParam = searchParams.get('step')
  
  // Steps: 1 = Upload, 2 = Verify & Edit, 3 = Submitted
  const [currentStep, setCurrentStep] = useState(1)

  useEffect(() => {
    if (stepParam) {
      const parsedStep = parseInt(stepParam)
      if (!isNaN(parsedStep)) {
        setCurrentStep(parsedStep)
      }
    }
  }, [stepParam])
  const [loading, setLoading] = useState(true)
  const [formData, setFormData] = useState({})
  
  // OCR Source tracking per field to display badges
  const [fieldSources, setFieldSources] = useState({})
  const [autoFilledFields, setAutoFilledFields] = useState([])
  const [stillMissingFields, setStillMissingFields] = useState([])

  // Document Upload States
  const [documentsState, setDocumentsState] = useState({
    aadhaar: { id: null, status: 'empty', file: null, name: 'Aadhaar Card', preview: null, err: null },
    ssc_leaving_certificate: { id: null, status: 'empty', file: null, name: 'SSC (10th) Leaving Certificate', preview: null, err: null },
    ssc_marksheet: { id: null, status: 'empty', file: null, name: 'SSC (10th) Result', preview: null, err: null },
    hsc_leaving_certificate: { id: null, status: 'empty', file: null, name: 'HSC (12th) Leaving Certificate', preview: null, err: null },
    hsc_marksheet: { id: null, status: 'empty', file: null, name: 'HSC (12th) Result', preview: null, err: null },
  })

  // Normalize preview: backend stores {schemaVersion, fields: {...}, ...}
  // but the old code stored flat extracted_fields directly. Handle both.
  const getPreviewFields = (preview) => {
    if (!preview) return null;
    if (preview.fields && typeof preview.fields === 'object') return preview.fields;
    return preview;
  };

  const PREVIEW_KEY_ALIASES = {
    name: ['name', 'candidateName', 'studentName', 'candidate_name', 'student_name', 'full_name'],
    gender: ['gender', 'sex'],
    dateOfBirth: ['dateOfBirth', 'date_of_birth', 'dob', 'birth_date'],
    dob: ['dateOfBirth', 'date_of_birth', 'dob', 'birth_date'],
    lastSchoolAttended: ['lastSchoolAttended', 'last_school_attended', 'school_name', 'college_name', 'institution_name'],
    board: ['board', 'boardName', 'board_name'],
    boardName: ['boardName', 'board', 'board_name'],
    seatNumber: ['seatNumber', 'seat_number', 'seat_no', 'roll_number', 'roll_no'],
    examYear: ['examYear', 'exam_year', 'passing_year', 'year'],
    percentage: ['percentage', 'percent', 'pct', 'totalMarks', 'total_marks'],
    stream: ['stream'],
    caste: ['caste', 'category'],
    nationality: ['nationality'],
  };

  // Read a field from preview with multiple key fallbacks & alias resolution
  const getPreviewVal = (preview, ...keys) => {
    const pf = getPreviewFields(preview);
    if (!pf || typeof pf !== 'object') return '-';

    const expandedKeys = [];
    for (const k of keys) {
      expandedKeys.push(k);
      const aliases = PREVIEW_KEY_ALIASES[k] || [];
      for (const a of aliases) {
        if (!expandedKeys.includes(a)) expandedKeys.push(a);
      }
    }

    for (const key of expandedKeys) {
      const v = pf[key];
      if (v != null && v !== '') {
        if (typeof v === 'object') {
          if (v.value !== undefined && v.value != null && String(v.value).trim()) {
            return String(v.value).trim();
          }
          if (v.firstName || v.surname) {
            const parts = [v.firstName, v.middleName, v.surname].filter(Boolean);
            if (parts.length > 0) return parts.join(' ');
          }
          if (v.raw && String(v.raw).trim()) {
            return String(v.raw).trim();
          }
          continue;
        }
        const s = String(v).trim();
        if (s) return s;
      }
    }
    return '-';
  };

  // Chat Sidebar States
  const [chatOpen, setChatOpen] = useState(false)
  const [messages, setMessages] = useSessionChat(user?.id, 'admission', [
    {
      role: 'assistant',
      content: "Hello! I am your AI Admission Assistant. I'm here to help you review, verify, or fill in any missing details on your admission application. How can I help you today?",
      type: 'info'
    }
  ])
  const [chatInput, setChatInput] = useState('')
  const [chatSending, setChatSending] = useState(false)

  const chatRef = useRef(null)

  // 1. Initial Load of Application & Documents
  const loadData = useCallback(async () => {
    try {
      setLoading(true)
      const app = await admissionApi.getApplication()
      if (!app.country) app.country = 'India'
      setFormData(app)

      // Query existing user documents to resume state
      const docsList = await docsApi.listMine()
      setDocumentsState(prev => {
        const updatedDocs = { ...prev }
        docsList.forEach(doc => {
          const type = doc.document_type
          if (type in updatedDocs) {
            const s = doc.status ? doc.status.toLowerCase() : ''
            if (s === 'extraction_completed' || s === 'verified') {
              updatedDocs[type] = {
                id: doc.id,
                status: 'processed',
                file: null,
                name: updatedDocs[type].name,
                preview: doc.extracted_fields || null,
                filename: doc.original_filename || doc.filename,
                err: null
              }
            } else {
              updatedDocs[type] = {
                ...updatedDocs[type],
                id: doc.id,
              }
            }
          }
        })
        return updatedDocs
      })

      // Detect initial sources
      const sources = {}
      Object.keys(app).forEach(k => {
        if (app[k] && k !== 'id' && k !== 'user_id' && k !== 'pipeline_percent' && k !== 'updated_at') {
          // If already filled and matches something, assume manual/loaded unless auto-filled later
          sources[k] = 'saved'
        }
      })
      setFieldSources(sources)

    } catch (err) {
      console.error('Error loading data:', err)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadData()
  }, [loadData])

  useEffect(() => {
    if (chatOpen) {
      chatRef.current?.scrollTo({ top: chatRef.current.scrollHeight, behavior: 'smooth' })
    }
  }, [messages, chatOpen])

  // 2. Handle File Uploads & OCR trigger
  const handleFileUpload = async (type, file) => {
    if (!file) return

    setDocumentsState(prev => ({
      ...prev,
      [type]: { ...prev[type], status: 'uploading', file, err: null }
    }))

    try {
      const fd = new FormData()
      fd.append('file', file)
      fd.append('document_type', type)

      const doc = await docsApi.upload(fd)

      // Update state to processing OCR
      setDocumentsState(prev => ({
        ...prev,
        [type]: { ...prev[type], id: doc.id, status: 'processing', filename: file.name }
      }))

      // Call OCR extraction endpoint
      const ocrResult = await docsApi.processOCR(doc.id)

      setDocumentsState(prev => ({
        ...prev,
        [type]: {
          ...prev[type],
          id: doc.id,
          status: 'processed',
          preview: ocrResult.extracted_fields || { message: "Extracted successfully" },
        }
      }))

    } catch (err) {
      console.error(`Upload error for ${type}:`, err)
      setDocumentsState(prev => ({
        ...prev,
        [type]: { ...prev[type], status: 'error', err: err.message || 'Processing failed' }
      }))
    }
  }

  // 2b. Delete a specific document
  const handleDeleteDocument = async (type) => {
    const docItem = documentsState[type]
    const docName = docItem?.name || type
    if (!confirm(`Are you sure you want to delete ${docName}? You will need to upload it again.`)) return

    try {
      if (docItem?.id) {
        await docsApi.deleteDocument(docItem.id)
      } else {
        const docsList = await docsApi.listMine()
        const found = docsList.find(d => d.document_type === type)
        if (found) {
          await docsApi.deleteDocument(found.id)
        }
      }

      setDocumentsState(prev => ({
        ...prev,
        [type]: {
          id: null,
          status: 'empty',
          file: null,
          name: prev[type].name,
          preview: null,
          err: null
        }
      }))

      addToast(`${docName} deleted successfully.`, 'info')
    } catch (err) {
      console.error(`Error deleting ${type}:`, err)
      addToast(`Could not delete ${docName}: ${err.message}`, 'error')
    }
  }

  // 2c. Reset / Delete all uploaded documents
  const handleResetAllDocuments = async () => {
    if (!confirm('Are you sure you want to delete all uploaded documents and reset? This cannot be undone.')) return

    try {
      setLoading(true)
      await docsApi.clearAll()
      setDocumentsState({
        aadhaar: { id: null, status: 'empty', file: null, name: 'Aadhaar Card', preview: null, err: null },
        ssc_leaving_certificate: { id: null, status: 'empty', file: null, name: 'SSC (10th) Leaving Certificate', preview: null, err: null },
        ssc_marksheet: { id: null, status: 'empty', file: null, name: 'SSC (10th) Result', preview: null, err: null },
        hsc_leaving_certificate: { id: null, status: 'empty', file: null, name: 'HSC (12th) Leaving Certificate', preview: null, err: null },
        hsc_marksheet: { id: null, status: 'empty', file: null, name: 'HSC (12th) Result', preview: null, err: null },
      })
      addToast('All documents have been deleted and reset.', 'info')
    } catch (err) {
      console.error('Error resetting documents:', err)
      addToast(`Failed to reset documents: ${err.message}`, 'error')
    } finally {
      setLoading(false)
    }
  }

  // 3. Trigger OCR Auto-fill Call
  const handleAutoFill = async () => {
    setLoading(true)
    try {
      const result = await admissionApi.autoFill()
      
      // Update form data and auto-fill statistics
      setFormData(result.application)
      setAutoFilledFields(result.auto_filled_fields)
      setStillMissingFields(result.still_missing_fields)

      // Map sources dynamically
      const sources = { ...fieldSources }
      result.auto_filled_fields.forEach(field => {
        if (field === 'date_of_birth' || field === 'gender' || field === 'address_line1' || field === 'city' || field === 'state' || field === 'postal_code' || field === 'aadhaar_masked' || field === 'full_name') {
          sources[field] = 'aadhaar'
        } else if (field === 'board_10' || field === 'nationality' || field === 'category') {
          sources[field] = 'ssc_lc'
        } else if (field === 'passing_year_10' || field === 'seat_no_10' || field === 'percentage_10') {
          sources[field] = 'ssc_result'
        } else if (field === 'previous_institution') {
          sources[field] = 'hsc_lc'
        } else if (field === 'board_12' || field === 'passing_year_12' || field === 'seat_no_12' || field === 'percentage_12' || field === 'stream') {
          sources[field] = 'hsc_result'
        } else {
          sources[field] = 'system'
        }
      })
      
      // Force manual phone mapping
      sources['phone'] = 'manual'
      
      setFieldSources(sources)

      // Advance to next step (Review)
      setCurrentStep(2)
    } catch (err) {
      console.error('Auto fill error:', err)
      addToast('Auto-fill failed: ' + err.message, 'error')
    } finally {
      setLoading(false)
    }
  }

  // 4. Handle Direct Form Edits
  const handleFormChange = (key, val) => {
    setFormData(prev => ({ ...prev, [key]: val }))
    setFieldSources(prev => ({ ...prev, [key]: 'manual' }))
    if (stillMissingFields.includes(key)) {
      setStillMissingFields(prev => prev.filter(f => f !== key))
    }
  }

  // 5. Submit patched form values to DB
  const handleSaveAndSubmit = async (e) => {
    if (e) e.preventDefault()

    // Validate manual phone check
    if (!formData.phone || !formData.phone.trim()) {
      addToast("Mobile number is mandatory. Please enter it manually.", 'error')
      const phoneInput = document.getElementById("field-phone")
      phoneInput?.scrollIntoView({ behavior: 'smooth' })
      phoneInput?.focus()
      return
    }

    setLoading(true)
    try {
      // Save all current edits to the database
      const cleanedData = { ...formData }
      delete cleanedData.id
      delete cleanedData.user_id
      delete cleanedData.pipeline_percent
      delete cleanedData.updated_at

      await admissionApi.patchApplication(cleanedData)
      setCurrentStep(3)
    } catch (err) {
      console.error('Error submitting application:', err)
      addToast('Submission failed: ' + err.message, 'error')
    } finally {
      setLoading(false)
    }
  }

  // 6. AI Assistant turn helper
  const handleSendChat = async () => {
    const query = chatInput.trim()
    if (!query || chatSending) return

    const lastAssistantMsg = [...messages].reverse().find(m => m.role === 'assistant')?.content || null

    setChatInput('')
    setChatSending(true)
    setMessages(prev => [...prev, { role: 'user', content: query }])

    try {
      const result = await admissionApi.assistantChat(query, lastAssistantMsg)
      setFormData(result.application)

      if (result.fields_updated?.length) {
        const sources = { ...fieldSources }
        result.fields_updated.forEach(f => {
          sources[f] = 'chat'
        })
        setFieldSources(sources)
      }

      setMessages(prev => [
        ...prev,
        {
          role: 'assistant',
          content: result.answer || result.message || 'Form updated successfully!',
          type: result.fields_updated?.length ? 'success' : 'info'
        }
      ])
    } catch (err) {
      setMessages(prev => [
        ...prev,
        { role: 'assistant', content: 'Could not connect to the assistant right now.', type: 'error' }
      ])
    } finally {
      setChatSending(false)
    }
  }

  if (loading && currentStep === 1) {
    return (
      <div className="space-y-6 max-w-6xl mx-auto p-4">
        <Skeleton className="h-12 w-64 rounded-xl" />
        <div className="grid gap-6 md:grid-cols-3">
          <Skeleton className="h-[250px] rounded-2xl" />
          <Skeleton className="h-[250px] rounded-2xl" />
          <Skeleton className="h-[250px] rounded-2xl" />
        </div>
      </div>
    )
  }

  const uploadReady =
    (documentsState.aadhaar.status === 'processed') &&
    (documentsState.ssc_leaving_certificate.status === 'processed' || documentsState.hsc_leaving_certificate.status === 'processed') &&
    (documentsState.ssc_marksheet.status === 'processed') &&
    (documentsState.hsc_marksheet.status === 'processed')

  return (
    <div className="max-w-7xl mx-auto p-4 md:p-6 space-y-6">
      
      {/* 3-Step Elegant Workflow Header */}
      <div className="relative overflow-hidden rounded-2xl bg-accent/50 border border-border/60 p-6 flex flex-col md:flex-row md:items-center justify-between gap-6 shadow-sm">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <div className="h-8 w-8 rounded-lg bg-indigo-500 flex items-center justify-center shadow-md shadow-indigo-500/25">
              <GraduationCap className="w-4 h-4 text-white animate-pulse" />
            </div>
            <h1 className="text-xl md:text-2xl font-bold tracking-tight text-foreground">Smart Auto-Fill Admission System</h1>
          </div>
          <p className="text-sm text-muted-foreground">Upload documents to extract details and auto-fill your profile instantly.</p>
        </div>

        {/* Dynamic Progress indicator */}
        <div className="flex items-center gap-3">
          {[
            { s: 1, label: 'Upload Documents' },
            { s: 2, label: 'Review & Verify' },
            { s: 3, label: 'Submit Draft' }
          ].map((item, idx) => (
            <div key={item.s} className="flex items-center">
              <div className="flex flex-col items-center">
                <div className={`h-8 w-8 rounded-full flex items-center justify-center font-bold text-xs transition-all duration-300 ${
                  currentStep === item.s
                    ? 'bg-primary text-primary-foreground ring-4 ring-primary/20'
                    : currentStep > item.s
                      ? 'bg-emerald-500 text-white'
                      : 'bg-accent text-muted-foreground'
                }`}>
                  {currentStep > item.s ? <Check className="w-4 h-4" /> : item.s}
                </div>
                <span className="text-[10px] font-medium text-muted-foreground mt-1 hidden sm:inline">{item.label}</span>
              </div>
              {idx < 2 && (
                <div className={`w-8 md:w-16 h-0.5 mx-2 rounded transition-all duration-300 ${
                  currentStep > item.s ? 'bg-emerald-500' : 'bg-accent'
                }`} />
              )}
            </div>
          ))}
        </div>
      </div>

      {/* STEP 1: Upload Documents view */}
      {currentStep === 1 && (
        <div className="space-y-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-card border border-border/70 p-4 rounded-xl shadow-sm">
            <div>
              <h2 className="text-sm font-semibold text-foreground">Upload Required Certificates & Marksheets</h2>
              <p className="text-xs text-muted-foreground mt-0.5">Upload high quality scans or PDFs to extract details and auto-fill your profile.</p>
            </div>
            {Object.values(documentsState).some(d => d.status !== 'empty') && (
              <Button
                variant="outline"
                size="sm"
                onClick={handleResetAllDocuments}
                className="text-xs text-red-600 dark:text-red-400 hover:text-red-700 hover:bg-red-50 dark:hover:bg-red-950/20 border-red-200 dark:border-red-900/50 gap-1.5 h-8 self-start sm:self-auto"
              >
                <Trash2 className="w-3.5 h-3.5" />
                <span>Reset All Documents</span>
              </Button>
            )}
          </div>

          <div className="grid gap-6 md:grid-cols-3">
            
            {/* Aadhaar Card card */}
            <Card className="overflow-hidden border border-border/80 bg-card hover:border-indigo-500/30 transition-all duration-300 shadow-sm relative group">
              <div className="h-1.5 w-full bg-primary" />
              <CardContent className="p-5 flex flex-col justify-between h-[280px]">
                <div>
                  <div className="flex justify-between items-start mb-3">
                    <span className="text-xs font-semibold text-muted-foreground tracking-wider uppercase">Mandatory</span>
                    <Badge variant={
                      documentsState.aadhaar.status === 'processed' ? 'success' :
                      documentsState.aadhaar.status === 'empty' ? 'secondary' : 'warning'
                    } className="text-[10px] gap-1">
                      {documentsState.aadhaar.status === 'processed' && <Check className="w-3 h-3" />}
                      {documentsState.aadhaar.status === 'processed' ? 'Ready' :
                       documentsState.aadhaar.status === 'empty' ? 'Missing' : 'Processing...'}
                    </Badge>
                  </div>
                  <h3 className="font-bold text-foreground mb-1">Aadhaar Card</h3>
                  <p className="text-xs text-muted-foreground mb-4">Upload the front/back card to auto-fill identity & address.</p>
                </div>

                <div className="space-y-3">
                  {documentsState.aadhaar.status === 'empty' && (
                    <label className="border-2 border-dashed border-border group-hover:border-indigo-500/50 hover:bg-indigo-500/[0.02] rounded-xl p-6 flex flex-col items-center justify-center cursor-pointer transition-all duration-200">
                      <Upload className="w-8 h-8 text-muted-foreground mb-2 group-hover:text-indigo-500 transition-colors" />
                      <span className="text-xs font-semibold text-foreground">Select File</span>
                      <span className="text-[10px] text-muted-foreground mt-0.5">JPEG or PDF up to 5MB</span>
                      <input type="file" className="hidden" accept="image/*,application/pdf" onChange={(e) => handleFileUpload('aadhaar', e.target.files[0])} />
                    </label>
                  )}

                  {documentsState.aadhaar.status === 'uploading' && (
                    <div className="h-24 flex flex-col items-center justify-center gap-2">
                      <Loader2 className="w-8 h-8 text-indigo-500 animate-spin" />
                      <span className="text-xs text-muted-foreground">Uploading file...</span>
                    </div>
                  )}

                  {documentsState.aadhaar.status === 'processing' && (
                    <div className="h-24 flex flex-col items-center justify-center gap-2">
                      <Sparkles className="w-8 h-8 text-purple-500 animate-pulse" />
                      <span className="text-xs text-purple-600 dark:text-purple-400 font-medium">Extracting OCR text...</span>
                    </div>
                  )}

                  {documentsState.aadhaar.status === 'processed' && (
                    <div className="p-3 bg-emerald-500/[0.05] border border-emerald-500/20 rounded-xl space-y-2">
                      <div className="flex items-center gap-2 text-xs font-semibold text-emerald-700 dark:text-emerald-300">
                        <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                        <span>OCR Successfully Parsed</span>
                      </div>
                      <div className="text-[10px] text-muted-foreground space-y-0.5">
                        <p className="truncate">Name: {getPreviewVal(documentsState.aadhaar.preview, 'name')}</p>
                        <p>Gender: {getPreviewVal(documentsState.aadhaar.preview, 'gender')}</p>
                        <p className="truncate">DOB: {getPreviewVal(documentsState.aadhaar.preview, 'dateOfBirth', 'dob')}</p>
                      </div>
                      <div className="flex items-center justify-between mt-2 pt-1.5 border-t border-emerald-500/10">
                        <label className="text-[10px] text-indigo-500 hover:text-indigo-600 font-semibold cursor-pointer flex items-center gap-1">
                          <RefreshCw className="w-2.5 h-2.5" />
                          <span>Change Document</span>
                          <input type="file" className="hidden" accept="image/*,application/pdf" onChange={(e) => handleFileUpload('aadhaar', e.target.files[0])} />
                        </label>
                        <button
                          type="button"
                          onClick={() => handleDeleteDocument('aadhaar')}
                          className="text-[10px] text-red-500 hover:text-red-700 font-semibold flex items-center gap-1 transition-colors"
                        >
                          <Trash2 className="w-2.5 h-2.5" />
                          <span>Delete</span>
                        </button>
                      </div>
                    </div>
                  )}

                  {documentsState.aadhaar.status === 'error' && (
                    <div className="p-3 bg-red-500/[0.05] border border-red-500/20 rounded-xl space-y-1.5">
                      <p className="text-xs font-semibold text-red-600">{documentsState.aadhaar.err || 'Processing Failed'}</p>
                      <div className="flex items-center justify-between mt-1">
                        <label className="text-[10px] text-indigo-500 font-semibold cursor-pointer">
                          Retry Upload
                          <input type="file" className="hidden" accept="image/*,application/pdf" onChange={(e) => handleFileUpload('aadhaar', e.target.files[0])} />
                        </label>
                        <button
                          type="button"
                          onClick={() => handleDeleteDocument('aadhaar')}
                          className="text-[10px] text-red-500 hover:text-red-700 font-semibold flex items-center gap-1 transition-colors"
                        >
                          <Trash2 className="w-2.5 h-2.5" />
                          <span>Delete</span>
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </CardContent>
            </Card>

            {/* SSC Leaving Certificate card */}
            <Card className="overflow-hidden border border-border/80 bg-card hover:border-indigo-500/30 transition-all duration-300 shadow-sm relative group">
              <div className="h-1.5 w-full bg-primary" />
              <CardContent className="p-5 flex flex-col justify-between h-[280px]">
                <div>
                  <div className="flex justify-between items-start mb-3">
                    <span className="text-xs font-semibold text-muted-foreground tracking-wider uppercase">At least one LC</span>
                    <Badge variant={
                      documentsState.ssc_leaving_certificate.status === 'processed' ? 'success' :
                      documentsState.ssc_leaving_certificate.status === 'empty' ? 'secondary' : 'warning'
                    } className="text-[10px] gap-1">
                      {documentsState.ssc_leaving_certificate.status === 'processed' && <Check className="w-3 h-3" />}
                      {documentsState.ssc_leaving_certificate.status === 'processed' ? 'Ready' :
                       documentsState.ssc_leaving_certificate.status === 'empty' ? 'Optional' : 'Processing...'}
                    </Badge>
                  </div>
                  <h3 className="font-bold text-foreground mb-1">SSC (10th) Leaving Certificate</h3>
                  <p className="text-xs text-muted-foreground mb-4">Upload Leaving Certificate to extract 10th seat no & board.</p>
                </div>

                <div className="space-y-3">
                  {documentsState.ssc_leaving_certificate.status === 'empty' && (
                    <label className="border-2 border-dashed border-border group-hover:border-indigo-500/50 hover:bg-indigo-500/[0.02] rounded-xl p-6 flex flex-col items-center justify-center cursor-pointer transition-all duration-200">
                      <Upload className="w-8 h-8 text-muted-foreground mb-2 group-hover:text-indigo-500 transition-colors" />
                      <span className="text-xs font-semibold text-foreground">Select File</span>
                      <span className="text-[10px] text-muted-foreground mt-0.5">JPEG or PDF up to 5MB</span>
                      <input type="file" className="hidden" accept="image/*,application/pdf" onChange={(e) => handleFileUpload('ssc_leaving_certificate', e.target.files[0])} />
                    </label>
                  )}

                  {documentsState.ssc_leaving_certificate.status === 'uploading' && (
                    <div className="h-24 flex flex-col items-center justify-center gap-2">
                      <Loader2 className="w-8 h-8 text-indigo-500 animate-spin" />
                      <span className="text-xs text-muted-foreground">Uploading file...</span>
                    </div>
                  )}

                  {documentsState.ssc_leaving_certificate.status === 'processing' && (
                    <div className="h-24 flex flex-col items-center justify-center gap-2">
                      <Sparkles className="w-8 h-8 text-purple-500 animate-pulse" />
                      <span className="text-xs text-purple-600 dark:text-purple-400 font-medium">Extracting OCR text...</span>
                    </div>
                  )}

                  {documentsState.ssc_leaving_certificate.status === 'processed' && (
                    <div className="p-3 bg-emerald-500/[0.05] border border-emerald-500/20 rounded-xl space-y-2">
                      <div className="flex items-center gap-2 text-xs font-semibold text-emerald-700 dark:text-emerald-300">
                        <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                        <span>OCR Successfully Parsed</span>
                      </div>
                      <div className="text-[10px] text-muted-foreground space-y-0.5">
                        <p className="truncate">School: {getPreviewVal(documentsState.ssc_leaving_certificate.preview, 'lastSchoolAttended', 'school_name')}</p>
                        <p>Board: {getPreviewVal(documentsState.ssc_leaving_certificate.preview, 'boardName', 'board')}</p>
                        <p>Seat No: {getPreviewVal(documentsState.ssc_leaving_certificate.preview, 'seatNumber', 'seat_no')}</p>
                      </div>
                      <div className="flex items-center justify-between mt-2 pt-1.5 border-t border-emerald-500/10">
                        <label className="text-[10px] text-indigo-500 hover:text-indigo-600 font-semibold cursor-pointer flex items-center gap-1">
                          <RefreshCw className="w-2.5 h-2.5" />
                          <span>Change Document</span>
                          <input type="file" className="hidden" accept="image/*,application/pdf" onChange={(e) => handleFileUpload('ssc_leaving_certificate', e.target.files[0])} />
                        </label>
                        <button
                          type="button"
                          onClick={() => handleDeleteDocument('ssc_leaving_certificate')}
                          className="text-[10px] text-red-500 hover:text-red-700 font-semibold flex items-center gap-1 transition-colors"
                        >
                          <Trash2 className="w-2.5 h-2.5" />
                          <span>Delete</span>
                        </button>
                      </div>
                    </div>
                  )}

                  {documentsState.ssc_leaving_certificate.status === 'error' && (
                    <div className="p-3 bg-red-500/[0.05] border border-red-500/20 rounded-xl space-y-1.5">
                      <p className="text-xs font-semibold text-red-600">{documentsState.ssc_leaving_certificate.err || 'Processing Failed'}</p>
                      <div className="flex items-center justify-between mt-1">
                        <label className="text-[10px] text-indigo-500 font-semibold cursor-pointer">
                          Retry Upload
                          <input type="file" className="hidden" accept="image/*,application/pdf" onChange={(e) => handleFileUpload('ssc_leaving_certificate', e.target.files[0])} />
                        </label>
                        <button
                          type="button"
                          onClick={() => handleDeleteDocument('ssc_leaving_certificate')}
                          className="text-[10px] text-red-500 hover:text-red-700 font-semibold flex items-center gap-1 transition-colors"
                        >
                          <Trash2 className="w-2.5 h-2.5" />
                          <span>Delete</span>
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </CardContent>
            </Card>

            {/* HSC Leaving Certificate card */}
            <Card className="overflow-hidden border border-border/80 bg-card hover:border-indigo-500/30 transition-all duration-300 shadow-sm relative group">
              <div className="h-1.5 w-full bg-primary" />
              <CardContent className="p-5 flex flex-col justify-between h-[280px]">
                <div>
                  <div className="flex justify-between items-start mb-3">
                    <span className="text-xs font-semibold text-muted-foreground tracking-wider uppercase">At least one LC</span>
                    <Badge variant={
                      documentsState.hsc_leaving_certificate.status === 'processed' ? 'success' :
                      documentsState.hsc_leaving_certificate.status === 'empty' ? 'secondary' : 'warning'
                    } className="text-[10px] gap-1">
                      {documentsState.hsc_leaving_certificate.status === 'processed' && <Check className="w-3 h-3" />}
                      {documentsState.hsc_leaving_certificate.status === 'processed' ? 'Ready' :
                       documentsState.hsc_leaving_certificate.status === 'empty' ? 'Optional' : 'Processing...'}
                    </Badge>
                  </div>
                  <h3 className="font-bold text-foreground mb-1">HSC (12th) Leaving Certificate</h3>
                  <p className="text-xs text-muted-foreground mb-4">Upload Leaving Certificate to extract 12th stream & seat no.</p>
                </div>

                <div className="space-y-3">
                  {documentsState.hsc_leaving_certificate.status === 'empty' && (
                    <label className="border-2 border-dashed border-border group-hover:border-indigo-500/50 hover:bg-indigo-500/[0.02] rounded-xl p-6 flex flex-col items-center justify-center cursor-pointer transition-all duration-200">
                      <Upload className="w-8 h-8 text-muted-foreground mb-2 group-hover:text-indigo-500 transition-colors" />
                      <span className="text-xs font-semibold text-foreground">Select File</span>
                      <span className="text-[10px] text-muted-foreground mt-0.5">JPEG or PDF up to 5MB</span>
                      <input type="file" className="hidden" accept="image/*,application/pdf" onChange={(e) => handleFileUpload('hsc_leaving_certificate', e.target.files[0])} />
                    </label>
                  )}

                  {documentsState.hsc_leaving_certificate.status === 'uploading' && (
                    <div className="h-24 flex flex-col items-center justify-center gap-2">
                      <Loader2 className="w-8 h-8 text-indigo-500 animate-spin" />
                      <span className="text-xs text-muted-foreground">Uploading file...</span>
                    </div>
                  )}

                  {documentsState.hsc_leaving_certificate.status === 'processing' && (
                    <div className="h-24 flex flex-col items-center justify-center gap-2">
                      <Sparkles className="w-8 h-8 text-purple-500 animate-pulse" />
                      <span className="text-xs text-purple-600 dark:text-purple-400 font-medium">Extracting OCR text...</span>
                    </div>
                  )}

                  {documentsState.hsc_leaving_certificate.status === 'processed' && (
                    <div className="p-3 bg-emerald-500/[0.05] border border-emerald-500/20 rounded-xl space-y-2">
                      <div className="flex items-center gap-2 text-xs font-semibold text-emerald-700 dark:text-emerald-300">
                        <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                        <span>OCR Successfully Parsed</span>
                      </div>
                      <div className="text-[10px] text-muted-foreground space-y-0.5">
                        <p className="truncate">College: {getPreviewVal(documentsState.hsc_leaving_certificate.preview, 'lastSchoolAttended', 'college_name')}</p>
                        <p>Stream: {getPreviewVal(documentsState.hsc_leaving_certificate.preview, 'stream')}</p>
                        <p>Seat No: {getPreviewVal(documentsState.hsc_leaving_certificate.preview, 'seatNumber', 'seat_no')}</p>
                      </div>
                      <div className="flex items-center justify-between mt-2 pt-1.5 border-t border-emerald-500/10">
                        <label className="text-[10px] text-indigo-500 hover:text-indigo-600 font-semibold cursor-pointer flex items-center gap-1">
                          <RefreshCw className="w-2.5 h-2.5" />
                          <span>Change Document</span>
                          <input type="file" className="hidden" accept="image/*,application/pdf" onChange={(e) => handleFileUpload('hsc_leaving_certificate', e.target.files[0])} />
                        </label>
                        <button
                          type="button"
                          onClick={() => handleDeleteDocument('hsc_leaving_certificate')}
                          className="text-[10px] text-red-500 hover:text-red-700 font-semibold flex items-center gap-1 transition-colors"
                        >
                          <Trash2 className="w-2.5 h-2.5" />
                          <span>Delete</span>
                        </button>
                      </div>
                    </div>
                  )}

                  {documentsState.hsc_leaving_certificate.status === 'error' && (
                    <div className="p-3 bg-red-500/[0.05] border border-red-500/20 rounded-xl space-y-1.5">
                      <p className="text-xs font-semibold text-red-600">{documentsState.hsc_leaving_certificate.err || 'Processing Failed'}</p>
                      <div className="flex items-center justify-between mt-1">
                        <label className="text-[10px] text-indigo-500 font-semibold cursor-pointer">
                          Retry Upload
                          <input type="file" className="hidden" accept="image/*,application/pdf" onChange={(e) => handleFileUpload('hsc_leaving_certificate', e.target.files[0])} />
                        </label>
                        <button
                          type="button"
                          onClick={() => handleDeleteDocument('hsc_leaving_certificate')}
                          className="text-[10px] text-red-500 hover:text-red-700 font-semibold flex items-center gap-1 transition-colors"
                        >
                          <Trash2 className="w-2.5 h-2.5" />
                          <span>Delete</span>
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </CardContent>
            </Card>

          </div>

          <div className="grid gap-6 md:grid-cols-2">
            {/* SSC Result card */}
            <Card className="overflow-hidden border border-border/80 bg-card hover:border-indigo-500/30 transition-all duration-300 shadow-sm relative group">
              <div className="h-1.5 w-full bg-primary" />
              <CardContent className="p-5 flex flex-col justify-between h-[280px]">
                <div>
                  <div className="flex justify-between items-start mb-3">
                    <span className="text-xs font-semibold text-muted-foreground tracking-wider uppercase">Mandatory</span>
                    <Badge variant={
                      documentsState.ssc_marksheet.status === 'processed' ? 'success' :
                      documentsState.ssc_marksheet.status === 'empty' ? 'secondary' : 'warning'
                    } className="text-[10px] gap-1">
                      {documentsState.ssc_marksheet.status === 'processed' && <Check className="w-3 h-3" />}
                      {documentsState.ssc_marksheet.status === 'processed' ? 'Ready' :
                       documentsState.ssc_marksheet.status === 'empty' ? 'Missing' : 'Processing...'}
                    </Badge>
                  </div>
                  <h3 className="font-bold text-foreground mb-1">SSC (10th) Result</h3>
                  <p className="text-xs text-muted-foreground mb-4">Upload 10th Result to extract marks, passing year & seat no.</p>
                </div>

                <div className="space-y-3">
                  {documentsState.ssc_marksheet.status === 'empty' && (
                    <label className="border-2 border-dashed border-border group-hover:border-indigo-500/50 hover:bg-indigo-500/[0.02] rounded-xl p-6 flex flex-col items-center justify-center cursor-pointer transition-all duration-200">
                      <Upload className="w-8 h-8 text-muted-foreground mb-2 group-hover:text-indigo-500 transition-colors" />
                      <span className="text-xs font-semibold text-foreground">Select File</span>
                      <span className="text-[10px] text-muted-foreground mt-0.5">JPEG or PDF up to 5MB</span>
                      <input type="file" className="hidden" accept="image/*,application/pdf" onChange={(e) => handleFileUpload('ssc_marksheet', e.target.files[0])} />
                    </label>
                  )}

                  {documentsState.ssc_marksheet.status === 'uploading' && (
                    <div className="h-24 flex flex-col items-center justify-center gap-2">
                      <Loader2 className="w-8 h-8 text-indigo-500 animate-spin" />
                      <span className="text-xs text-muted-foreground">Uploading file...</span>
                    </div>
                  )}

                  {documentsState.ssc_marksheet.status === 'processing' && (
                    <div className="h-24 flex flex-col items-center justify-center gap-2">
                      <Sparkles className="w-8 h-8 text-purple-500 animate-pulse" />
                      <span className="text-xs text-purple-600 dark:text-purple-400 font-medium">Extracting OCR text...</span>
                    </div>
                  )}

                  {documentsState.ssc_marksheet.status === 'processed' && (
                    <div className="p-3 bg-emerald-500/[0.05] border border-emerald-500/20 rounded-xl space-y-2">
                      <div className="flex items-center gap-2 text-xs font-semibold text-emerald-700 dark:text-emerald-300">
                        <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                        <span>OCR Successfully Parsed</span>
                      </div>
                      <div className="text-[10px] text-muted-foreground space-y-0.5">
                        <p>Marks: {getPreviewVal(documentsState.ssc_marksheet.preview, 'percentage')}</p>
                        <p>Year: {getPreviewVal(documentsState.ssc_marksheet.preview, 'examYear', 'exam_year')}</p>
                        <p>Seat No: {getPreviewVal(documentsState.ssc_marksheet.preview, 'seatNumber', 'seat_no')}</p>
                      </div>
                      <div className="flex items-center justify-between mt-2 pt-1.5 border-t border-emerald-500/10">
                        <label className="text-[10px] text-indigo-500 hover:text-indigo-600 font-semibold cursor-pointer flex items-center gap-1">
                          <RefreshCw className="w-2.5 h-2.5" />
                          <span>Change Document</span>
                          <input type="file" className="hidden" accept="image/*,application/pdf" onChange={(e) => handleFileUpload('ssc_marksheet', e.target.files[0])} />
                        </label>
                        <button
                          type="button"
                          onClick={() => handleDeleteDocument('ssc_marksheet')}
                          className="text-[10px] text-red-500 hover:text-red-700 font-semibold flex items-center gap-1 transition-colors"
                        >
                          <Trash2 className="w-2.5 h-2.5" />
                          <span>Delete</span>
                        </button>
                      </div>
                    </div>
                  )}

                  {documentsState.ssc_marksheet.status === 'error' && (
                    <div className="p-3 bg-red-500/[0.05] border border-red-500/20 rounded-xl space-y-1.5">
                      <p className="text-xs font-semibold text-red-600">{documentsState.ssc_marksheet.err || 'Processing Failed'}</p>
                      <div className="flex items-center justify-between mt-1">
                        <label className="text-[10px] text-indigo-500 font-semibold cursor-pointer">
                          Retry Upload
                          <input type="file" className="hidden" accept="image/*,application/pdf" onChange={(e) => handleFileUpload('ssc_marksheet', e.target.files[0])} />
                        </label>
                        <button
                          type="button"
                          onClick={() => handleDeleteDocument('ssc_marksheet')}
                          className="text-[10px] text-red-500 hover:text-red-700 font-semibold flex items-center gap-1 transition-colors"
                        >
                          <Trash2 className="w-2.5 h-2.5" />
                          <span>Delete</span>
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </CardContent>
            </Card>

            {/* HSC Result card */}
            <Card className="overflow-hidden border border-border/80 bg-card hover:border-indigo-500/30 transition-all duration-300 shadow-sm relative group">
              <div className="h-1.5 w-full bg-primary" />
              <CardContent className="p-5 flex flex-col justify-between h-[280px]">
                <div>
                  <div className="flex justify-between items-start mb-3">
                    <span className="text-xs font-semibold text-muted-foreground tracking-wider uppercase">Mandatory</span>
                    <Badge variant={
                      documentsState.hsc_marksheet.status === 'processed' ? 'success' :
                      documentsState.hsc_marksheet.status === 'empty' ? 'secondary' : 'warning'
                    } className="text-[10px] gap-1">
                      {documentsState.hsc_marksheet.status === 'processed' && <Check className="w-3 h-3" />}
                      {documentsState.hsc_marksheet.status === 'processed' ? 'Ready' :
                       documentsState.hsc_marksheet.status === 'empty' ? 'Missing' : 'Processing...'}
                    </Badge>
                  </div>
                  <h3 className="font-bold text-foreground mb-1">HSC (12th) Result</h3>
                  <p className="text-xs text-muted-foreground mb-4">Upload 12th Result to extract stream, marks & seat no.</p>
                </div>

                <div className="space-y-3">
                  {documentsState.hsc_marksheet.status === 'empty' && (
                    <label className="border-2 border-dashed border-border group-hover:border-indigo-500/50 hover:bg-indigo-500/[0.02] rounded-xl p-6 flex flex-col items-center justify-center cursor-pointer transition-all duration-200">
                      <Upload className="w-8 h-8 text-muted-foreground mb-2 group-hover:text-indigo-500 transition-colors" />
                      <span className="text-xs font-semibold text-foreground">Select File</span>
                      <span className="text-[10px] text-muted-foreground mt-0.5">JPEG or PDF up to 5MB</span>
                      <input type="file" className="hidden" accept="image/*,application/pdf" onChange={(e) => handleFileUpload('hsc_marksheet', e.target.files[0])} />
                    </label>
                  )}

                  {documentsState.hsc_marksheet.status === 'uploading' && (
                    <div className="h-24 flex flex-col items-center justify-center gap-2">
                      <Loader2 className="w-8 h-8 text-indigo-500 animate-spin" />
                      <span className="text-xs text-muted-foreground">Uploading file...</span>
                    </div>
                  )}

                  {documentsState.hsc_marksheet.status === 'processing' && (
                    <div className="h-24 flex flex-col items-center justify-center gap-2">
                      <Sparkles className="w-8 h-8 text-purple-500 animate-pulse" />
                      <span className="text-xs text-purple-600 dark:text-purple-400 font-medium">Extracting OCR text...</span>
                    </div>
                  )}

                  {documentsState.hsc_marksheet.status === 'processed' && (
                    <div className="p-3 bg-emerald-500/[0.05] border border-emerald-500/20 rounded-xl space-y-2">
                      <div className="flex items-center gap-2 text-xs font-semibold text-emerald-700 dark:text-emerald-300">
                        <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                        <span>OCR Successfully Parsed</span>
                      </div>
                      <div className="text-[10px] text-muted-foreground space-y-0.5">
                        <p>Stream: {getPreviewVal(documentsState.hsc_marksheet.preview, 'stream')}</p>
                        <p>Marks: {getPreviewVal(documentsState.hsc_marksheet.preview, 'percentage')}</p>
                        <p>Seat No: {getPreviewVal(documentsState.hsc_marksheet.preview, 'seatNumber', 'seat_no')}</p>
                      </div>
                      <div className="flex items-center justify-between mt-2 pt-1.5 border-t border-emerald-500/10">
                        <label className="text-[10px] text-indigo-500 hover:text-indigo-600 font-semibold cursor-pointer flex items-center gap-1">
                          <RefreshCw className="w-2.5 h-2.5" />
                          <span>Change Document</span>
                          <input type="file" className="hidden" accept="image/*,application/pdf" onChange={(e) => handleFileUpload('hsc_marksheet', e.target.files[0])} />
                        </label>
                        <button
                          type="button"
                          onClick={() => handleDeleteDocument('hsc_marksheet')}
                          className="text-[10px] text-red-500 hover:text-red-700 font-semibold flex items-center gap-1 transition-colors"
                        >
                          <Trash2 className="w-2.5 h-2.5" />
                          <span>Delete</span>
                        </button>
                      </div>
                    </div>
                  )}

                  {documentsState.hsc_marksheet.status === 'error' && (
                    <div className="p-3 bg-red-500/[0.05] border border-red-500/20 rounded-xl space-y-1.5">
                      <p className="text-xs font-semibold text-red-600">{documentsState.hsc_marksheet.err || 'Processing Failed'}</p>
                      <div className="flex items-center justify-between mt-1">
                        <label className="text-[10px] text-indigo-500 font-semibold cursor-pointer">
                          Retry Upload
                          <input type="file" className="hidden" accept="image/*,application/pdf" onChange={(e) => handleFileUpload('hsc_marksheet', e.target.files[0])} />
                        </label>
                        <button
                          type="button"
                          onClick={() => handleDeleteDocument('hsc_marksheet')}
                          className="text-[10px] text-red-500 hover:text-red-700 font-semibold flex items-center gap-1 transition-colors"
                        >
                          <Trash2 className="w-2.5 h-2.5" />
                          <span>Delete</span>
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Guidelines & Actions */}
          <div className="flex flex-col md:flex-row gap-6 items-start md:items-center justify-between p-5 bg-card border border-border rounded-2xl">
            <div className="flex gap-3">
              <Lightbulb className="w-5 h-5 text-amber-500 flex-shrink-0 mt-0.5" />
              <div className="space-y-0.5">
                <h4 className="text-sm font-semibold text-foreground">Why Leaving Certificates?</h4>
                <p className="text-xs text-muted-foreground leading-relaxed max-w-2xl">
                  We use SSC and HSC Leaving Certificates to extract your authentic school/college names, passing years, roll numbers, stream, caste/category and nationality directly.
                </p>
              </div>
            </div>
            
            <Button
              size="lg"
              disabled={!uploadReady}
              onClick={handleAutoFill}
              className="gap-2 px-6 h-12 bg-primary text-primary-foreground shadow-md shadow-primary/20 hover:opacity-90 font-semibold text-sm transition-all"
            >
              <span>Auto-Fill My Application</span>
              <ArrowRight className="w-4 h-4" />
            </Button>
          </div>
        </div>
      )}

      {/* STEP 2: Review & Edit Auto-Filled Form with Side Chat */}
      {currentStep === 2 && (
        <div className="relative">
          <div className="grid gap-6 lg:grid-cols-12 items-start">
            
            {/* Form Column (8/12 space or full if chat closed) */}
            <div className={`${chatOpen ? 'lg:col-span-8' : 'lg:col-span-12'} space-y-6 transition-all duration-300`}>
              
              {/* Review summary cards */}
              <div className="flex flex-wrap items-center justify-between gap-4 p-4 bg-emerald-500/[0.04] border border-emerald-500/25 rounded-2xl">
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-lg bg-emerald-500 flex items-center justify-center">
                    <CheckCircle2 className="w-4 h-4 text-white" />
                  </div>
                  <div>
                    <h4 className="text-sm font-bold text-foreground">Form Auto-Filled successfully!</h4>
                    <p className="text-xs text-muted-foreground">Successfully extracted {autoFilledFields.length} fields from your documents.</p>
                  </div>
                </div>

                <div className="flex gap-2">
                  {!chatOpen && (
                    <Button variant="outline" size="sm" className="gap-1.5 text-xs h-9" onClick={() => setChatOpen(true)}>
                      <Bot className="w-4 h-4" />
                      <span>Ask AI Copilot</span>
                    </Button>
                  )}
                </div>
              </div>

              {/* Comprehensive Structured Form */}
              <form onSubmit={handleSaveAndSubmit} className="space-y-6">
                {FORM_SECTIONS.map((section, sIdx) => (
                  <Card key={sIdx} className="border border-border/70 shadow-sm overflow-hidden bg-card">
                    <div className="px-5 py-3.5 border-b border-border bg-accent/50">
                      <h3 className="text-sm font-bold text-foreground tracking-tight">{section.title}</h3>
                    </div>
                    <CardContent className="p-5 grid gap-5 md:grid-cols-2">
                      {section.fields.map((field) => {
                        const Icon = field.icon
                        const val = formData[field.key] || ''
                        const source = fieldSources[field.key]
                        const isMissing = field.required && !val.toString().trim()
                        
                        return (
                          <div key={field.key} className={`space-y-1.5 ${field.type === 'textarea' ? 'md:col-span-2' : ''}`}>
                            <div className="flex items-center justify-between">
                              <label className="text-xs font-semibold text-foreground flex items-center gap-1.5">
                                <Icon className="w-3.5 h-3.5 text-muted-foreground" />
                                <span>{field.label}</span>
                                {field.required && <span className="text-red-500">*</span>}
                              </label>

                              {/* Source Badge */}
                              {source === 'aadhaar' && <Badge variant="success" className="text-[9px] px-1.5 py-0">From Aadhaar</Badge>}
                              {source === 'ssc_lc' && <Badge variant="success" className="text-[9px] px-1.5 py-0 bg-blue-500/10 text-blue-700 dark:text-blue-300">From SSC LC</Badge>}
                              {source === 'ssc_result' && <Badge variant="success" className="text-[9px] px-1.5 py-0 bg-cyan-500/10 text-cyan-700 dark:text-cyan-300">From SSC Result</Badge>}
                              {source === 'hsc_lc' && <Badge variant="success" className="text-[9px] px-1.5 py-0 bg-purple-500/10 text-purple-700 dark:text-purple-300">From HSC LC</Badge>}
                              {source === 'hsc_result' && <Badge variant="success" className="text-[9px] px-1.5 py-0 bg-pink-500/10 text-pink-700 dark:text-pink-300">From HSC Result</Badge>}
                              {source === 'manual' && <Badge variant="secondary" className="text-[9px] px-1.5 py-0 text-muted-foreground">Manual Entry</Badge>}
                              {source === 'chat' && <Badge variant="warning" className="text-[9px] px-1.5 py-0">Via AI Assistant</Badge>}
                              {isMissing && <Badge variant="destructive" className="text-[9px] px-1.5 py-0 bg-amber-500/10 text-amber-700 dark:text-amber-300 border border-amber-500/20 animate-pulse">Required</Badge>}
                            </div>

                            <div className="relative">
                              {field.type === 'textarea' ? (
                                <textarea
                                  id={`field-${field.key}`}
                                  value={val}
                                  onChange={(e) => handleFormChange(field.key, e.target.value)}
                                  placeholder={field.placeholder}
                                  className={`w-full p-2.5 rounded-lg border bg-background text-sm focus:outline-none focus:ring-2 focus:ring-ring/30 min-h-[80px] transition-all ${
                                    isMissing ? 'border-amber-500/70 shadow-sm shadow-amber-500/10' : 'border-input'
                                  }`}
                                />
                              ) : field.type === 'select' ? (
                                <select
                                  id={`field-${field.key}`}
                                  value={val}
                                  onChange={(e) => handleFormChange(field.key, e.target.value)}
                                  className={`w-full p-2.5 rounded-lg border bg-background text-sm focus:outline-none focus:ring-2 focus:ring-ring/30 appearance-none transition-all ${
                                    isMissing ? 'border-amber-500/70 shadow-sm shadow-amber-500/10' : 'border-input'
                                  }`}
                                >
                                  <option value="">{field.placeholder}</option>
                                  {field.options.map(opt => (
                                    <option key={opt} value={opt}>{opt}</option>
                                  ))}
                                </select>
                              ) : (
                                <input
                                  id={`field-${field.key}`}
                                  type={field.type}
                                  value={val}
                                  onChange={(e) => handleFormChange(field.key, e.target.value)}
                                  placeholder={field.placeholder}
                                  className={`w-full p-2.5 rounded-lg border bg-background text-sm focus:outline-none focus:ring-2 focus:ring-ring/30 transition-all ${
                                    isMissing ? 'border-amber-500/70 shadow-sm shadow-amber-500/10' : 'border-input'
                                  } ${field.forceManual ? 'ring-2 ring-indigo-500/20' : ''}`}
                                />
                              )}
                              
                              {field.forceManual && (
                                <span className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[9px] font-bold text-indigo-600 dark:text-indigo-400 bg-indigo-500/10 px-2 py-0.5 rounded uppercase tracking-wider">Type Manually</span>
                              )}
                            </div>
                            
                            {field.forceManual && (
                              <p className="text-[10px] text-muted-foreground flex items-center gap-1">
                                <AlertCircle className="w-3 h-3 text-indigo-500" />
                                Phone numbers are never auto-filled for security. Please type manually.
                              </p>
                            )}
                          </div>
                        )
                      })}
                    </CardContent>
                  </Card>
                ))}

                {/* Submit / Save action panel */}
                <div className="flex gap-4 items-center justify-end p-5 bg-card border border-border rounded-2xl">
                  <Button type="button" variant="outline" onClick={() => setCurrentStep(1)} className="h-11 px-5">
                    Cancel
                  </Button>
                  <Button type="submit" className="gap-2 h-11 px-6 bg-primary text-primary-foreground font-semibold shadow-md shadow-primary/20">
                    <span>Validate & Submit Draft</span>
                    <ArrowRight className="w-4 h-4" />
                  </Button>
                </div>
              </form>

            </div>

            {/* AI Assistant Sidebar (Collapsible) */}
            {chatOpen && (
              <div className="lg:col-span-4 flex flex-col h-[650px] sticky top-6 border border-border bg-card rounded-2xl overflow-hidden shadow-lg transition-all duration-300">
                {/* Chat header */}
                <div className="flex-shrink-0 px-4 py-3 border-b border-border bg-accent/50 flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <div className="w-7 h-7 rounded-lg bg-indigo-500 flex items-center justify-center shadow-md shadow-indigo-500/15">
                      <Bot className="w-4 h-4 text-white" />
                    </div>
                    <div>
                      <h4 className="text-xs font-bold text-foreground">AI Copilot Sidebar</h4>
                      <p className="text-[9px] text-muted-foreground">Interactive assistance</p>
                    </div>
                  </div>
                  <Button variant="ghost" size="icon" className="h-7 w-7 text-muted-foreground rounded-full" onClick={() => setChatOpen(false)}>
                    <X className="w-4 h-4" />
                  </Button>
                </div>

                {/* Chat Message thread */}
                <div ref={chatRef} className="flex-1 overflow-y-auto p-4 space-y-3 scrollbar-thin">
                  {messages.map((msg, i) => (
                    <div key={i} className={`flex gap-2.5 items-start ${msg.role === 'user' ? 'flex-row-reverse' : ''}`}>
                      <div className={`w-6 h-6 rounded-lg flex items-center justify-center flex-shrink-0 text-white ${
                        msg.role === 'user' ? 'bg-indigo-500' : 'bg-emerald-500'
                      }`}>
                        {msg.role === 'user' ? <User className="w-3 h-3" /> : <Bot className="w-3 h-3" />}
                      </div>
                      <div className={`max-w-[80%] p-2.5 rounded-xl text-xs leading-relaxed ${
                        msg.role === 'user'
                          ? 'bg-primary text-primary-foreground rounded-tr-none'
                          : msg.type === 'success'
                            ? 'bg-emerald-50 dark:bg-emerald-500/10 text-emerald-800 dark:text-emerald-300 border border-emerald-200/50 dark:border-emerald-800/50 rounded-tl-none'
                            : 'bg-accent text-foreground rounded-tl-none border border-border/40'
                      }`}>
                        <MarkdownRenderer content={msg.content} />
                      </div>
                    </div>
                  ))}
                  
                  {chatSending && (
                    <div className="flex gap-2.5 items-start">
                      <div className="w-6 h-6 rounded-lg bg-emerald-500 flex items-center justify-center text-white">
                        <Bot className="w-3 h-3" />
                      </div>
                      <div className="bg-accent p-2.5 rounded-xl rounded-tl-none border border-border/40 flex gap-1">
                        <span className="w-1 h-1 rounded-full bg-primary animate-bounce" style={{ animationDelay: '0ms' }} />
                        <span className="w-1 h-1 rounded-full bg-primary animate-bounce" style={{ animationDelay: '150ms' }} />
                        <span className="w-1 h-1 rounded-full bg-primary animate-bounce" style={{ animationDelay: '300ms' }} />
                      </div>
                    </div>
                  )}
                </div>

                {/* Suggested prompts in chat helper */}
                {stillMissingFields.length > 0 && (
                  <div className="px-4 py-2 bg-amber-500/[0.04] border-t border-b border-border/50">
                    <p className="text-[10px] font-semibold text-amber-800 dark:text-amber-400 mb-1 flex items-center gap-1">
                      <ShieldAlert className="w-3 h-3" /> Missing Fields Checklist:
                    </p>
                    <div className="flex flex-wrap gap-1">
                      {stillMissingFields.slice(0, 3).map(f => {
                        const matched = FORM_SECTIONS.flatMap(s => s.fields).find(fi => fi.key === f)
                        return matched ? (
                          <Badge key={f} variant="outline" className="text-[9px] border-amber-500/30 text-amber-800 dark:text-amber-300 py-0">
                            {matched.label}
                          </Badge>
                        ) : null
                      })}
                      {stillMissingFields.length > 3 && (
                        <span className="text-[8px] text-muted-foreground self-center">+{stillMissingFields.length - 3} more</span>
                      )}
                    </div>
                  </div>
                )}

                {/* Input panel */}
                <div className="p-3 border-t border-border bg-background flex gap-2">
                  <input
                    value={chatInput}
                    onChange={(e) => setChatInput(e.target.value)}
                    onKeyDown={(e) => e.key === 'Enter' && handleSendChat()}
                    placeholder="e.g. My dad's name is Manoj..."
                    className="flex-1 h-9 px-3 rounded-lg border border-input bg-background text-xs focus:outline-none focus:ring-2 focus:ring-ring/30"
                  />
                  <Button size="icon" className="h-9 w-9" onClick={handleSendChat} disabled={!chatInput.trim() || chatSending}>
                    <Send className="w-3.5 h-3.5" />
                  </Button>
                </div>
              </div>
            )}

          </div>
        </div>
      )}

      {/* STEP 3: Complete Success Summary view */}
      {currentStep === 3 && (
        <Card className="max-w-xl mx-auto border border-border shadow-md overflow-hidden bg-card">
          <div className="h-2 w-full bg-primary" />
          <CardContent className="p-8 text-center space-y-6">
            <div className="mx-auto w-16 h-16 rounded-full bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-500 mb-2">
              <CheckCircle2 className="w-8 h-8 animate-bounce" />
            </div>

            <div className="space-y-1">
              <h2 className="text-xl font-bold text-foreground">Application Submitted Successfully!</h2>
              <p className="text-sm text-muted-foreground">Your academic details have been synchronized and auto-filled from documents.</p>
            </div>

            <div className="p-4 bg-accent/50 rounded-xl text-left text-xs space-y-2 border border-border/50">
              <h4 className="font-bold text-foreground mb-1.5 flex items-center gap-1.5">
                <FileText className="w-4 h-4 text-indigo-500" />
                Submitted Application Summary:
              </h4>
              <p><span className="text-muted-foreground">Full Name:</span> <span className="font-semibold text-foreground">{formData.full_name}</span></p>
              <p><span className="text-muted-foreground">Mobile:</span> <span className="font-semibold text-foreground">{formData.phone}</span></p>
              <p><span className="text-muted-foreground">Date of Birth:</span> <span className="font-semibold text-foreground">{formData.date_of_birth}</span></p>
              <p><span className="text-muted-foreground">Preferred Program:</span> <span className="font-semibold text-foreground">{formData.program_choice}</span></p>
              <p className="truncate"><span className="text-muted-foreground">Previous School/College:</span> <span className="font-semibold text-foreground">{formData.previous_institution}</span></p>
              <p><span className="text-muted-foreground">12th Stream:</span> <span className="font-semibold text-foreground">{formData.stream}</span></p>
            </div>

            <div className="flex gap-4 justify-center">
              <Button variant="outline" onClick={() => router.push('/dashboard')} className="h-10">
                Go to Dashboard
              </Button>
              <Button onClick={() => setCurrentStep(2)} className="h-10 bg-primary text-primary-foreground font-semibold">
                Review Form Again
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

    </div>
  )
}

export default withStudentRoute(AdmissionPage)
