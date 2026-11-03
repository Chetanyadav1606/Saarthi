'use client'
import { withStudentRoute } from '@/lib/protected-route'

import { useCallback, useEffect, useState, useRef } from 'react'
import { useRouter } from 'next/navigation'
import AppShell from '@/components/AppShell'
import { useAuth } from '@/lib/auth'
import { admission as admissionApi } from '@/lib/api'
import { useSessionChat } from '@/lib/session-chat'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { motion, AnimatePresence } from 'framer-motion'
import { useToast } from '@/components/ui/Toast'
import { MarkdownRenderer } from '@/components/MarkdownRenderer'
import {
  Send, Loader2, Sparkles, CheckCircle2, Bot, User,
  FileText, GraduationCap, Building2, Calendar, Phone,
  Mail, MapPin, Globe, Users, ShieldCheck, Zap
} from 'lucide-react'

const FIELD_ORDER = [
  { key: 'full_name', label: 'Full Legal Name', icon: User, example: 'e.g. Chavan Rahul Ramesh', question: "First up — **what is your full name** as printed on your SSC marksheet?", placeholder: 'e.g. Chavan Rahul Ramesh' },
  { key: 'email', label: 'Email Address', icon: Mail, example: 'e.g. rahul@example.com', question: "What is your official email address?", placeholder: 'e.g. rahul@example.com' },
  { key: 'phone', label: 'Mobile Number', icon: Phone, example: 'e.g. +91 9876543210', question: 'Please share your 10-digit mobile number.', placeholder: 'e.g. +91 9876543210' },
  { key: 'date_of_birth', label: 'Date of Birth', icon: Calendar, example: 'e.g. 2006-08-15', question: "What is your date of birth (YYYY-MM-DD)?", placeholder: 'e.g. 2006-08-15' },
  { key: 'program_choice', label: 'Program / Branch', icon: GraduationCap, example: 'e.g. Computer Engineering', question: 'Which engineering branch do you prefer?', placeholder: 'e.g. Computer Engineering' },
  { key: 'previous_institution', label: 'Last College Attended', icon: Building2, example: 'e.g. Fergusson Junior College', question: 'Which junior college or polytechnic did you attend?', placeholder: 'e.g. Fergusson Junior College' },
  { key: 'board_10', label: '10th Board', icon: FileText, example: 'e.g. Maharashtra State Board', question: 'Which board was your 10th standard from?', placeholder: 'e.g. Maharashtra State Board' },
  { key: 'percentage_10', label: '10th Percentage', icon: Sparkles, example: 'e.g. 88.60%', question: 'What was your 10th aggregate percentage?', placeholder: 'e.g. 88.60%' },
  { key: 'board_12', label: '12th / Diploma Board', icon: FileText, example: 'e.g. Maharashtra State Board / MSBTE', question: 'Which board was your 12th or MSBTE Diploma from?', placeholder: 'e.g. Maharashtra State Board' },
  { key: 'percentage_12', label: '12th / Diploma %', icon: Sparkles, example: 'e.g. 85.33%', question: 'What was your 12th aggregate or Diploma final percentage?', placeholder: 'e.g. 85.33%' },
  { key: 'address_line1', label: 'Residential Address', icon: MapPin, example: 'e.g. Flat 402, Shivaji Nagar', question: 'Please enter your residential address as per Domicile certificate.', placeholder: 'e.g. Flat 402, Shivaji Nagar' },
  { key: 'city', label: 'City / District', icon: Building2, example: 'e.g. Pune', question: 'Which city or district do you reside in?', placeholder: 'e.g. Pune' },
  { key: 'state', label: 'State', icon: MapPin, example: 'e.g. Maharashtra', question: 'What is your domicile state?', placeholder: 'e.g. Maharashtra' },
  { key: 'postal_code', label: 'PIN Code', icon: MapPin, example: 'e.g. 411005', question: 'Please enter your 6-digit postal PIN code.', placeholder: 'e.g. 411005' },
  { key: 'country', label: 'Nationality', icon: Globe, example: 'e.g. India', question: 'What is your nationality?', placeholder: 'e.g. India' },
  { key: 'guardian_name', label: 'Parent / Guardian Name', icon: Users, example: 'e.g. Ramesh Chavan', question: "What is your parent or guardian's full name?", placeholder: 'e.g. Ramesh Chavan' },
  { key: 'guardian_phone', label: 'Guardian Contact', icon: Phone, example: 'e.g. +91 9876543211', question: "Please share your parent/guardian's contact number.", placeholder: 'e.g. +91 9876543211' },
]

