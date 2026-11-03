'use client'
import { withProtectedRoute } from '@/lib/protected-route'

import { useState, useEffect, useRef, useCallback } from 'react'
import AppShell from '@/components/AppShell'
import { useAuth } from '@/lib/auth'
import { messages as messagesApi } from '@/lib/api'
import { useSocket } from '@/lib/socket'
import { cn } from '@/lib/utils'
import {
  MessageSquare, Send, ChevronLeft, Loader2, User, Paperclip, Plus, X,
} from 'lucide-react'
import { motion, AnimatePresence } from 'framer-motion'

function formatTime(dateStr) {
  const d = new Date(dateStr)
  const now = new Date()
  const diffMs = now - d
  const diffDays = Math.floor(diffMs / 86400000)

  if (diffDays === 0) {
    return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  }
  if (diffDays === 1) return 'Yesterday'
  if (diffDays < 7) return d.toLocaleDateString([], { weekday: 'short' })
  return d.toLocaleDateString([], { month: 'short', day: 'numeric' })
}

function ConversationItem({ conv, isActive, onClick }) {
  const p = conv.other_participant
  const initial = (p?.full_name || '?')[0].toUpperCase()
  const lastMsg = conv.last_message?.content || 'No messages yet'
  const truncated = lastMsg.length > 60 ? lastMsg.slice(0, 60) + '...' : lastMsg

  return (
    <button
      onClick={onClick}
      className={cn(
        'w-full text-left px-3 py-3 rounded-lg transition-all duration-200 flex items-start gap-3',
        isActive
          ? 'bg-indigo-50 dark:bg-indigo-500/10 ring-1 ring-indigo-200 dark:ring-indigo-500/20'
          : 'hover:bg-slate-50 dark:hover:bg-slate-800/50'
      )}
    >
      <div className="w-10 h-10 rounded-full bg-primary flex items-center justify-center text-primary-foreground font-bold text-sm flex-shrink-0 shadow-sm">
        {initial}
      </div>
      <div className="flex-1 min-w-0">
        <div className="flex items-center justify-between gap-2">
          <p className="text-sm font-semibold text-foreground truncate">{p?.full_name || 'Unknown'}</p>
          {conv.last_message_at && (
            <span className="text-[10px] text-muted-foreground whitespace-nowrap">{formatTime(conv.last_message_at)}</span>
          )}
        </div>
        <p className="text-xs text-muted-foreground truncate mt-0.5">{truncated}</p>
      </div>
      {conv.unread_count > 0 && (
        <span className="px-1.5 py-0.5 text-[10px] font-bold rounded-full bg-indigo-500 text-white min-w-[18px] text-center leading-tight flex-shrink-0 mt-1">
          {conv.unread_count > 99 ? '99+' : conv.unread_count}
        </span>
      )}
    </button>
  )
}

function MessageBubble({ msg, isOwn }) {
  return (
    <div className={cn('flex', isOwn ? 'justify-end' : 'justify-start')}>
      <div
        className={cn(
          'max-w-[75%] px-4 py-2.5 rounded-2xl text-sm leading-relaxed',
          isOwn
            ? 'bg-indigo-500 text-white rounded-br-md'
            : 'bg-slate-100 dark:bg-slate-800 text-foreground rounded-bl-md'
        )}
      >
        <p className="whitespace-pre-wrap break-words">{msg.content}</p>
        <div className={cn(
          'flex items-center gap-1 mt-1',
          isOwn ? 'justify-end' : 'justify-start'
        )}>
          <span className={cn(
            'text-[10px]',
            isOwn ? 'text-indigo-200' : 'text-muted-foreground'
          )}>
            {formatTime(msg.created_at)}
          </span>
        </div>
      </div>
    </div>
  )
}

