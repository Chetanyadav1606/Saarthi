'use client'

import { useCallback, useEffect, useState, useRef } from 'react'
import { useRouter } from 'next/navigation'
import AppShell from '@/components/AppShell'
import { useAuth } from '@/lib/auth'
import { admission as admissionApi } from '@/lib/api'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { Skeleton } from '@/components/ui/skeleton'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Send, Loader2, Sparkles, CheckCircle2, Bot, User,
  ChevronRight, ArrowRight, School, FileText, GraduationCap,
  AlertCircle, HelpCircle, Lightbulb, Zap, Target, BookOpen,
  MessageSquare, ClipboardList, Building2, Calendar, Phone,
  Mail, MapPin, Globe, Users
} from 'lucide-react'

const FIELD_ORDER = [
  { key: 'full_name', label: 'Full Name', icon: User, example: 'e.g. Chetan Sharma', question: "Let's start with your full name.", placeholder: 'e.g. Chetan Sharma' },
  { key: 'email', label: 'Email', icon: Mail, example: 'e.g. chetan@gmail.com', question: "What's your email address?", placeholder: 'e.g. chetan@gmail.com' },
  { key: 'phone', label: 'Phone', icon: Phone, example: 'e.g. +91 9876543210', question: 'Please share your mobile number.', placeholder: 'e.g. +91 9876543210' },
  { key: 'date_of_birth', label: 'Date of Birth', icon: Calendar, example: 'e.g. 2005-08-17', question: "What's your date of birth?", placeholder: 'e.g. 2005-08-17' },
  { key: 'program_choice', label: 'Program / Branch', icon: GraduationCap, example: 'e.g. B.Tech CSE', question: 'Which program or branch do you want to apply for?', placeholder: 'e.g. B.Tech CSE' },
  { key: 'previous_institution', label: 'Previous School', icon: Building2, example: 'e.g. Delhi Public School', question: 'Which school did you complete your 12th from?', placeholder: 'e.g. Delhi Public School' },
  { key: 'board_10', label: '10th Board', icon: BookOpen, example: 'e.g. CBSE / ICSE / State Board', question: 'Which board was your 10th from?', placeholder: 'e.g. CBSE / ICSE / State Board' },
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

export default function AdmissionPage() {
  return <AppShell><AdmissionContent /></AppShell>
}

function AdmissionContent() {
  const { user } = useAuth()
  const router = useRouter()
  const [application, setApplication] = useState(null)
  const [loading, setLoading] = useState(true)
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
              ? `Hello! I'll help you fill your admission application. Let's start with your **${FIELD_ORDER[missingIdx].label}**.\n\n${FIELD_ORDER[missingIdx].question}`
              : "Great news! You've filled in all the fields. Click **Submit** below to complete your application.",
          type: missingIdx >= 0 ? 'prompt' : 'success',
        },
      ])
    } catch {
      setApplication(null)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { loadApplication() }, [loadApplication])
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

  const handleSubmit = async () => { router.push('/dashboard') }

  if (loading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-64" />
        <div className="grid gap-6 lg:grid-cols-5">
          <div className="lg:col-span-3"><Skeleton className="h-[600px] rounded-xl" /></div>
          <div className="lg:col-span-2"><Skeleton className="h-[600px] rounded-xl" /></div>
        </div>
      </div>
    )
  }

  const isComplete = currentFieldIndex >= FIELD_ORDER.length
  const completedCount = FIELD_ORDER.filter((f) => application?.[f.key]?.toString().trim()).length

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-6">
      {/* Header */}
      <div className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-indigo-600/10 via-purple-600/5 to-transparent dark:from-indigo-500/10 dark:via-purple-500/5 border border-border/50 p-6">
        <div className="absolute top-0 right-0 w-64 h-64 bg-gradient-to-bl from-indigo-500/5 to-transparent rounded-full blur-3xl" />
        <div className="relative flex items-center justify-between flex-wrap gap-4">
          <div>
            <div className="flex items-center gap-3 mb-1">
              <div className="h-10 w-10 rounded-xl bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center shadow-lg shadow-indigo-500/20">
                <Sparkles className="w-5 h-5 text-white" />
              </div>
              <div>
                <h1 className="text-2xl font-bold text-foreground">Admission Copilot</h1>
                <p className="text-sm text-muted-foreground">AI-powered application assistant</p>
              </div>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-card border border-border">
              <div className={`w-2 h-2 rounded-full ${isComplete ? 'bg-emerald-500' : 'bg-amber-500'}`} />
              <span className="text-xs font-medium text-foreground">
                {isComplete ? 'Ready to submit' : `${completedCount}/${FIELD_ORDER.length}`}
              </span>
            </div>
            <Badge variant={isComplete ? 'success' : 'secondary'} className="gap-1.5 px-3 py-1.5">
              <GraduationCap className="w-3.5 h-3.5" />
              {application?.pipeline_percent || 0}%
            </Badge>
          </div>
        </div>

        {/* Progress bar */}
        <div className="mt-4">
          <div className="flex items-center justify-between text-xs mb-1.5">
            <span className="text-muted-foreground">Application completion</span>
            <span className="font-semibold text-foreground">{application?.pipeline_percent || 0}%</span>
          </div>
          <div className="h-2 rounded-full bg-accent overflow-hidden">
            <motion.div
              initial={{ width: 0 }}
              animate={{ width: `${application?.pipeline_percent || 0}%` }}
              transition={{ duration: 0.8, ease: 'easeOut' }}
              className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-purple-600"
            />
          </div>
        </div>
      </div>

      {/* Main Content: Chat + Form */}
      <div className="grid gap-6 lg:grid-cols-5">
        {/* Chat Panel - 3/5 width */}
        <div className="lg:col-span-3 flex flex-col h-[600px] rounded-xl border border-border bg-card overflow-hidden shadow-sm">
          {/* Chat header */}
          <div className="flex-shrink-0 px-5 py-3 border-b border-border bg-gradient-to-r from-indigo-500/[0.03] to-purple-500/[0.03]">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-emerald-400 to-teal-500 flex items-center justify-center shadow-sm">
                  <Bot className="w-4 h-4 text-white" />
                </div>
                <div>
                  <p className="text-sm font-semibold text-foreground">AI Assistant</p>
                  <p className="text-[10px] text-muted-foreground">Ask me anything about your application</p>
                </div>
              </div>
              <Badge variant="outline" className="text-[10px] gap-1.5">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
                Active
              </Badge>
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
                  <div className={`flex-shrink-0 w-7 h-7 rounded-lg flex items-center justify-center shadow-sm ${
                    msg.role === 'user'
                      ? 'bg-gradient-to-br from-indigo-500 to-purple-600'
                      : 'bg-gradient-to-br from-emerald-400 to-teal-500'
                  }`}>
                    {msg.role === 'user' ? <User className="w-3.5 h-3.5 text-white" /> : <Bot className="w-3.5 h-3.5 text-white" />}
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
                    <div className="text-sm leading-relaxed whitespace-pre-wrap">
                      {msg.content.split('\n').map((line, i) => {
                        const parts = line.split(/\*\*(.+?)\*\*/g)
                        return (
                          <span key={i}>
                            {parts.map((p, j) => j % 2 === 1 ? <strong key={j}>{p}</strong> : p)}
                            {i < msg.content.split('\n').length - 1 && <br />}
                          </span>
                        )
                      })}
                    </div>
                  </div>
                </motion.div>
              ))}
              {sending && (
                <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="flex items-start gap-2.5">
                  <div className="flex-shrink-0 w-7 h-7 rounded-lg bg-gradient-to-br from-emerald-400 to-teal-500 flex items-center justify-center shadow-sm">
                    <Bot className="w-3.5 h-3.5 text-white" />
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
          <div className="flex-shrink-0 p-3 border-t border-border bg-gradient-to-t from-background/50 to-transparent">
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
            <p className="text-[10px] text-center text-muted-foreground mt-1.5">
              {isComplete ? 'All fields complete! Click submit to finish.' : `Tip: ${FIELD_ORDER[currentFieldIndex]?.example || 'All done!'}`}
            </p>
          </div>
        </div>

        {/* Form Panel - 2/5 width */}
        <div className="lg:col-span-2 h-[600px] overflow-y-auto rounded-xl border border-border bg-card p-5 shadow-sm scrollbar-thin">
          <div className="flex items-center gap-2 mb-4 pb-3 border-b border-border">
            <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center">
              <ClipboardList className="w-3.5 h-3.5 text-white" />
            </div>
            <h3 className="text-sm font-semibold text-foreground">Application Form</h3>
            <Badge variant="outline" className="text-[10px] ml-auto">{application?.pipeline_percent || 0}%</Badge>
          </div>

          <div className="space-y-1">
            {FIELD_ORDER.map((field, i) => {
              const FieldIcon = field.icon
              const value = application?.[field.key]
              const isFilled = value?.toString().trim()
              const isCurrent = i === currentFieldIndex && !isComplete

              return (
                <motion.div
                  key={field.key}
                  initial={false}
                  animate={{
                    backgroundColor: isFilled
                      ? 'rgba(16, 185, 129, 0.03)'
                      : isCurrent
                        ? 'rgba(99, 102, 241, 0.03)'
                        : 'transparent',
                  }}
                  className={`flex items-center gap-3 p-2.5 rounded-lg transition-all ${
                    isCurrent ? 'ring-1 ring-indigo-200 dark:ring-indigo-800' : ''
                  }`}
                >
                  <div className={`h-7 w-7 rounded-lg flex items-center justify-center flex-shrink-0 ${
                    isFilled
                      ? 'bg-emerald-100 dark:bg-emerald-500/15 text-emerald-600 dark:text-emerald-400'
                      : isCurrent
                        ? 'bg-indigo-100 dark:bg-indigo-500/15 text-indigo-600 dark:text-indigo-400'
                        : 'bg-accent text-muted-foreground'
                  }`}>
                    {isFilled ? <CheckCircle2 className="w-3.5 h-3.5" /> : <FieldIcon className="w-3.5 h-3.5" />}
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className={`text-xs font-medium ${
                      isFilled
                        ? 'text-emerald-700 dark:text-emerald-300 line-through decoration-emerald-300 dark:decoration-emerald-600'
                        : isCurrent
                          ? 'text-indigo-700 dark:text-indigo-300'
                          : 'text-muted-foreground'
                    }`}>
                      {field.label}
                    </p>
                    {isFilled && value && (
                      <p className="text-[10px] text-muted-foreground truncate mt-0.5">{value}</p>
                    )}
                  </div>
                  {isCurrent && (
                    <span className="flex-shrink-0 w-1.5 h-1.5 rounded-full bg-indigo-500 animate-pulse" />
                  )}
                </motion.div>
              )
            })}
          </div>

          {isComplete && (
            <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="mt-5">
              <Button onClick={handleSubmit} className="w-full gap-1.5 h-10 text-sm">
                <CheckCircle2 className="w-4 h-4" /> Submit Application
              </Button>
              <p className="text-[10px] text-center text-muted-foreground mt-2">
                Your application will be reviewed by the admission team
              </p>
            </motion.div>
          )}

          {!isComplete && (
            <div className="mt-4 p-3 rounded-xl bg-gradient-to-br from-indigo-500/[0.04] to-purple-500/[0.04] border border-indigo-200/30 dark:border-indigo-800/30">
              <div className="flex items-start gap-2">
                <Lightbulb className="w-3.5 h-3.5 text-amber-500 mt-0.5 flex-shrink-0" />
                <p className="text-[10px] text-muted-foreground leading-relaxed">
                  Type your answers naturally in the chat. I'll extract the information and update the form automatically.
                </p>
              </div>
            </div>
          )}
        </div>
      </div>
    </motion.div>
  )
}
