'use client'

import { useEffect, useRef, useState } from 'react'
import { Loader2, Send } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { MarkdownRenderer } from '@/components/MarkdownRenderer'
import { admission as admissionApi } from '@/lib/api'
import { useSessionChat } from '@/lib/session-chat'
import { cn } from '@/lib/utils'
import { missingFields } from './fields'

const GREETING = [{
  role: 'assistant',
  content: 'Tell me your details in your own words and I will put them in the form. For example: "I got 86% in 12th from Maharashtra State Board and I want Computer Engineering."',
}]

/** Fills the application form from conversation. One assistant for the whole flow. */
export default function AssistantPanel({ open, onOpenChange, userId, form, onUpdate }) {
  const [messages, setMessages] = useSessionChat(userId, 'admission', GREETING)
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const endRef = useRef(null)

  useEffect(() => {
    if (open) endRef.current?.scrollIntoView({ block: 'end' })
  }, [open, messages, sending])

  const next = missingFields(form)[0]
  const question = next && `What is your ${next.label.toLowerCase()}?`

  const send = async (e) => {
    e.preventDefault()
    const text = input.trim()
    if (!text || sending) return
    setInput('')
    setSending(true)
    setMessages((m) => [...m, { role: 'user', content: text }])
    try {
      const res = await admissionApi.assistantChat(text, question || null, next?.key || null)
      onUpdate(res.application, res.fields_updated || [])
      setMessages((m) => [...m, { role: 'assistant', content: res.answer || 'Done. Please check the form.' }])
    } catch (err) {
      setInput(text)
      setMessages((m) => [...m, { role: 'assistant', content: `That did not go through. ${err.message || ''} Please try again.` }])
    } finally {
      setSending(false)
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="flex h-[min(640px,85dvh)] flex-col">
        <DialogHeader>
          <DialogTitle>Fill the form by chatting</DialogTitle>
          <DialogDescription>{question ? `Next empty detail: ${next.label.toLowerCase()}` : 'Every required detail is filled in.'}</DialogDescription>
        </DialogHeader>
        <div aria-live="polite" className="flex-1 space-y-3 overflow-y-auto">
          {messages.map((m, i) => (
            <div
              key={i}
              className={cn('w-fit max-w-[85%] break-words rounded-xl px-4 py-2.5', m.role === 'user' ? 'ml-auto bg-primary text-primary-foreground' : 'bg-muted')}
            >
              <MarkdownRenderer content={m.content} />
            </div>
          ))}
          {sending && <p className="flex items-center gap-2 text-muted-foreground"><Loader2 className="h-4 w-4 animate-spin" /> Updating your form</p>}
          <div ref={endRef} />
        </div>
        <form onSubmit={send} className="flex gap-2">
          <Input aria-label="Your message" placeholder="Type a detail" value={input} onChange={(e) => setInput(e.target.value)} className="h-11 text-base sm:text-sm" />
          <Button type="submit" size="icon-lg" aria-label="Send" disabled={!input.trim() || sending}><Send className="h-4 w-4" /></Button>
        </form>
      </DialogContent>
    </Dialog>
  )
}
