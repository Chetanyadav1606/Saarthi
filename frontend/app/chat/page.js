'use client'

import { Suspense, useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'next/navigation'
import { Loader2, Send } from 'lucide-react'
import AppShell from '@/components/AppShell'
import { MarkdownRenderer } from '@/components/MarkdownRenderer'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { FilterTabs } from '@/components/shared'
import { chat } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { withStudentRoute } from '@/lib/protected-route'
import { useSessionChat } from '@/lib/session-chat'
import { cn } from '@/lib/utils'

const TOPICS = [
  { value: 'all', label: 'Everything' },
  { value: 'admission', label: 'Admission' },
  { value: 'fee', label: 'Fees' },
  { value: 'document', label: 'Documents' },
  { value: 'academic', label: 'Studies' },
  { value: 'hostel', label: 'Hostel' },
  { value: 'exam', label: 'Exams' },
  { value: 'placement', label: 'Placements' },
]

const QUESTIONS = [
  'What documents do I need to upload?',
  'What is the fee structure for engineering?',
  'What are the eligibility criteria for Computer Engineering?',
  'How do CET CAP rounds work?',
  'Tell me about hostel facilities',
  'What scholarships are available?',
]

const NO_MESSAGES = []

function Chat() {
  const { user } = useAuth()
  const params = useSearchParams()
  const [messages, setMessages] = useSessionChat(user?.id, 'ask', NO_MESSAGES)
  const [input, setInput] = useState('')
  const [topic, setTopic] = useState('all')
  const [loading, setLoading] = useState(false)
  const endRef = useRef(null)
  const askedFromLink = useRef(false)

  useEffect(() => { endRef.current?.scrollIntoView({ block: 'end' }) }, [messages, loading])

  const send = async (text) => {
    const question = text.trim()
    if (!question || loading) return
    setInput('')
    setLoading(true)
    setMessages((m) => [...m, { role: 'user', content: question }])
    try {
      const res = await chat.send(question, topic === 'all' ? null : topic, null)
      setMessages((m) => [...m, {
        role: 'assistant',
        content: res.answer || 'I do not have an answer to that. Try asking another way, or raise a support ticket.',
        sources: [...new Set((res.sources || []).map((s) => s.title || s.category).filter(Boolean))],
      }])
    } catch (e) {
      setInput(question)
      setMessages((m) => [...m, { role: 'assistant', content: `I could not answer just now. ${e.message || ''} Please try again.` }])
    } finally {
      setLoading(false)
    }
  }

  // A question handed over in the address, for example /chat?q=...
  useEffect(() => {
    const q = params.get('q')
    if (!q || askedFromLink.current) return
    askedFromLink.current = true
    queueMicrotask(() => send(q))
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="mx-auto flex h-[calc(100dvh-7rem)] max-w-3xl flex-col lg:h-[calc(100dvh-8rem)]">
      <div className="mb-3 flex items-end justify-between gap-3">
        <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">Ask Saarthi</h1>
        {messages.length > 0 && <Button variant="ghost" className="h-10" onClick={() => setMessages(NO_MESSAGES)}>Clear chat</Button>}
      </div>
      <FilterTabs label="Topic" value={topic} onChange={setTopic} options={TOPICS} />

      <div aria-live="polite" className="my-3 flex-1 space-y-4 overflow-y-auto">
        {!messages.length ? (
          <div className="py-4">
            <p className="mb-5 max-w-[60ch] text-muted-foreground">Ask about admission, documents, fees, hostel or placements. Here are some common questions:</p>
            <ul className="grid gap-2 sm:grid-cols-2">
              {QUESTIONS.map((q) => (
                <li key={q}>
                  <button type="button" onClick={() => send(q)} className="h-full min-h-[56px] w-full rounded-xl border border-border bg-card px-4 py-3 text-left font-medium transition-colors hover:border-primary hover:bg-accent">
                    {q}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        ) : messages.map((m, i) => (
          <div key={i} className={cn('w-fit max-w-[85%]', m.role === 'user' && 'ml-auto')}>
            <div className={cn('break-words rounded-xl px-4 py-3 leading-relaxed', m.role === 'user' ? 'bg-primary text-primary-foreground' : 'border border-border bg-card')}>
              <MarkdownRenderer content={m.content} />
            </div>
            {m.sources?.length > 0 && <p className="mt-1 text-sm text-muted-foreground">From: {m.sources.join(', ')}</p>}
          </div>
        ))}
        {loading && <p className="flex items-center gap-2 text-muted-foreground"><Loader2 className="h-4 w-4 animate-spin" /> Looking for an answer</p>}
        <div ref={endRef} />
      </div>

      <form onSubmit={(e) => { e.preventDefault(); send(input) }} className="flex gap-2">
        <Input aria-label="Your question" placeholder="Type your question" value={input} onChange={(e) => setInput(e.target.value)} className="h-11 bg-card text-base sm:text-sm" />
        <Button type="submit" size="icon-lg" aria-label="Send" disabled={!input.trim() || loading}><Send className="h-4 w-4" /></Button>
      </form>
      <p className="mt-2 text-sm text-muted-foreground">Answers can be wrong. Check anything important with the admissions office.</p>
    </div>
  )
}

function ChatPage() {
  return <AppShell><Suspense fallback={null}><Chat /></Suspense></AppShell>
}

export default withStudentRoute(ChatPage)
