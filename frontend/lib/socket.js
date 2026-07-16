'use client'

import { useEffect, useRef, useCallback } from 'react'
import { io } from 'socket.io-client'

const SOCKET_URL = process.env.NEXT_PUBLIC_SOCKET_URL || 'http://localhost:8000'

export function useSocket(token, handlers = {}) {
  const socketRef = useRef(null)
  const handlersRef = useRef(handlers)

  useEffect(() => {
    handlersRef.current = handlers
  }, [handlers])

  useEffect(() => {
    if (!token) return

    const socket = io(SOCKET_URL, {
      auth: { token },
      path: '/socket.io',
      transports: ['websocket', 'polling'],
      reconnection: true,
      reconnectionAttempts: 10,
      reconnectionDelay: 1000,
    })

    socket.on('connect', () => {
      console.log('Socket connected')
    })

    socket.on('disconnect', (reason) => {
      console.log('Socket disconnected:', reason)
    })

    socket.on('connect_error', (err) => {
      console.error('Socket connection error:', err.message)
    })

    socket.on('new_message', (data) => {
      if (handlersRef.current.onNewMessage) {
        handlersRef.current.onNewMessage(data)
      }
    })

    socket.on('message_sent', (data) => {
      if (handlersRef.current.onMessageSent) {
        handlersRef.current.onMessageSent(data)
      }
    })

    socket.on('conversation_updated', (data) => {
      if (handlersRef.current.onConversationUpdated) {
        handlersRef.current.onConversationUpdated(data)
      }
    })

    socket.on('messages_read', (data) => {
      if (handlersRef.current.onMessagesRead) {
        handlersRef.current.onMessagesRead(data)
      }
    })

    socket.on('typing_start', (data) => {
      if (handlersRef.current.onTypingStart) {
        handlersRef.current.onTypingStart(data)
      }
    })

    socket.on('typing_stop', (data) => {
      if (handlersRef.current.onTypingStop) {
        handlersRef.current.onTypingStop(data)
      }
    })

    socketRef.current = socket

    return () => {
      socket.disconnect()
      socketRef.current = null
    }
  }, [token])

  const emitTypingStart = useCallback((conversationId) => {
    socketRef.current?.emit('typing_start', { conversation_id: conversationId })
  }, [])

  const emitTypingStop = useCallback((conversationId) => {
    socketRef.current?.emit('typing_stop', { conversation_id: conversationId })
  }, [])

  const joinConversation = useCallback((conversationId) => {
    socketRef.current?.emit('join_conversation', { conversation_id: conversationId })
  }, [])

  return { emitTypingStart, emitTypingStop, joinConversation, socket: socketRef }
}
