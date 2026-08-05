'use client'

import { createContext, useContext, useEffect, useRef, useCallback, useState } from 'react'
import { io } from 'socket.io-client'
import { useAuth } from '@/lib/auth'

const SOCKET_URL = process.env.NEXT_PUBLIC_SOCKET_URL || 'http://localhost:8000'

const SocketContext = createContext(null)

/**
 * Owns ONE Socket.IO connection per session (and per JWT token). Mount at app
 * root inside AuthProvider. Every consumer subscribes to this shared socket,
 * so there are no duplicate Engine.IO connections or duplicate event handlers.
 */
export function SocketProvider({ children }) {
  const { user } = useAuth()
  const [connected, setConnected] = useState(false)
  const [socket, setSocket] = useState(null)
  const socketRef = useRef(null)

  useEffect(() => {
    const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null
    if (!token) return

    const s = io(SOCKET_URL, {
      auth: { token },
      path: '/socket.io',
      transports: ['websocket', 'polling'],
      reconnection: true,
      reconnectionAttempts: 10,
      reconnectionDelay: 1000,
    })

    s.on('connect', () => setConnected(true))
    s.on('disconnect', () => setConnected(false))

    socketRef.current = s
    setSocket(s) // eslint-disable-line react-hooks/set-state-in-effect

    return () => {
      s.disconnect()
      socketRef.current = null
      setSocket(null)
      setConnected(false)
    }
  }, [user?.id])

  return (
    <SocketContext.Provider value={{ socket, connected }}>
      {children}
    </SocketContext.Provider>
  )
}

function useSocketContext() {
  const ctx = useContext(SocketContext)
  if (!ctx) throw new Error('useSocket must be used inside SocketProvider')
  return ctx
}

/** Subscribe to a single socket event. Handlers update via ref — no re-subscribe per render. */
function useSocketEvent(event, handler) {
  const { socket } = useSocketContext()
  const handlerRef = useRef(handler)
  useEffect(() => {
    handlerRef.current = handler
  }, [handler])

  useEffect(() => {
    if (!socket) return
    const cb = (...args) => handlerRef.current?.(...args)
    socket.on(event, cb)
    return () => {
      socket.off(event, cb)
    }
  }, [socket, event])
}

/**
 * Backward-compatible with the old per-component `useSocket(token, handlers)`:
 * registers chat/message event handlers against the SHARED socket.
 */
export function useSocket(token, handlers = {}) {
  const { socket } = useSocketContext()

  useSocketEvent('new_message', handlers.onNewMessage)
  useSocketEvent('message_sent', handlers.onMessageSent)
  useSocketEvent('conversation_updated', handlers.onConversationUpdated)
  useSocketEvent('messages_read', handlers.onMessagesRead)
  useSocketEvent('typing_start', handlers.onTypingStart)
  useSocketEvent('typing_stop', handlers.onTypingStop)

  const emitTypingStart = useCallback((conversationId) => {
    socket?.emit('typing_start', { conversation_id: conversationId })
  }, [socket])

  const emitTypingStop = useCallback((conversationId) => {
    socket?.emit('typing_stop', { conversation_id: conversationId })
  }, [socket])

  const joinConversation = useCallback((conversationId) => {
    socket?.emit('join_conversation', { conversation_id: conversationId })
  }, [socket])

  return { emitTypingStart, emitTypingStop, joinConversation, socket }
}

/** Register handlers for a set of socket events on the shared socket. */
export function useSocketEvents(listeners) {
  const { socket } = useSocketContext()
  const listenersRef = useRef(listeners)
  useEffect(() => {
    listenersRef.current = listeners
  }, [listeners])

  useEffect(() => {
    if (!socket) return
    const entries = Object.entries(listenersRef.current || {})
    entries.forEach(([event, handler]) => {
      if (handler) socket.on(event, handler)
    })
    return () => {
      entries.forEach(([event, handler]) => {
        if (handler) socket.off(event, handler)
      })
    }
  }, [socket])

  return socket
}

export { useSocketContext, SOCKET_URL }