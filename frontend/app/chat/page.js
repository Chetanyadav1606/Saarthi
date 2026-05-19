'use client'

import { useState, useRef, useEffect } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import { useAuth } from '@/lib/auth'
import { api } from '@/lib/api'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { motion, AnimatePresence } from 'framer-motion'
import AppShell from '@/components/AppShell'
import {
  MessageCircle, Send, Bot, User, Sparkles, FileText,
  GraduationCap, BookOpen, Lightbulb, ArrowRight,
  Loader2, ChevronRight, AlertCircle, CheckCircle2,
  School, Award, CreditCard, CalendarDays, HelpCircle,
  History, X, Clock, Zap, TrendingUp, ChevronDown,
  Search, Star, Target, Upload, Square, XCircle
} from 'lucide-react'

const CATEGORIES = [
  { id: 'all', label: 'All', icon: MessageCircle },
  { id: 'admission', label: 'Admission', icon: GraduationCap },
  { id: 'fee', label: 'Fees', icon: CreditCard },
  { id: 'document', label: 'Documents', icon: FileText },
  { id: 'academic', label: 'Academic', icon: BookOpen },
  { id: 'hostel', label: 'Hostel', icon: School },
  { id: 'exam', label: 'Exams', icon: Award },
  { id: 'placement', label: 'Placement', icon: TrendingUp },
]

const SUGGESTED_QUESTIONS = [
  { text: 'What are the eligibility criteria for Computer Engineering?', icon: School, category: 'admission' },
  { text: 'What documents do I need to upload?', icon: FileText, category: 'document' },
  { text: 'What is the fee structure for engineering?', icon: CreditCard, category: 'fee' },
  { text: 'How do CET CAP rounds work?', icon: GraduationCap, category: 'admission' },
  { text: 'Tell me about hostel facilities', icon: School, category: 'hostel' },
  { text: 'What scholarships are available?', icon: Award, category: 'fee' },
]

const DOC_TYPE_LABELS = {
  ssc_marksheet: 'SSC (10th)',
  hsc_marksheet: 'HSC (12th)',
  jee_scorecard: 'JEE Main',
  mht_cet_scorecard: 'MHT-CET',
  aadhaar: 'Aadhaar',
  pan_card: 'PAN Card',
  domicile: 'Domicile',
  caste_certificate: 'Caste Cert',
  non_creamy_layer: 'NCL Cert',
  income_certificate: 'Income Cert',
  ews_certificate: 'EWS Cert',
  transfer_certificate: 'TC',
  migration_certificate: 'Migration',
  gap_affidavit: 'Gap Affidavit',
  photo: 'Photo',
  diploma_marksheet: 'Diploma',
  previous_degree: 'Prev Degree',
}

const WELCOME_MESSAGE = {
  role: 'assistant',
  content: `Hello! I'm **Saarthi**, your AI admission copilot.

I can help you with:
- **Admissions:** CET/JEE process, CAP rounds, eligibility, cutoffs
- **Programs:** Branch details, curriculum, career prospects
- **Documents:** Required docs, verification process
- **Fees:** Fee structure, payment, scholarships
- **Hostel:** Accommodation, facilities, application
- **Academics:** Semester system, grading, attendance
- **Exams:** Internal assessments, end-sem exams, backlogs
- **Placements:** Training, recruitment, packages

*Just type your question below and I'll guide you through every step of your admission journey!*`,
}

function renderMarkdown(text) {
  if (!text) return null
  // Split by lines, render bold + line breaks
  return text.split('\n').map((line, i) => {
    const parts = line.split(/\*\*(.+?)\*\*/g)
    const rendered = parts.map((part, j) =>
      j % 2 === 1 ? <strong key={j}>{part}</strong> : part
    )
    return (
      <span key={i}>
        {rendered}
        {i < text.split('\n').length - 1 && <br />}
      </span>
    )
  })
}

