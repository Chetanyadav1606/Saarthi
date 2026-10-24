'use client'
import { withStudentRoute } from '@/lib/protected-route'

import { useCallback, useEffect, useState, useRef } from 'react'
import { useRouter } from 'next/navigation'
import AppShell from '@/components/AppShell'
import { useAuth } from '@/lib/auth'
import { admission as admissionApi } from '@/lib/api'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { motion, AnimatePresence } from 'framer-motion'
import { useToast } from '@/components/ui/Toast'
import { MarkdownRenderer } from '@/components/MarkdownRenderer'
import {
  Send, Loader2, Sparkles, CheckCircle2, Bot, User,
  ChevronRight, ArrowRight, School, FileText, GraduationCap,
  AlertCircle, HelpCircle, Lightbulb, Zap, Target, BookOpen,
  MessageSquare, ClipboardList, Building2, Calendar, Phone,
  Mail, MapPin, Globe, Users, Lock
} from 'lucide-react'

const FIELD_ORDER = [
  { key: 'full_name', label: 'Full Name', icon: User, example: 'e.g. Chetan Sharma', question: "First up — **what's your full name?**", placeholder: 'e.g. Chetan Sharma' },
  { key: 'email', label: 'Email', icon: Mail, example: 'e.g. chetan@gmail.com', question: "What's your email address?", placeholder: 'e.g. chetan@gmail.com' },
  { key: 'phone', label: 'Phone', icon: Phone, example: 'e.g. +91 9876543210', question: 'Please share your mobile number.', placeholder: 'e.g. +91 9876543210' },
  { key: 'date_of_birth', label: 'Date of Birth', icon: Calendar, example: 'e.g. 2005-08-17', question: "What's your date of birth?", placeholder: 'e.g. 2005-08-17' },
  { key: 'program_choice', label: 'Program / Branch', icon: GraduationCap, example: 'e.g. B.Tech CSE', question: 'Which program or branch do you want to apply for?', placeholder: 'e.g. B.Tech CSE' },
  { key: 'previous_institution', label: 'Previous School', icon: Building2, example: 'e.g. Delhi Public School', question: 'Which school did you complete your 12th from?', placeholder: 'e.g. Delhi Public School' },
  { key: 'board_10', label: '10th Board', icon: BookOpen, example: 'e.g. CBSE / ICSE / State Board', question: 'Which board was your 10th from?', placeholder: 'e.g. CBSE' },
  { key: 'percentage_10', label: '10th Percentage', icon: Target, example: 'e.g. 89%', question: 'What was your 10th percentage?', placeholder: 'e.g. 89%' },
  { key: 'board_12', label: '12th Board', icon: BookOpen, example: 'e.g. CBSE', question: 'Which board was your 12th from?', placeholder: 'e.g. CBSE' },
  { key: 'percentage_12', label: '12th Percentage', icon: Target, example: 'e.g. 91%', question: 'What was your 12th percentage?', placeholder: 'e.g. 91%' },
  { key: 'address_line1', label: 'Address', icon: MapPin, example: 'e.g. H.No 21, MG Road', question: 'Please enter your address.', placeholder: 'e.g. H.No 21, MG Road' },
  { key: 'city', label: 'City', icon: Building2, example: 'e.g. Pune', question: 'Which city do you live in?', placeholder: 'e.g. Pune' },
  { key: 'state', label: 'State', icon: MapPin, example: 'e.g. Maharashtra', question: 'Your state?', placeholder: 'e.g. Maharashtra' },
  { key: 'postal_code', label: 'Postal Code', icon: MapPin, example: 'e.g. 411001', question: 'Please enter your postal code.', placeholder: 'e.g. 411001' },
  { key: 'country', label: 'Country', icon: Globe, example: 'e.g. India', question: 'Which country are you from?', placeholder: 'e.g. India' },
  { key: 'guardian_name', label: 'Guardian Name', icon: Users, example: "e.g. Rajesh Sharma", question: "What's your parent/guardian's name?", placeholder: 'e.g. Rajesh Sharma' },
  { key: 'guardian_phone', label: 'Guardian Phone', icon: Phone, example: 'e.g. +91 9876543210', question: 'Please share guardian contact number.', placeholder: 'e.g. +91 9876543210' },
]

