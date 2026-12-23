'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { ArrowLeft, Loader2, Plus, Send } from 'lucide-react'
import AppShell from '@/components/AppShell'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { EmptyState, ErrorState, ListSkeleton, SearchField } from '@/components/shared'
import { messages as messagesApi } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { withProtectedRoute } from '@/lib/protected-route'
import { ROLE_LABELS } from '@/lib/roles'
import { useSocket } from '@/lib/socket'
import { formatRelativeTime } from '@/lib/time'
import { cn } from '@/lib/utils'

const roleLabel = (role) => ROLE_LABELS[String(role || '').toLowerCase()] || ''

function Avatar({ name }) {
  return (
    <span aria-hidden="true" className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-primary/10 font-semibold text-primary">
      {(name || '?')[0].toUpperCase()}
    </span>
  )
}

function ContactPicker({ onPick, onClose }) {
  const [contacts, setContacts] = useState(null)
  const [error, setError] = useState(null)
  const [query, setQuery] = useState('')

  useEffect(() => {
    messagesApi.getContacts().then((c) => setContacts(c || [])).catch((e) => setError(e.message || 'Contacts could not be loaded.'))
  }, [])

  const shown = contacts?.filter((c) => (c.full_name || '').toLowerCase().includes(query.trim().toLowerCase()))
  return (
    <Dialog open onOpenChange={(v) => !v && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>New message</DialogTitle>
          <DialogDescription>Choose who to write to.</DialogDescription>
        </DialogHeader>
        {error ? <ErrorState message={error} /> : !contacts ? <ListSkeleton rows={3} /> : !contacts.length ? (
          <EmptyState title="Nobody to message yet">People appear here once you are connected to them, for example when a mentor is assigned.</EmptyState>
        ) : (
          <>
            {contacts.length > 6 && <SearchField label="Search people" value={query} onChange={setQuery} className="sm:w-full" />}
            <ul className="max-h-[50vh] overflow-y-auto">
              {shown.map((c) => (
                <li key={c.user_id}>
                  <button type="button" onClick={() => onPick(c)} className="flex w-full items-center gap-3 rounded-lg px-2 py-2.5 text-left hover:bg-accent">
                    <Avatar name={c.full_name} />
                    <span className="min-w-0"><span className="block truncate font-medium">{c.full_name || 'Unknown'}</span><span className="block text-sm text-muted-foreground">{roleLabel(c.role)}</span></span>
                  </button>
                </li>
              ))}
              {!shown.length && <li className="py-6 text-center text-muted-foreground">No one matches that name.</li>}
            </ul>
          </>
        )}
      </DialogContent>
    </Dialog>
  )
}

function Messages() {
  const { user } = useAuth()
  const [conversations, setConversations] = useState(null)
  const [listError, setListError] = useState(null)
  const [activeId, setActiveId] = useState(null)
  const [draftTo, setDraftTo] = useState(null) // someone we have not written to yet
  const [thread, setThread] = useState([])
  const [threadState, setThreadState] = useState('idle') // idle | loading | error
  const [page, setPage] = useState({ number: 1, total: 0 })
  const [text, setText] = useState('')
  const [sending, setSending] = useState(false)
  const [sendError, setSendError] = useState(null)
  const [picking, setPicking] = useState(false)
  const activeRef = useRef(null)
  const endRef = useRef(null)

  const active = conversations?.find((c) => c.id === activeId)
  const person = active?.other_participant || draftTo

  const loadConversations = useCallback(async () => {
    try {
      const list = (await messagesApi.getConversations()) || []
      setConversations(list)
      setListError(null)
      return list
    } catch (e) {
      setListError(e.message || 'Your messages could not be loaded.')
      return []
    }
  }, [])

  const openConversation = useCallback(async (id) => {
    activeRef.current = id
    setActiveId(id)
    setDraftTo(null)
    setSendError(null)
    setThread([])
    setThreadState('loading')
    try {
      const data = await messagesApi.getConversation(id)
      if (activeRef.current !== id) return
      setThread(data.messages || [])
      setPage({ number: 1, total: data.total_messages || 0 })
      setThreadState('idle')
      messagesApi.markRead(id).catch(() => {})
      setConversations((list) => list?.map((c) => (c.id === id ? { ...c, unread_count: 0 } : c)))
    } catch {
      if (activeRef.current === id) setThreadState('error')
    }
  }, [])

  useEffect(() => { loadConversations() }, [loadConversations]) // eslint-disable-line react-hooks/set-state-in-effect
  const newest = thread[thread.length - 1]?.id
  useEffect(() => { endRef.current?.scrollIntoView({ block: 'end' }) }, [newest])

  const append = (message) => setThread((list) => (list.some((m) => m.id === message.id) ? list : [...list, message]))
  const belongsHere = (data) => (data.conversation_id || data.conversation?.id) === activeRef.current

  const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null
  const { joinConversation } = useSocket(token, {
    onNewMessage: (data) => {
      if (activeRef.current && belongsHere(data)) {
        append(data)
        messagesApi.markRead(activeRef.current).catch(() => {})
      }
      loadConversations()
    },
    onMessageSent: (data) => {
      if (activeRef.current && belongsHere(data)) append(data)
      loadConversations()
    },
    onConversationUpdated: loadConversations,
  })
  useEffect(() => { if (activeId) joinConversation(activeId) }, [activeId, joinConversation])

  const loadOlder = async () => {
    const id = activeId
    try {
      const data = await messagesApi.getConversation(id, page.number + 1)
      if (activeRef.current !== id) return
      setThread((list) => [...(data.messages || []).filter((m) => !list.some((x) => x.id === m.id)), ...list])
      setPage((p) => ({ ...p, number: p.number + 1 }))
    } catch (e) {
      setSendError(`Older messages could not be loaded. ${e.message || ''}`)
    }
  }

  const send = async (e) => {
    e.preventDefault()
    const content = text.trim()
    if (!content || !person || sending) return
    setSending(true)
    setSendError(null)
    try {
      const sent = await messagesApi.send(person.user_id, content)
      setText('')
      if (draftTo) {
        const list = await loadConversations()
        const created = list.find((c) => c.other_participant?.user_id === person.user_id)
        if (created) await openConversation(created.id)
      } else if (sent?.id) {
        append(sent)
        loadConversations()
      }
    } catch (err) {
      setSendError(`Your message was not sent. ${err.message || ''}`)
    } finally {
      setSending(false)
    }
  }

  const pick = (contact) => {
    setPicking(false)
    const existing = conversations?.find((c) => c.other_participant?.user_id === contact.user_id)
    if (existing) return openConversation(existing.id)
    activeRef.current = null
    setActiveId(null)
    setThread([])
    setThreadState('idle')
    setSendError(null)
    setDraftTo(contact)
  }

  const close = () => {
    activeRef.current = null
    setActiveId(null)
    setDraftTo(null)
  }

  return (
    <div className="flex h-[calc(100dvh-7rem)] overflow-hidden rounded-xl border border-border bg-card lg:h-[calc(100dvh-8rem)]">
      <section aria-label="Conversations" className={cn('w-full shrink-0 flex-col border-border md:flex md:w-80 md:border-r', person ? 'hidden' : 'flex')}>
        <div className="flex items-center justify-between border-b border-border p-4">
          <h1 className="text-xl font-bold">Messages</h1>
          <Button variant="outline" className="h-10" onClick={() => setPicking(true)}><Plus className="mr-2 h-4 w-4" /> New</Button>
        </div>
        <div className="flex-1 overflow-y-auto p-2">
          {listError ? <ErrorState message={listError} onRetry={loadConversations} /> : !conversations ? <ListSkeleton rows={4} /> : !conversations.length ? (
            <EmptyState title="No messages yet">Choose New to write to someone.</EmptyState>
          ) : (
            <ul className="space-y-1">
              {conversations.map((c) => (
                <li key={c.id}>
                  <button
                    type="button"
                    aria-current={c.id === activeId ? 'true' : undefined}
                    onClick={() => openConversation(c.id)}
                    className={cn('flex w-full items-center gap-3 rounded-lg p-3 text-left transition-colors', c.id === activeId ? 'bg-primary/10' : 'hover:bg-accent')}
                  >
                    <Avatar name={c.other_participant?.full_name} />
                    <span className="min-w-0 flex-1">
                      <span className="flex items-baseline justify-between gap-2">
                        <span className={cn('truncate', c.unread_count > 0 ? 'font-bold' : 'font-medium')}>{c.other_participant?.full_name || 'Unknown'}</span>
                        <span className="shrink-0 text-xs text-muted-foreground">{formatRelativeTime(c.last_message_at)}</span>
                      </span>
                      <span className="block truncate text-sm text-muted-foreground">{c.last_message?.content}</span>
                    </span>
                    {c.unread_count > 0 && <Badge className="shrink-0 bg-highlight text-highlight-foreground" aria-label={`${c.unread_count} unread`}>{c.unread_count > 99 ? '99+' : c.unread_count}</Badge>}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>

      <section aria-label="Conversation" className={cn('min-w-0 flex-1 flex-col md:flex', person ? 'flex' : 'hidden')}>
        {!person ? (
          <div className="flex flex-1 items-center justify-center"><EmptyState title="Choose a conversation">Or start a new one.</EmptyState></div>
        ) : (
          <>
            <div className="flex items-center gap-3 border-b border-border p-3 sm:px-4">
              <Button variant="ghost" size="icon-lg" className="md:hidden" aria-label="Back to conversations" onClick={close}><ArrowLeft className="h-5 w-5" /></Button>
              <Avatar name={person.full_name} />
              <div className="min-w-0">
                <h2 className="truncate font-sans text-base font-semibold">{person.full_name || 'Unknown'}</h2>
                <p className="text-sm text-muted-foreground">{roleLabel(person.role)}</p>
              </div>
            </div>

            <div aria-live="polite" className="flex-1 space-y-3 overflow-y-auto bg-background p-4">
              {threadState === 'loading' ? <ListSkeleton rows={3} /> : threadState === 'error' ? (
                <ErrorState message="This conversation could not be loaded." onRetry={() => openConversation(activeId)} />
              ) : (
                <>
                  {thread.length < page.total && !draftTo && <div className="text-center"><Button variant="ghost" className="h-10" onClick={loadOlder}>Show older messages</Button></div>}
                  {!thread.length && <EmptyState title={`Write your first message to ${person.full_name || 'them'}`} />}
                  {thread.map((m) => {
                    const own = m.sender_id === user?.id
                    return (
                      <div key={m.id} className={cn('w-fit max-w-[80%]', own && 'ml-auto')}>
                        <p className={cn('whitespace-pre-wrap break-words rounded-xl px-4 py-2.5', own ? 'bg-primary text-primary-foreground' : 'border border-border bg-card')}>{m.content}</p>
                        <p className={cn('mt-1 text-xs text-muted-foreground', own && 'text-right')}>{formatRelativeTime(m.created_at)}</p>
                      </div>
                    )
                  })}
                </>
              )}
              <div ref={endRef} />
            </div>

            {sendError && <p role="alert" className="border-t border-border px-4 pt-3 text-destructive">{sendError}</p>}
            <form onSubmit={send} className="flex gap-2 border-t border-border p-3 sm:p-4">
              <Input aria-label="Message" placeholder="Write a message" value={text} onChange={(e) => setText(e.target.value)} className="h-11 text-base sm:text-sm" />
              <Button type="submit" size="icon-lg" aria-label="Send" disabled={!text.trim() || sending}>
                {sending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
              </Button>
            </form>
          </>
        )}
      </section>

      {picking && <ContactPicker onPick={pick} onClose={() => setPicking(false)} />}
    </div>
  )
}

function MessagesPage() {
  return <AppShell><Messages /></AppShell>
}

export default withProtectedRoute(MessagesPage)
