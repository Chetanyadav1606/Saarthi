'use client'

import { useEffect, useState } from 'react'

/**
 * Per-session chat history for the student assistants.
 *
 * Stored in sessionStorage, keyed by user and chat scope, so it survives
 * refreshes and navigation but is gone when the tab closes. Logout and
 * forced session expiry call clearSessionChats() to wipe it immediately.
 */
const PREFIX = 'saarthi:chat:'
const MAX_MESSAGES = 100

function storageKey(userId, scope) {
  return `${PREFIX}${userId}:${scope}`
}

export function readSessionChat(userId, scope) {
  if (typeof window === 'undefined' || !userId) return null
  try {
    const parsed = JSON.parse(window.sessionStorage.getItem(storageKey(userId, scope)))
    return Array.isArray(parsed) && parsed.length ? parsed : null
  } catch {
    return null
  }
}

export function writeSessionChat(userId, scope, messages) {
  if (typeof window === 'undefined' || !userId) return
  try {
    window.sessionStorage.setItem(
      storageKey(userId, scope),
      JSON.stringify(messages.slice(-MAX_MESSAGES))
    )
  } catch {
    // Storage full or blocked: history is a convenience, never fail the chat.
  }
}

export function clearSessionChats() {
  if (typeof window === 'undefined') return
  try {
    Object.keys(window.sessionStorage)
      .filter((k) => k.startsWith(PREFIX))
      .forEach((k) => window.sessionStorage.removeItem(k))
  } catch {
    // Ignore: nothing to clear if storage is unavailable.
  }
}

/**
 * useState for a chat transcript that is restored from and saved to the
 * current session. Restores after mount to avoid a hydration mismatch.
 */
export function useSessionChat(userId, scope, initialMessages) {
  const [messages, setMessages] = useState(initialMessages)
  const [hydrated, setHydrated] = useState(false)

  useEffect(() => {
    const saved = readSessionChat(userId, scope)
    if (saved) setMessages(saved) // eslint-disable-line react-hooks/set-state-in-effect
    setHydrated(Boolean(userId))
  }, [userId, scope])

  useEffect(() => {
    if (hydrated) writeSessionChat(userId, scope, messages)
  }, [hydrated, userId, scope, messages])

  return [messages, setMessages]
}