const SUGGESTED_PROMPTS = [
  { text: 'Rahul Ramesh Chavan, 12th PCM 86%', icon: GraduationCap },
  { text: 'Computer Engineering, Pune Division', icon: Building2 },
  { text: '10th Maharashtra State Board, 89.2%', icon: FileText },
  { text: 'Address: Shivaji Nagar, Pune 411005', icon: MapPin },
]

function StudentDashboard({ initialData = null }) {
  return (
    <AppShell>
      <StudentDashboardContent initialData={initialData} />
    </AppShell>
  )
}

function StudentDashboardContent({ initialData = null }) {
  const { user } = useAuth()
  const router = useRouter()
  const { addToast } = useToast()
  const [application, setApplication] = useState(initialData)
  const [loading, setLoading] = useState(!initialData)
  const [messages, setMessages] = useSessionChat(user?.id, 'dossier', [])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [currentFieldIndex, setCurrentFieldIndex] = useState(0)
  const chatRef = useRef(null)
  const inputRef = useRef(null)

  const loadApplication = useCallback(async () => {
    try {
      const app = await admissionApi.getApplication()
      setApplication(app)
      const missingIdx = FIELD_ORDER.findIndex((f) => !app[f.key] || !app[f.key].toString().trim())
      setCurrentFieldIndex(missingIdx >= 0 ? missingIdx : FIELD_ORDER.length)
      // Keep this session's transcript if one was restored; otherwise greet.
      setMessages((prev) => prev.length ? prev : [
        {
          role: 'assistant',
          content:
            missingIdx >= 0
              ? `Welcome to your CAP Admission Desk. Let's ensure your application records match your statutory certificates.\n\n${FIELD_ORDER[missingIdx].question}`
              : 'All statutory application fields are populated. Review the live dossier on the right and proceed to submission.',
          type: missingIdx >= 0 ? 'prompt' : 'success',
        },
      ])
    } catch {
      setApplication(null)
      setMessages((prev) => prev.length ? prev : [
        {
          role: 'assistant',
          content:
            "Welcome to your CAP Admission Desk. Let's prepare your application dossier.\n\nFirst up — **what is your full name** as printed on your SSC marksheet?",
          type: 'prompt',
        },
      ])
    } finally {
      setLoading(false)
    }
  }, [setMessages])

  useEffect(() => {
    loadApplication() // eslint-disable-line react-hooks/set-state-in-effect
  }, [loadApplication])

  useEffect(() => {
    chatRef.current?.scrollTo({ top: chatRef.current.scrollHeight, behavior: 'smooth' })
  }, [messages])

  const handleSend = async (text) => {
    const query = (text || input).trim()
    if (!query || sending) return

    setInput('')
    setSending(true)
    setMessages((prev) => [...prev, { role: 'user', content: query }])

    try {
      const activeField = FIELD_ORDER[currentFieldIndex]
      const result = await admissionApi.assistantChat(
        query,
        activeField?.question,
        activeField?.key
      )
      const updated = result.application

      if (result.fields_updated?.length) {
        const nextMissingIdx = FIELD_ORDER.findIndex(
          (f) => !updated[f.key] || !updated[f.key].toString().trim()
        )
        setCurrentFieldIndex(nextMissingIdx >= 0 ? nextMissingIdx : FIELD_ORDER.length)

        const updatedFields = result.fields_updated
          .map((k) => FIELD_ORDER.find((f) => f.key === k)?.label || k)
          .join(', ')

        setMessages((prev) => [
          ...prev,
          {
            role: 'assistant',
            content:
              result.answer ||
              result.message ||
              `Recorded: **${updatedFields}** (${result.pipeline_percent}% dossier readiness).${
                nextMissingIdx >= 0
                  ? `\n\nNext: **${FIELD_ORDER[nextMissingIdx].label}** — ${FIELD_ORDER[nextMissingIdx].question}`
                  : '\n\nAll application fields are now complete. Click **Submit Verified Dossier** to proceed.'
              }`,
            type: 'update',
            fields: result.fields_updated,
          },
        ])
      } else {
        setMessages((prev) => [
          ...prev,
          {
            role: 'assistant',
            content:
              result.answer ||
              result.message ||
              'Could not map the input to an application field. Try providing specific details like:\n' +
                FIELD_ORDER.slice(currentFieldIndex, currentFieldIndex + 3)
                  .map((f) => `- "${f.example}"`)
                  .join('\n'),
            type: 'info',
          },
        ])
      }
      setApplication(updated)
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: 'An error occurred while updating the application. Please try again.',
          type: 'error',
        },
      ])
    } finally {
      setSending(false)
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  const handleSubmit = async () => {
    try {
      setSending(true)
      const cleanedData = { ...application }
      delete cleanedData.id
      delete cleanedData.user_id
      delete cleanedData.pipeline_percent
      delete cleanedData.updated_at

      await admissionApi.patchApplication(cleanedData)
      addToast('Application dossier submitted successfully!', 'success')
      router.push('/admission?step=3')
    } catch (err) {
      console.error('Error submitting application:', err)
      addToast('Submission failed: ' + err.message, 'error')
    } finally {
      setSending(false)
    }
  }

  if (loading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-20 w-full rounded-xl" />
        <div className="grid gap-6 lg:grid-cols-2">
          <Skeleton className="h-[560px] rounded-xl" />
          <Skeleton className="h-[560px] rounded-xl" />
        </div>
      </div>
    )
  }

  const isComplete = currentFieldIndex >= FIELD_ORDER.length
  const completedCount = FIELD_ORDER.filter((f) => application?.[f.key]?.toString().trim()).length
  const progressPct = Math.round((completedCount / FIELD_ORDER.length) * 100)
  const activeFieldLabel =
    currentFieldIndex < FIELD_ORDER.length ? FIELD_ORDER[currentFieldIndex].label : null

  return (
    <div className="space-y-6 animate-in fade-in duration-200">
      {/* ── Dossier Header & Scrutiny Readiness ── */}
      <div className="rounded-xl border border-border bg-card p-5 shadow-sm">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-border">
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold uppercase tracking-wider text-primary">
                Candidate Admission Workspace
              </span>
              <Badge variant="outline" className="text-[10px] font-semibold text-emerald-600 dark:text-emerald-400 border-emerald-500/30">
                CAP 2026 Ready
              </Badge>
            </div>
            <h1 className="text-2xl font-display font-extrabold tracking-tight text-foreground mt-1">
              Centralized Admission Application Dossier
            </h1>
            <p className="text-xs text-muted-foreground mt-0.5">
              Verify your personal details, academic scores, and domicile records before submission to Facilitation Centers.
            </p>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            <Button
              variant="outline"
              size="sm"
              onClick={() => router.push('/documents')}
              className="text-xs font-medium"
            >
              <FileText className="w-3.5 h-3.5 mr-1.5 text-primary" />
              Document Scrutiny Hub
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => router.push('/admission')}
              className="text-xs font-medium"
            >
              <ShieldCheck className="w-3.5 h-3.5 mr-1.5 text-emerald-600" />
              Detailed Profile
            </Button>
          </div>
        </div>

        {/* Progress Gauge & Indicators */}
        <div className="pt-4 flex flex-col sm:flex-row sm:items-center gap-5">
          <div className="flex items-center gap-3 shrink-0">
            <div className="relative w-12 h-12 flex-shrink-0">
              <svg className="w-12 h-12 -rotate-90" viewBox="0 0 48 48">
                <circle cx="24" cy="24" r="20" fill="none" stroke="hsl(var(--muted))" strokeWidth="4" />
                <circle
                  cx="24"
                  cy="24"
                  r="20"
                  fill="none"
                  stroke="hsl(var(--primary))"
                  strokeWidth="4"
                  strokeLinecap="round"
                  strokeDasharray={`${2 * Math.PI * 20}`}
                  strokeDashoffset={`${2 * Math.PI * 20 * (1 - progressPct / 100)}`}
                  className="transition-all duration-500"
                />
              </svg>
              <span className="absolute inset-0 flex items-center justify-center text-xs font-bold font-display text-foreground">
                {progressPct}%
              </span>
            </div>
            <div>
              <p className="text-xs font-semibold text-foreground">Dossier Readiness</p>
              <p className="text-[11px] text-muted-foreground">
                {completedCount} of {FIELD_ORDER.length} mandatory fields verified
              </p>
            </div>
          </div>

          <div className="flex-1 min-w-0">
            <div className="flex gap-1">
              {FIELD_ORDER.map((field, i) => {
                const isFilled = application?.[field.key]?.toString().trim()
                const isCurrent = i === currentFieldIndex && !isComplete
                return (
                  <div
                    key={field.key}
                    className={`h-2 flex-1 rounded-sm transition-all duration-200 ${
                      isFilled
                        ? 'bg-emerald-500'
                        : isCurrent
                        ? 'bg-primary/50'
                        : 'bg-muted'
                    }`}
                    title={`${field.label}: ${isFilled ? 'Filled' : 'Pending'}`}
                  />
                )
              })}
            </div>
            <div className="flex items-center justify-between mt-1.5 text-[10px] text-muted-foreground">
              <span>Personal & Identity</span>
              <span>Academic Marks</span>
              <span>Domicile & Location</span>
              <span>Branch Preferences</span>
            </div>
          </div>
        </div>
      </div>

      {/* ── Main Two-Column Workspace ── */}
      <div className="grid gap-6 lg:grid-cols-12 items-start">
        {/* ── Left Column: Fast-Fill Assistant (5 Cols) ── */}
        <div className="lg:col-span-5 flex flex-col h-[580px] rounded-xl border border-border bg-card overflow-hidden shadow-sm">
          {/* Header */}
          <div className="px-4 py-3 border-b border-border bg-muted/20 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <div className="w-7 h-7 rounded-lg bg-primary/10 text-primary flex items-center justify-center">
                <Bot className="w-4 h-4" />
              </div>
              <div>
                <p className="text-xs font-semibold text-foreground">Dossier Assistant</p>
                <p className="text-[10px] text-muted-foreground">Interactive form completion</p>
              </div>
            </div>
            {activeFieldLabel && (
              <Badge variant="outline" className="text-[10px] text-primary border-primary/30 py-0">
                Next: {activeFieldLabel}
              </Badge>
            )}
          </div>

          {/* Chat Messages */}
          <div ref={chatRef} className="flex-1 overflow-y-auto p-4 space-y-3 scrollbar-thin">
            <AnimatePresence>
              {messages.map((msg, i) => (
                <div
                  key={i}
                  className={`flex items-start gap-2.5 ${msg.role === 'user' ? 'flex-row-reverse' : ''}`}
                >
                  <div
                    className={`w-7 h-7 rounded-lg flex items-center justify-center shrink-0 text-xs font-semibold ${
                      msg.role === 'user'
                        ? 'bg-primary text-primary-foreground'
                        : 'bg-muted text-foreground border border-border'
                    }`}
                  >
                    {msg.role === 'user' ? <User className="w-3.5 h-3.5" /> : <Bot className="w-3.5 h-3.5 text-primary" />}
                  </div>
                  <div
                    className={`max-w-[85%] px-3.5 py-2.5 rounded-xl text-xs leading-relaxed ${
                      msg.role === 'user'
                        ? 'bg-primary text-primary-foreground'
                        : msg.type === 'error'
                        ? 'bg-destructive/10 text-destructive border border-destructive/20'
                        : msg.type === 'success'
                        ? 'bg-emerald-500/10 text-emerald-800 dark:text-emerald-200 border border-emerald-500/20'
                        : 'bg-muted/40 text-foreground border border-border'
                    }`}
                  >
                    <div className="prose prose-xs dark:prose-invert max-w-none [&_strong]:font-semibold">
                      <MarkdownRenderer content={msg.content} />
                    </div>
                  </div>
                </div>
              ))}
              {sending && (
                <div className="flex items-start gap-2.5">
                  <div className="w-7 h-7 rounded-lg bg-muted text-foreground border border-border flex items-center justify-center shrink-0">
                    <Bot className="w-3.5 h-3.5 text-primary" />
                  </div>
                  <div className="bg-muted/40 px-3 py-2 rounded-xl border border-border flex items-center gap-1.5">
                    <span className="w-1.5 h-1.5 rounded-full bg-primary animate-pulse" />
                    <span className="w-1.5 h-1.5 rounded-full bg-primary animate-pulse" style={{ animationDelay: '150ms' }} />
                    <span className="w-1.5 h-1.5 rounded-full bg-primary animate-pulse" style={{ animationDelay: '300ms' }} />
                  </div>
                </div>
              )}
            </AnimatePresence>

            {messages.length === 1 && !sending && (
              <div className="pt-3">
                <p className="text-[11px] font-semibold text-muted-foreground uppercase tracking-wider mb-2 flex items-center gap-1">
                  <Zap className="w-3 h-3 text-primary" /> Maharashtra Admission Suggestions
                </p>
                <div className="space-y-1.5">
                  {SUGGESTED_PROMPTS.map((p) => {
                    const Icon = p.icon
                    return (
                      <button
                        key={p.text}
                        onClick={() => handleSend(p.text)}
                        className="w-full text-left flex items-center gap-2 p-2 rounded-lg text-xs bg-muted/30 hover:bg-muted text-foreground border border-border transition-colors"
                      >
                        <Icon className="w-3.5 h-3.5 text-primary shrink-0" />
                        <span className="truncate">{p.text}</span>
                      </button>
                    )
                  })}
                </div>
              </div>
            )}
          </div>

          {/* Chat Input */}
          <div className="p-3 border-t border-border bg-card">
            <div className="flex gap-2">
              <input
                ref={inputRef}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder={
                  isComplete
                    ? 'All fields completed.'
                    : `Enter your ${FIELD_ORDER[currentFieldIndex]?.label || 'details'}...`
                }
                disabled={isComplete}
                className="flex-1 h-9 px-3 rounded-lg border border-input bg-background text-xs focus:outline-none focus:ring-1 focus:ring-primary disabled:opacity-50"
              />
              <Button
                size="sm"
                onClick={() => handleSend()}
                disabled={!input.trim() || sending || isComplete}
                className="h-9 px-3 text-xs bg-primary hover:bg-primary/90 text-primary-foreground"
              >
                {sending ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
              </Button>
            </div>
          </div>
        </div>

        {/* ── Right Column: Standardized CAP Dossier Preview (7 Cols) ── */}
        <div className="lg:col-span-7 h-[580px] overflow-y-auto rounded-xl border border-border bg-card shadow-sm scrollbar-thin flex flex-col justify-between">
          <div>
            {/* Header */}
            <div className="sticky top-0 z-10 px-5 py-3 border-b border-border bg-card/95 backdrop-blur-sm flex items-center justify-between">
              <div>
                <h2 className="text-sm font-semibold text-foreground">Standardized CAP Dossier Record</h2>
                <p className="text-[10px] text-muted-foreground">Certified data for Facilitation Center scrutiny</p>
              </div>
              <Badge variant="secondary" className="text-xs font-semibold">
                {completedCount} / {FIELD_ORDER.length} Complete
              </Badge>
            </div>

            {/* Grid of Fields */}
            <div className="p-5 grid sm:grid-cols-2 gap-3">
              {FIELD_ORDER.map((field, i) => {
                const value = application?.[field.key]
                const isFilled = value?.toString().trim()
                const isCurrent = i === currentFieldIndex && !isComplete
                const isFullSpan = field.key === 'address_line1'

                return (
                  <div
                    key={field.key}
                    className={`p-3 rounded-lg border text-xs transition-colors ${
                      isFullSpan ? 'sm:col-span-2' : ''
                    } ${
                      isFilled
                        ? 'border-emerald-500/30 bg-emerald-500/[0.03]'
                        : isCurrent
                        ? 'border-primary bg-primary/[0.04] ring-1 ring-primary/20'
                        : 'border-border bg-muted/10'
                    }`}
                  >
                    <div className="flex items-center justify-between mb-1">
                      <span className="font-semibold text-muted-foreground text-[11px]">
                        {field.label}
                      </span>
                      {isFilled ? (
                        <span className="text-[10px] font-semibold text-emerald-600 dark:text-emerald-400">
                          VERIFIED
                        </span>
                      ) : isCurrent ? (
                        <span className="text-[10px] font-semibold text-primary">
                          CURRENT
                        </span>
                      ) : (
                        <span className="text-[10px] text-muted-foreground">
                          PENDING
                        </span>
                      )}
                    </div>
                    <p className={`font-medium truncate ${isFilled ? 'text-foreground' : 'text-muted-foreground/50'}`}>
                      {isFilled ? value : field.placeholder}
                    </p>
                  </div>
                )
              })}
            </div>
          </div>

          {/* Footer Submit Area */}
          <div className="p-5 border-t border-border bg-muted/10">
            {isComplete ? (
              <div className="space-y-2">
                <Button
                  onClick={handleSubmit}
                  disabled={sending}
                  className="w-full h-10 text-sm font-semibold bg-emerald-600 hover:bg-emerald-700 text-white"
                >
                  <CheckCircle2 className="w-4 h-4 mr-2" />
                  {sending ? 'Submitting Dossier...' : 'Submit Verified Dossier'}
                </Button>
                <p className="text-[10px] text-center text-muted-foreground">
                  Your certified records will be forwarded to the institutional scrutiny committee.
                </p>
              </div>
            ) : (
              <div className="flex items-center justify-between text-xs text-muted-foreground">
                <span>Complete remaining fields on the left to unlock final submission.</span>
                <span className="font-semibold text-primary">{FIELD_ORDER.length - completedCount} remaining</span>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

export default withStudentRoute(StudentDashboard)