const SUGGESTED_PROMPTS = [
  { text: 'My name is Rahul, I scored 91% in 12th', icon: Zap },
  { text: 'I want to study Computer Engineering', icon: GraduationCap },
  { text: 'My CET percentile is 92', icon: Target },
  { text: 'I am from Delhi, my 10th was CBSE', icon: MapPin },
]

function StudentDashboard({ initialData = null }) {
  return <AppShell><StudentDashboardContent initialData={initialData} /></AppShell>
}

function StudentDashboardContent({ initialData = null }) {
  const { user } = useAuth()
  const router = useRouter()
  const { addToast } = useToast()
  const [application, setApplication] = useState(initialData)
  const [loading, setLoading] = useState(!initialData)
  const [messages, setMessages] = useState([])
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
      setMessages([
        {
          role: 'assistant',
          content:
            missingIdx >= 0
              ? `Hi! I'm your admission copilot. Let's get your application started!\n\n${FIELD_ORDER[missingIdx].question}`
              : "Great news! You've filled in all the fields. Click **Submit** below to complete your application.",
          type: missingIdx >= 0 ? 'prompt' : 'success',
        },
      ])
    } catch {
      setApplication(null)
      setMessages([
        {
          role: 'assistant',
          content: "Hi! I'm your admission copilot. Let's get your application started!\n\nFirst up — **what's your full name?**",
          type: 'prompt',
        },
      ])
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { loadApplication() }, [loadApplication]) // eslint-disable-line react-hooks/set-state-in-effect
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
      const result = await admissionApi.assistantChat(query)
      const updated = result.application

      if (result.fields_updated?.length) {
        const nextMissingIdx = FIELD_ORDER.findIndex((f) => !updated[f.key] || !updated[f.key].toString().trim())
        setCurrentFieldIndex(nextMissingIdx >= 0 ? nextMissingIdx : FIELD_ORDER.length)

        const updatedFields = result.fields_updated
          .map((k) => FIELD_ORDER.find((f) => f.key === k)?.label || k)
          .join(', ')

        setMessages((prev) => [
          ...prev,
          {
            role: 'assistant',
            content: result.answer || result.message || `✅ Updated: **${updatedFields}** — ${result.pipeline_percent}% complete.${
              nextMissingIdx >= 0
                ? `\n\nNext: **${FIELD_ORDER[nextMissingIdx].label}** — ${FIELD_ORDER[nextMissingIdx].question}`
                : "\n\nAll fields complete! Click **Submit** when ready."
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
            content: result.answer || result.message || "I couldn't extract new information from that. Try something like:\n" +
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
        { role: 'assistant', content: 'Sorry, I encountered an error. Please try again.', type: 'error' },
      ])
    } finally {
      setSending(false)
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSend() }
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
      addToast('Application submitted successfully!', 'success')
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
        <Skeleton className="h-16 w-full rounded-xl" />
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
  const activeFieldLabel = currentFieldIndex < FIELD_ORDER.length ? FIELD_ORDER[currentFieldIndex].label : null

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-5">
      {/* ═══════ PROGRESS BAR HEADER ═══════ */}
      <div className="rounded-2xl border border-border bg-card p-4 shadow-sm">
        <div className="flex items-center gap-4 mb-3">
          <div className="relative flex-shrink-0">
            <svg className="w-12 h-12 -rotate-90" viewBox="0 0 48 48">
              <circle cx="24" cy="24" r="20" fill="none" stroke="hsl(var(--muted))" strokeWidth="3" />
              <circle
                cx="24" cy="24" r="20" fill="none"
                stroke="hsl(var(--primary))" strokeWidth="3" strokeLinecap="round"
                strokeDasharray={`${2 * Math.PI * 20}`}
                strokeDashoffset={`${2 * Math.PI * 20 * (1 - progressPct / 100)}`}
                className="transition-all duration-700"
              />
            </svg>
            <span className="absolute inset-0 flex items-center justify-center text-xs font-bold text-foreground">
              {progressPct}%
            </span>
          </div>
          <div className="flex-1 min-w-0">
            <div className="flex items-center justify-between mb-2">
              <h2 className="text-base font-semibold text-foreground">Application Progress</h2>
              <span className="text-xs text-muted-foreground">{completedCount}/{FIELD_ORDER.length} fields</span>
            </div>
            {/* Segmented progress indicators */}
            <div className="flex gap-0.5">
              {FIELD_ORDER.map((field, i) => {
                const isFilled = application?.[field.key]?.toString().trim()
                const isCurrent = i === currentFieldIndex && !isComplete
                return (
                  <div
                    key={field.key}
                    className={`h-1.5 flex-1 rounded-full transition-all duration-300 ${
                      isFilled
                        ? 'bg-primary'
                        : isCurrent
                          ? 'bg-primary/40 animate-pulse'
                          : 'bg-muted-foreground/15'
                    }`}
                    title={field.label}
                  />
                )
              })}
            </div>
          </div>
        </div>
      </div>

      {/* ═══════ MAIN CONTENT: Copilot + Form ═══════ */}
      <div className="grid gap-5 lg:grid-cols-2">
        {/* ── LEFT: Admission Copilot ── */}
        <div className="flex flex-col h-[560px] rounded-2xl border border-border bg-card overflow-hidden shadow-sm">
          {/* Chat header */}
          <div className="flex-shrink-0 px-5 py-3 border-b border-border">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-lg bg-primary flex items-center justify-center shadow-sm">
                <Bot className="w-4 h-4 text-primary-foreground" />
              </div>
              <div>
                <p className="text-sm font-semibold text-foreground">Admission Copilot</p>
              </div>
            </div>
          </div>

          {/* Messages */}
          <div ref={chatRef} className="flex-1 overflow-y-auto p-4 space-y-3 scrollbar-thin">
            <AnimatePresence>
              {messages.map((msg, i) => (
                <motion.div
                  key={i}
                  initial={{ opacity: 0, y: 10, scale: 0.98 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  className={`flex items-start gap-2.5 ${msg.role === 'user' ? 'flex-row-reverse' : ''}`}
                >
                   <div className={`flex-shrink-0 w-7 h-7 rounded-lg flex items-center justify-center shadow-sm bg-primary`}>
                    {msg.role === 'user' ? <User className="w-3.5 h-3.5 text-primary-foreground" /> : <Bot className="w-3.5 h-3.5 text-primary-foreground" />}
                  </div>
                  <div className={`max-w-[85%] px-4 py-2.5 rounded-2xl text-sm leading-relaxed ${
                    msg.role === 'user'
                      ? 'bg-primary text-primary-foreground rounded-tr-sm shadow-sm'
                      : msg.type === 'error'
                        ? 'bg-red-50 dark:bg-red-500/10 text-red-700 dark:text-red-300 rounded-tl-sm border border-red-200/50 dark:border-red-800/50'
                        : msg.type === 'success'
                          ? 'bg-emerald-50 dark:bg-emerald-500/10 text-emerald-800 dark:text-emerald-200 rounded-tl-sm border border-emerald-200/50 dark:border-emerald-800/50'
                          : 'bg-accent text-foreground rounded-tl-sm border border-border/50'
                  }`}>
                    <div className="prose prose-sm dark:prose-invert max-w-none [&_strong]:font-semibold">
                      <MarkdownRenderer content={msg.content} />
                    </div>
                  </div>
                </motion.div>
              ))}
              {sending && (
                <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="flex items-start gap-2.5">
                  <div className="flex-shrink-0 w-7 h-7 rounded-lg bg-primary flex items-center justify-center shadow-sm">
                    <Bot className="w-3.5 h-3.5 text-primary-foreground" />
                  </div>
                  <div className="bg-accent px-4 py-3 rounded-2xl rounded-tl-sm border border-border/50">
                    <div className="flex gap-1">
                      <span className="w-1.5 h-1.5 rounded-full bg-primary/40 animate-bounce" style={{ animationDelay: '0ms' }} />
                      <span className="w-1.5 h-1.5 rounded-full bg-primary/40 animate-bounce" style={{ animationDelay: '150ms' }} />
                      <span className="w-1.5 h-1.5 rounded-full bg-primary/40 animate-bounce" style={{ animationDelay: '300ms' }} />
                    </div>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>

            {messages.length === 1 && !sending && (
              <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="pt-4">
                <p className="text-xs font-medium text-muted-foreground mb-2 flex items-center gap-1.5">
                  <Zap className="w-3 h-3" /> Quick suggestions
                </p>
                <div className="flex flex-wrap gap-2">
                  {SUGGESTED_PROMPTS.map((p) => {
                    const Icon = p.icon
                    return (
                      <button
                        key={p.text}
                        onClick={() => handleSend(p.text)}
                        className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-accent text-muted-foreground hover:text-foreground hover:bg-accent/80 border border-border/50 transition-all"
                      >
                        <Icon className="w-3 h-3" />
                        {p.text}
                      </button>
                    )
                  })}
                </div>
              </motion.div>
            )}
          </div>

          {/* Input */}
          <div className="flex-shrink-0 p-3 border-t border-border">
            <div className="flex gap-2">
              <div className="flex-1 relative">
                <input
                  ref={inputRef}
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder={isComplete ? 'All fields complete! Click submit.' : `Type your ${FIELD_ORDER[currentFieldIndex]?.label || 'details'}...`}
                  disabled={isComplete}
                  className="w-full h-10 pl-3 pr-10 rounded-lg border border-input bg-background text-sm focus:outline-none focus:ring-2 focus:ring-ring/30 disabled:opacity-50 transition-all"
                />
                <button
                  onClick={() => handleSend()}
                  disabled={!input.trim() || sending || isComplete}
                  className="absolute right-1.5 top-1/2 -translate-y-1/2 p-1.5 rounded-md text-primary hover:bg-primary/10 disabled:opacity-30 disabled:cursor-not-allowed transition-all"
                >
                  {sending ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* ── RIGHT: Live Application Form ── */}
        <div className="h-[560px] overflow-y-auto rounded-2xl border border-border bg-card shadow-sm scrollbar-thin">
          {/* Form header */}
          <div className="sticky top-0 z-10 px-5 py-3 border-b border-border bg-card/95 backdrop-blur-sm">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-primary animate-pulse-subtle" />
                <h3 className="text-sm font-semibold text-foreground">Live Application Form</h3>
              </div>
              {activeFieldLabel && (
                <span className="text-xs text-primary font-medium">Active: {activeFieldLabel}</span>
              )}
            </div>
          </div>

          {/* Form fields as 2-col grid */}
          <div className="p-5">
            <div className="grid grid-cols-2 gap-x-4 gap-y-3">
              {FIELD_ORDER.map((field, i) => {
                const value = application?.[field.key]
                const isFilled = value?.toString().trim()
                const isCurrent = i === currentFieldIndex && !isComplete
                const isAddress = field.key === 'address_line1'

                return (
                  <div
                    key={field.key}
                    className={isAddress ? 'col-span-2' : ''}
                  >
                    <label className={`text-xs font-medium mb-1 block ${
                      isCurrent ? 'text-primary' : 'text-muted-foreground'
                    }`}>
                      {field.label}
                    </label>
                    <div className={`h-9 px-3 flex items-center rounded-lg border text-sm transition-all duration-300 ${
                      isFilled
                        ? 'border-emerald-300 dark:border-emerald-700 bg-emerald-50/50 dark:bg-emerald-500/5 text-foreground'
                        : isCurrent
                          ? 'border-primary/50 bg-primary/[0.03] ring-1 ring-primary/20'
                          : 'border-border bg-muted/30 text-muted-foreground/50'
                    }`}>
                      {isFilled ? (
                        <span className="truncate">{value}</span>
                      ) : isCurrent ? (
                        <span className="text-muted-foreground/60 flex items-center gap-1">
                          <span className="w-0.5 h-4 bg-primary animate-pulse rounded-full" />
                          {field.placeholder}
                        </span>
                      ) : (
                        <span className="text-muted-foreground/30">{field.placeholder}</span>
                      )}
                    </div>
                  </div>
                )
              })}
            </div>

            {isComplete && (
              <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="mt-6">
                <Button onClick={handleSubmit} className="w-full gap-1.5 h-10 text-sm">
                  <CheckCircle2 className="w-4 h-4" /> Submit Application
                </Button>
                <p className="text-[10px] text-center text-muted-foreground mt-2">
                  Your application will be reviewed by the admission team
                </p>
              </motion.div>
            )}

            {!isComplete && (
              <div className="mt-4 p-3 rounded-xl bg-accent border border-indigo-200/30 dark:border-indigo-800/30">
                <div className="flex items-start gap-2">
                  <Lightbulb className="w-3.5 h-3.5 text-amber-500 mt-0.5 flex-shrink-0" />
                  <p className="text-[10px] text-muted-foreground leading-relaxed">
                    Chat with the AI copilot on the left. Fields update automatically as you answer.
                  </p>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </motion.div>
  )
}

export default withStudentRoute(StudentDashboard)