function MessagesLayout({ user }) {
  const [conversations, setConversations] = useState([])
  const [activeConvId, setActiveConvId] = useState(null)
  const [messages, setMessages] = useState([])
  const [totalMessages, setTotalMessages] = useState(0)
  const [loadingConvs, setLoadingConvs] = useState(true)
  const [loadingMsgs, setLoadingMsgs] = useState(false)
  const [sending, setSending] = useState(false)
  const [inputValue, setInputValue] = useState('')
  const [convError, setConvError] = useState(null)
  const [msgError, setMsgError] = useState(null)
  const [showMobileList, setShowMobileList] = useState(true)
  const [showNewConv, setShowNewConv] = useState(false)
  const [contacts, setContacts] = useState([])
  const [loadingContacts, setLoadingContacts] = useState(false)
  const [sendingNewConv, setSendingNewConv] = useState(false)
  const messagesEndRef = useRef(null)
  const inputRef = useRef(null)
  const typingTimeoutRef = useRef(null)

  const activeConv = conversations.find(c => c.id === activeConvId)
  const otherParticipant = activeConv?.other_participant

  const scrollToBottom = useCallback(() => {
    setTimeout(() => messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' }), 50)
  }, [])

  const fetchConversations = useCallback(async () => {
    setConvError(null)
    try {
      const data = await messagesApi.getConversations()
      setConversations(data || [])
      if (data?.length > 0 && !activeConvId) {
        setActiveConvId(data[0].id)
      }
    } catch (e) {
      setConvError(e.message)
    } finally {
      setLoadingConvs(false)
    }
  }, [activeConvId])

  const fetchMessages = useCallback(async (convId) => {
    if (!convId) return
    setLoadingMsgs(true)
    setMsgError(null)
    try {
      const data = await messagesApi.getConversation(convId)
      setMessages(data.messages || [])
      setTotalMessages(data.total_messages || 0)
      scrollToBottom()
    } catch (e) {
      setMsgError(e.message)
    } finally {
      setLoadingMsgs(false)
    }
  }, [scrollToBottom])

  const fetchContacts = useCallback(async () => {
    setLoadingContacts(true)
    try {
      const data = await messagesApi.getContacts()
      setContacts(data || [])
    } catch (e) {
      console.error('Failed to load contacts:', e.message)
    } finally {
      setLoadingContacts(false)
    }
  }, [])

  const handleStartNewConversation = async (contactId) => {
    if (sendingNewConv) return
    setSendingNewConv(true)
    try {
      await messagesApi.send(contactId, 'Hello!')
      setShowNewConv(false)
      fetchConversations()
    } catch (e) {
      console.error('Failed to start conversation:', e.message)
    } finally {
      setSendingNewConv(false)
    }
  }

  const handleOpenNewConv = () => {
    fetchContacts()
    setShowNewConv(true)
  }

  useEffect(() => { fetchConversations() }, [fetchConversations]) // eslint-disable-line react-hooks/set-state-in-effect

  useEffect(() => {
    if (activeConvId) {
      fetchMessages(activeConvId) // eslint-disable-line react-hooks/set-state-in-effect
      messagesApi.markRead(activeConvId).catch(() => {})
    }
  }, [activeConvId, fetchMessages])

  useEffect(() => { scrollToBottom() }, [messages, scrollToBottom])

  const socketHandlers = {
    onNewMessage: (data) => {
      if (data.conversation?.id === activeConvId) {
        setMessages(prev => [...prev, data])
        scrollToBottom()
        messagesApi.markRead(activeConvId).catch(() => {})
      }
      fetchConversations()
    },
    onMessageSent: (data) => {
      setMessages(prev => {
        if (prev.some(m => m.id === data.id)) return prev
        return [...prev, data]
      })
      scrollToBottom()
      fetchConversations()
    },
    onConversationUpdated: () => { fetchConversations() },
    onMessagesRead: () => {},
  }

  const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null
  const { joinConversation } = useSocket(token, socketHandlers)

  useEffect(() => {
    if (activeConvId) {
      joinConversation(activeConvId)
    }
  }, [activeConvId, joinConversation])

  const handleSend = async () => {
    const text = inputValue.trim()
    if (!text || !activeConv || sending) return

    setSending(true)
    setInputValue('')
    const targetId = otherParticipant?.user_id
    if (!targetId) return

    try {
      await messagesApi.send(targetId, text)
      if (typingTimeoutRef.current) {
        clearTimeout(typingTimeoutRef.current)
        typingTimeoutRef.current = null
      }
    } catch (e) {
      setInputValue(text)
      setMsgError(e.message)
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

  const handleSelectConv = (convId) => {
    setActiveConvId(convId)
    setShowMobileList(false)
    setMsgError(null)
  }

  if (!activeConvId && !loadingConvs) {
    return (
      <div className="flex items-center justify-center h-full min-h-[400px]">
        <div className="text-center">
          <MessageSquare className="w-16 h-16 text-muted-foreground/30 mx-auto mb-4" />
          <p className="text-lg font-medium text-foreground">No conversations yet</p>
          <p className="text-sm text-muted-foreground mt-1">
            {user?.role === 'student'
              ? 'Your mentor will appear here when they contact you.'
              : user?.role === 'mentor'
                ? 'Your assigned students and admins will appear here.'
                : user?.role === 'admin'
                  ? 'Your conversations with mentors will appear here.'
                  : 'No contacts available yet.'}
          </p>
          {convError && (
            <p className="text-xs text-red-500 mt-2">Error loading: {convError}</p>
          )}
        </div>
      </div>
    )
  }

  return (
    <div className="flex h-[calc(100vh-8rem)] -mx-4 sm:-mx-6 lg:-mx-8">
      <div className={cn(
        'w-80 border-r border-border flex-shrink-0 flex flex-col bg-card',
        'hidden lg:flex'
      )}>
        <ConversationList
          conversations={conversations}
          activeConvId={activeConvId}
          onSelect={handleSelectConv}
          loading={loadingConvs}
          error={convError}
          onRetry={fetchConversations}
          onNewConv={handleOpenNewConv}
        />
      </div>

      <AnimatePresence>
        {showMobileList && (
          <motion.div
            initial={{ x: 0 }}
            exit={{ x: '-100%' }}
            className="lg:hidden absolute inset-0 z-10 bg-card flex flex-col"
          >
            <ConversationList
              conversations={conversations}
              activeConvId={activeConvId}
              onSelect={handleSelectConv}
              loading={loadingConvs}
              error={convError}
              onRetry={fetchConversations}
              onNewConv={handleOpenNewConv}
            />
          </motion.div>
        )}
      </AnimatePresence>

      <div className={cn(
        'flex-1 flex flex-col min-w-0 bg-background',
        !showMobileList ? 'block' : 'hidden lg:flex'
      )}>
        {!activeConvId && loadingConvs ? (
          <div className="flex items-center justify-center flex-1">
            <Loader2 className="w-8 h-8 animate-spin text-muted-foreground" />
          </div>
        ) : activeConvId ? (
          <>
            <div className="flex items-center gap-3 px-4 py-3 border-b border-border bg-card flex-shrink-0">
              <button
                onClick={() => setShowMobileList(true)}
                className="lg:hidden p-1 -ml-1 rounded-md hover:bg-slate-100 dark:hover:bg-slate-800 text-muted-foreground"
              >
                <ChevronLeft className="w-5 h-5" />
              </button>
              <div className="w-9 h-9 rounded-full bg-primary flex items-center justify-center text-primary-foreground font-bold text-sm flex-shrink-0">
                {(otherParticipant?.full_name || '?')[0].toUpperCase()}
              </div>
              <div className="min-w-0">
                <p className="text-sm font-semibold text-foreground truncate">
                  {otherParticipant?.full_name || 'Unknown'}
                </p>
                <p className="text-[10px] text-muted-foreground capitalize">
                  {otherParticipant?.role || ''}
                </p>
              </div>
            </div>

            <div className="flex-1 overflow-y-auto px-4 py-4 space-y-3">
              {loadingMsgs ? (
                <div className="flex items-center justify-center py-12">
                  <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
                </div>
              ) : msgError ? (
                <div className="flex items-center justify-center py-12">
                  <p className="text-sm text-red-500">Failed to load messages: {msgError}</p>
                </div>
              ) : messages.length === 0 ? (
                <div className="flex items-center justify-center py-12">
                  <div className="text-center">
                    <MessageSquare className="w-12 h-12 text-muted-foreground/20 mx-auto mb-3" />
                    <p className="text-sm text-muted-foreground">No messages yet. Send a message to start the conversation.</p>
                  </div>
                </div>
              ) : (
                messages.map((msg) => (
                  <MessageBubble
                    key={msg.id}
                    msg={msg}
                    isOwn={msg.sender_id === user?.id}
                  />
                ))
              )}
              <div ref={messagesEndRef} />
            </div>

            <div className="px-4 py-3 border-t border-border bg-card flex-shrink-0">
              <div className="flex items-center gap-2">
                <button className="p-2 rounded-lg text-muted-foreground hover:text-foreground hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors">
                  <Paperclip className="w-5 h-5" />
                </button>
                <div className="flex-1 relative">
                  <input
                    ref={inputRef}
                    value={inputValue}
                    onChange={(e) => setInputValue(e.target.value)}
                    onKeyDown={handleKeyDown}
                    placeholder="Type a message..."
                    disabled={sending}
                    className="w-full px-4 py-2.5 text-sm rounded-xl bg-slate-100 dark:bg-slate-800 border-0 outline-none focus:ring-2 focus:ring-indigo-500/30 placeholder:text-muted-foreground/60 disabled:opacity-50"
                  />
                </div>
                <button
                  onClick={handleSend}
                  disabled={!inputValue.trim() || sending}
                  className="p-2.5 rounded-xl bg-indigo-500 text-white hover:bg-indigo-600 disabled:opacity-40 disabled:cursor-not-allowed transition-colors shadow-sm"
                >
                  {sending ? (
                    <Loader2 className="w-5 h-5 animate-spin" />
                  ) : (
                    <Send className="w-5 h-5" />
                  )}
                </button>
              </div>
            </div>
          </>
        ) : null}
      </div>

      <AnimatePresence>
        {showNewConv && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm"
            onClick={() => setShowNewConv(false)}
          >
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              className="bg-card rounded-2xl shadow-2xl border border-border w-full max-w-md mx-4 max-h-[70vh] flex flex-col"
              onClick={(e) => e.stopPropagation()}
            >
              <div className="flex items-center justify-between px-5 py-4 border-b border-border">
                <h3 className="text-base font-semibold text-foreground">New Conversation</h3>
                <button
                  onClick={() => setShowNewConv(false)}
                  className="p-1 rounded-md text-muted-foreground hover:text-foreground hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>
              <div className="flex-1 overflow-y-auto p-2">
                {loadingContacts ? (
                  <div className="flex items-center justify-center py-12">
                    <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
                  </div>
                ) : contacts.length === 0 ? (
                  <div className="flex flex-col items-center py-12 px-4 text-center">
                    <User className="w-10 h-10 text-muted-foreground/20 mb-3" />
                    <p className="text-sm font-medium text-foreground">No contacts available</p>
                    <p className="text-xs text-muted-foreground mt-1">
                      {user?.role === 'admin'
                        ? 'No mentors are available to message.'
                        : user?.role === 'mentor'
                          ? 'No students or admins are available to message.'
                          : 'No contacts found.'}
                    </p>
                  </div>
                ) : (
                  <div className="space-y-0.5">
                    {contacts.map((contact) => (
                      <button
                        key={contact.user_id}
                        onClick={() => handleStartNewConversation(contact.user_id)}
                        disabled={sendingNewConv}
                        className="w-full text-left px-3 py-3 rounded-lg transition-all duration-200 flex items-center gap-3 hover:bg-slate-50 dark:hover:bg-slate-800/50 disabled:opacity-50"
                      >
      <div className="w-10 h-10 rounded-full bg-primary flex items-center justify-center text-primary-foreground font-bold text-sm flex-shrink-0 shadow-sm">
                          {(contact.full_name || '?')[0].toUpperCase()}
                        </div>
                        <div className="flex-1 min-w-0">
                          <p className="text-sm font-semibold text-foreground truncate">{contact.full_name || 'Unknown'}</p>
                          <p className="text-xs text-muted-foreground capitalize">{contact.role?.replace(/_/g, ' ') || ''}</p>
                        </div>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

function ConversationList({ conversations, activeConvId, onSelect, loading, error, onRetry, onNewConv }) {
  return (
    <>
      <div className="px-4 py-4 border-b border-border flex items-center justify-between">
        <div>
          <h2 className="text-lg font-bold text-foreground">Messages</h2>
          <p className="text-xs text-muted-foreground mt-0.5">{conversations.length} conversation{conversations.length !== 1 ? 's' : ''}</p>
        </div>
        <button
          onClick={onNewConv}
          className="p-2 rounded-lg text-muted-foreground hover:text-foreground hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
          title="New conversation"
        >
          <Plus className="w-5 h-5" />
        </button>
      </div>
      <div className="flex-1 overflow-y-auto p-2 space-y-0.5">
        {loading ? (
          <div className="flex items-center justify-center py-12">
            <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
          </div>
        ) : error ? (
          <div className="flex flex-col items-center py-8 px-4 text-center">
            <p className="text-sm text-red-500 mb-2">{error}</p>
            <button onClick={onRetry} className="text-xs text-indigo-500 hover:text-indigo-600 font-medium">
              Retry
            </button>
          </div>
        ) : conversations.length === 0 ? (
          <div className="flex flex-col items-center py-12 px-4 text-center">
            <MessageSquare className="w-10 h-10 text-muted-foreground/20 mb-3" />
            <p className="text-sm font-medium text-foreground">No conversations</p>
            <p className="text-xs text-muted-foreground mt-1">Start by messaging your mentor or students.</p>
          </div>
        ) : (
          conversations.map((conv) => (
            <ConversationItem
              key={conv.id}
              conv={conv}
              isActive={conv.id === activeConvId}
              onClick={() => onSelect(conv.id)}
            />
          ))
        )}
      </div>
    </>
  )
}

function MessagesPage() {
  const { user } = useAuth()

  return (
    <AppShell>
      <MessagesLayout user={user} />
    </AppShell>
  )
}

export default withProtectedRoute(MessagesPage)