function MessageBubble({ message }) {
  const isUser = message.role === 'user'
  return (
    <motion.div
      initial={{ opacity: 0, y: 12, scale: 0.98 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      className={`flex items-start gap-3 ${isUser ? 'flex-row-reverse' : ''}`}
    >
      <div className={`flex-shrink-0 w-8 h-8 rounded-xl flex items-center justify-center ${
        isUser
          ? 'bg-gradient-to-br from-indigo-500 to-purple-600'
          : 'bg-gradient-to-br from-emerald-400 to-teal-500'
      } shadow-sm`}>
        {isUser ? <User className="w-4 h-4 text-white" /> : <Bot className="w-4 h-4 text-white" />}
      </div>
      <div className={`max-w-[80%] ${isUser ? 'text-right' : ''}`}>
        <div className={`inline-block px-4 py-2.5 rounded-2xl text-sm leading-relaxed ${
          isUser
            ? 'bg-primary text-primary-foreground rounded-tr-md shadow-sm'
            : 'bg-accent text-foreground rounded-tl-md shadow-sm'
        }`}>
          <div className="text-sm leading-relaxed whitespace-pre-wrap">
            {renderMarkdown(message.content)}
          </div>
        </div>
        {message.sources && message.sources.length > 0 && (
          <div className="flex flex-wrap gap-1.5 mt-1.5">
            <Badge variant="secondary" className="text-[10px] gap-1">
              <Zap className="w-2.5 h-2.5" /> Sources:
            </Badge>
            {message.sources.map((src, i) => (
              <Badge key={i} variant="outline" className="text-[10px]">
                {src}
              </Badge>
            ))}
          </div>
        )}
      </div>
    </motion.div>
  )
}

function TypingIndicator() {
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      className="flex items-start gap-3"
    >
      <div className="flex-shrink-0 w-8 h-8 rounded-xl bg-gradient-to-br from-emerald-400 to-teal-500 flex items-center justify-center shadow-sm">
        <Bot className="w-4 h-4 text-white" />
      </div>
      <div className="bg-accent px-4 py-3 rounded-2xl rounded-tl-md shadow-sm">
        <div className="flex gap-1">
          <span className="w-2 h-2 rounded-full bg-primary/40 animate-bounce" style={{ animationDelay: '0ms' }} />
          <span className="w-2 h-2 rounded-full bg-primary/40 animate-bounce" style={{ animationDelay: '150ms' }} />
          <span className="w-2 h-2 rounded-full bg-primary/40 animate-bounce" style={{ animationDelay: '300ms' }} />
        </div>
      </div>
    </motion.div>
  )
}

export default function ChatPage() {
  return <AppShell><ChatContent /></AppShell>
}

function ChatContent() {
  const { user } = useAuth()
  const router = useRouter()
  const searchParams = useSearchParams()
  const [messages, setMessages] = useState([WELCOME_MESSAGE])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [category, setCategory] = useState('all')
  const [showSuggestions, setShowSuggestions] = useState(true)
  const [docChecklist, setDocChecklist] = useState(null)
  const [docChecklistLoading, setDocChecklistLoading] = useState(true)
  const [docFetchError, setDocFetchError] = useState(null)
  const chatRef = useRef(null)
  const inputRef = useRef(null)

  const handleSend = async (text) => {
    const query = (text || input).trim()
    if (!query || loading) return

    setShowSuggestions(false)
    const userMsg = { role: 'user', content: query }
    setMessages((prev) => [...prev, userMsg])
    setInput('')
    setLoading(true)

    try {
      const response = await api.chat.send(query, category !== 'all' ? category : null, null)
      const assistantMsg = {
        role: 'assistant',
        content: response.answer || "I couldn't find an answer to that. Please try rephrasing or contact the admin.",
        sources: response.sources?.map((s) => s.category || s.title).filter(Boolean),
      }
      setMessages((prev) => [...prev, assistantMsg])
    } catch (e) {
      setMessages((prev) => [...prev, {
        role: 'assistant',
        content: 'Sorry, I encountered an error. Please try again.',
      }])
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    const q = searchParams.get('q')
    if (q) {
      queueMicrotask(() => handleSend(q))
    }
    import('@/lib/api').then(({ documents: docsApi }) => {
      docsApi.checklist()
        .then(setDocChecklist)
        .catch(() => {
          setDocChecklist(null)
          setDocFetchError('Could not load document status.')
        })
        .finally(() => setDocChecklistLoading(false))
    })
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    chatRef.current?.scrollTo({ top: chatRef.current.scrollHeight, behavior: 'smooth' })
  }, [messages])

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  const clearChat = () => {
    setMessages([WELCOME_MESSAGE])
    setShowSuggestions(true)
  }

  return (
    <div className="flex h-[calc(100vh-4rem)] -mx-4 sm:-mx-6 lg:-mx-8">
      {/* Chat Area */}
      <div className="flex-1 flex flex-col">
        {/* Header */}
        <div className="flex-shrink-0 px-4 sm:px-6 lg:px-8 py-3 border-b border-border bg-background/80 backdrop-blur-sm">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-emerald-400 to-teal-500 flex items-center justify-center shadow-sm">
                <Bot className="w-5 h-5 text-white" />
              </div>
              <div>
                <h2 className="text-lg font-semibold text-foreground">Ask Saarthi</h2>
                <p className="text-xs text-muted-foreground">AI Admission Copilot</p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <Badge variant="success" className="gap-1.5 text-[10px]">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
                Online
              </Badge>
              <button
                onClick={clearChat}
                className="p-1.5 rounded-lg text-muted-foreground hover:text-foreground hover:bg-accent transition-all"
                title="Clear chat"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Categories */}
          <div className="flex gap-1.5 mt-3 overflow-x-auto scrollbar-hide pb-1">
            {CATEGORIES.map((cat) => {
              const Icon = cat.icon
              const isActive = category === cat.id
              return (
                <button
                  key={cat.id}
                  onClick={() => setCategory(cat.id)}
                  className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium whitespace-nowrap transition-all flex-shrink-0 ${
                    isActive
                      ? 'bg-primary text-primary-foreground shadow-sm'
                      : 'bg-accent text-muted-foreground hover:text-foreground hover:bg-accent/80'
                  }`}
                >
                  <Icon className="w-3 h-3" />
                  {cat.label}
                </button>
              )
            })}
          </div>
        </div>

        {/* Messages */}
        <div ref={chatRef} className="flex-1 overflow-y-auto px-4 sm:px-6 lg:px-8 py-6 space-y-4 scrollbar-thin">
          <AnimatePresence>
            {messages.map((msg, i) => (
              <MessageBubble key={i} message={msg} />
            ))}
          </AnimatePresence>

          {loading && <TypingIndicator />}

          {/* Suggested questions */}
          {showSuggestions && (
            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              className="pt-6"
            >
              <div className="flex items-center gap-1.5 mb-3">
                <Sparkles className="w-3.5 h-3.5 text-primary" />
                <p className="text-xs font-medium text-muted-foreground">Suggested questions</p>
              </div>
              <div className="grid gap-2 sm:grid-cols-2">
                {SUGGESTED_QUESTIONS.map((q) => (
                  <button
                    key={q.text}
                    onClick={() => handleSend(q.text)}
                    className="flex items-center gap-2 p-3 rounded-xl border border-border bg-card hover:border-primary/30 hover:bg-accent/50 transition-all text-left text-sm text-foreground group"
                  >
                    <div className="h-7 w-7 rounded-lg bg-primary/10 flex items-center justify-center flex-shrink-0">
                      <q.icon className="w-3.5 h-3.5 text-primary" />
                    </div>
                    <span className="flex-1 text-xs leading-snug">{q.text}</span>
                    <ArrowRight className="w-3 h-3 text-muted-foreground group-hover:text-primary transition-colors flex-shrink-0" />
                  </button>
                ))}
              </div>
            </motion.div>
          )}
        </div>

        {/* Input */}
        <div className="flex-shrink-0 px-4 sm:px-6 lg:px-8 py-3 border-t border-border bg-background/80 backdrop-blur-sm">
          <div className="flex items-center gap-2">
            <div className="flex-1 relative">
              <Input
                ref={inputRef}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder={`Ask about ${category !== 'all' ? category : 'admissions, fees, documents'}...`}
                className="pr-12 h-11 bg-accent/30 border-border focus:bg-background transition-colors"
              />
              <button
                onClick={() => handleSend()}
                disabled={!input.trim() || loading}
                className="absolute right-1.5 top-1/2 -translate-y-1/2 p-2 rounded-lg text-primary hover:bg-primary/10 disabled:opacity-30 disabled:cursor-not-allowed transition-all"
              >
                {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
              </button>
            </div>
          </div>
          <p className="text-[10px] text-muted-foreground mt-1.5 text-center">
            Saarthi AI provides admission guidance based on available knowledge. Verify critical information with the admissions office.
          </p>
        </div>
      </div>

      {/* Context Panel - Desktop Only */}
      <div className="hidden xl:block w-80 flex-shrink-0 border-l border-border bg-card/50">
        <div className="p-5 space-y-5">
          {/* Profile */}
          <div>
            <h3 className="text-sm font-semibold text-foreground mb-3 flex items-center gap-2">
              <User className="w-4 h-4 text-muted-foreground" /> Your Profile
            </h3>
            <div className="space-y-2">
              <div className="flex items-center gap-2.5 p-2.5 rounded-lg bg-accent/30">
                <User className="w-4 h-4 text-muted-foreground" />
                <span className="text-xs text-foreground">{user?.full_name || 'Student'}</span>
              </div>
              <div className="flex items-center gap-2.5 p-2.5 rounded-lg bg-accent/30">
                <GraduationCap className="w-4 h-4 text-muted-foreground" />
                <span className="text-xs text-foreground capitalize">{user?.admission_status?.replace(/_/g, ' ') || 'Not Applied'}</span>
              </div>
              <div className="flex items-center gap-2.5 p-2.5 rounded-lg bg-accent/30">
                <Mail className="w-4 h-4 text-muted-foreground" />
                <span className="text-xs text-foreground truncate">{user?.email || ''}</span>
              </div>
            </div>
          </div>

          {/* Quick Actions */}
          <div className="border-t border-border pt-4">
            <h3 className="text-sm font-semibold text-foreground mb-3 flex items-center gap-2">
              <Zap className="w-4 h-4 text-primary" /> Quick Actions
            </h3>
            <div className="space-y-1.5">
              {[
                { label: 'Start Application', icon: FileText, href: '/admission', desc: 'AI-guided form' },
                { label: 'Upload Documents', icon: Sparkles, href: '/documents', desc: 'Required docs' },
                { label: 'View Tasks', icon: CheckCircle2, href: '/tasks', desc: 'Pending items' },
                { label: 'Check Payments', icon: CreditCard, href: '/payment', desc: 'Fee status' },
              ].map((action) => {
                const Icon = action.icon
                return (
                  <a
                    key={action.href}
                    href={action.href}
                    className="flex items-center gap-2.5 p-2.5 rounded-lg hover:bg-accent/50 transition-colors text-sm text-foreground group"
                  >
                    <Icon className="w-4 h-4 text-primary" />
                    <div className="flex-1">
                      <span className="flex-1">{action.label}</span>
                      <p className="text-[10px] text-muted-foreground">{action.desc}</p>
                    </div>
                    <ChevronRight className="w-3.5 h-3.5 text-muted-foreground group-hover:text-primary transition-colors" />
                  </a>
                )
              })}
            </div>
          </div>

          {/* Document Context */}
          <div className="border-t border-border pt-4">
            <h3 className="text-sm font-semibold text-foreground mb-3 flex items-center gap-2">
              <FileText className="w-4 h-4 text-blue-500" /> Document Status
            </h3>
            {docChecklistLoading ? (
              <div className="space-y-1.5">
                <Skeleton className="h-4 w-full" />
                <Skeleton className="h-4 w-3/4" />
                <Skeleton className="h-4 w-5/6" />
              </div>
            ) : docFetchError ? (
              <div className="p-2.5 rounded-lg bg-red-50 dark:bg-red-950/20 border border-red-200/50 dark:border-red-800/50">
                <p className="text-[10px] text-red-600 dark:text-red-400">{docFetchError}</p>
              </div>
            ) : docChecklist && docChecklist.items ? (
              <div className="space-y-1.5">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs text-muted-foreground">Completion</span>
                  <span className="text-xs font-medium">{docChecklist.completion_percentage || 0}%</span>
                </div>
                <div className="w-full h-1.5 rounded-full bg-accent overflow-hidden mb-2">
                  <div
                    className={`h-full rounded-full transition-all ${
                      docChecklist.completion_percentage === 100 ? 'bg-emerald-500' : 'bg-primary'
                    }`}
                    style={{ width: `${docChecklist.completion_percentage || 0}%` }}
                  />
                </div>
                {docChecklist.items.slice(0, 6).map((item) => (
                  <div key={item.type} className="flex items-center gap-2 text-xs">
                    {item.status === 'verified' ? (
                      <CheckCircle2 className="w-3 h-3 text-emerald-500 flex-shrink-0" />
                    ) : item.status === 'uploaded' ? (
                      <Clock className="w-3 h-3 text-amber-500 flex-shrink-0" />
                    ) : item.status === 'rejected' ? (
                      <XCircle className="w-3 h-3 text-red-500 flex-shrink-0" />
                    ) : (
                      <Square className="w-3 h-3 text-muted-foreground/40 flex-shrink-0" />
                    )}
                    <span className={`truncate ${item.status === 'missing' ? 'text-muted-foreground/50' : 'text-foreground'}`}>
                      {DOC_TYPE_LABELS[item.type] || item.display_name || item.type}
                    </span>
                  </div>
                ))}
                {docChecklist.missing && docChecklist.missing.length > 0 && (
                  <p className="text-[10px] text-muted-foreground mt-2">
                    {docChecklist.missing.length} document(s) missing —{' '}
                    <a href="/documents" className="text-primary hover:underline">upload now</a>
                  </p>
                )}
              </div>
            ) : (
              <div className="p-3 rounded-xl bg-gradient-card dark:bg-gradient-card-dark border border-indigo-200/50 dark:border-indigo-800/50">
                <Award className="w-4 h-4 text-indigo-500 mb-2" />
                <p className="text-xs text-muted-foreground leading-relaxed">
                  Upload documents in the Documents section to see your checklist status here.
                </p>
              </div>
            )}
          </div>

          {/* Chat Stats */}
          <div className="border-t border-border pt-4">
            <div className="flex items-center gap-3 text-xs text-muted-foreground">
              <div className="flex items-center gap-1">
                <MessageCircle className="w-3 h-3" />
                <span>{messages.length} messages</span>
              </div>
              <div className="flex items-center gap-1">
                <Star className="w-3 h-3" />
                <span>RAG-powered</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

function Mail(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" {...props}>
      <rect width="20" height="16" x="2" y="4" rx="2" />
      <path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7" />
    </svg>
  )
}
