'use client'

import { createContext, useContext, useEffect, useRef, useState, useCallback } from 'react'
import { useRouter } from 'next/navigation'
import { notifications as notificationsApi } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { useToast } from '@/components/ui/Toast'
import { useSocketContext, useSocketEvents } from '@/lib/socket'

const NotificationsContext = createContext(null)

const PAGE_SIZE = 20

export function NotificationsProvider({ children }) {
  const router = useRouter()
  const { user } = useAuth()
  const { connected, socket } = useSocketContext()
  const { addToast } = useToast()

  const [items, setItems] = useState([])
  const [totalUnread, setTotalUnread] = useState(0)
  const [page, setPage] = useState(1)
  const [hasMore, setHasMore] = useState(false)
  const [loading, setLoading] = useState(false)
  const [dropdownOpen, setDropdownOpen] = useState(false)

  const seenIds = useRef(new Set())
  const dropdownOpenRef = useRef(false)

  useEffect(() => {
    dropdownOpenRef.current = dropdownOpen
  }, [dropdownOpen])

  const fetchUnread = useCallback(async () => {
    try {
      const data = await notificationsApi.unreadCount()
      setTotalUnread(data?.total_unread ?? 0)
    } catch (e) {
      // backend offline — keep previous state
    }
  }, [])

  const fetchFirstPage = useCallback(async () => {
    setLoading(true)
    try {
      const data = await notificationsApi.list({ page: 1, pageSize: PAGE_SIZE })
      const list = data?.items || []
      const ids = new Set(list.map((n) => n.id))
      // keep ids of already loaded deeper pages (avoid dupes across pagination)
      seenIds.current.forEach((id) => ids.add(id))
      seenIds.current = ids
      list.forEach((n) => seenIds.current.add(n.id))
      setItems(list)
      setPage(1)
      setHasMore(data?.has_more ?? false)
    } catch (e) {
      // backend offline — no-op
    } finally {
      setLoading(false)
    }
  }, [])

  // Initial hydration + re-sync on socket (re)connect. REST is the source of
  // truth — socket events missed while disconnected are recovered here.
  useEffect(() => {
    if (!user || !connected) return
    fetchUnread() // eslint-disable-line react-hooks/set-state-in-effect
    fetchFirstPage()
  }, [user, connected, fetchUnread, fetchFirstPage])

  const markRead = useCallback(
    (id, { silent = false } = {}) => {
      let wasUnread = false
      setItems((prev) =>
        prev.map((n) => {
          if (n.id === id && !n.is_read) {
            wasUnread = true
            return { ...n, is_read: true }
          }
          return n
        })
      )
      if (wasUnread) setTotalUnread((prev) => Math.max(0, prev - 1))
      notificationsApi.markRead(id).catch(() => {})
      socket?.emit('notification:mark_read', { id })
      return wasUnread
    },
    [socket]
  )

  const markAllRead = useCallback(() => {
    setItems((prev) => prev.map((n) => (n.is_read ? n : { ...n, is_read: true })))
    setTotalUnread(0)
    notificationsApi.markAllRead().catch(() => {})
    socket?.emit('notification:mark_all_read', {})
  }, [socket])

  const openNotification = useCallback(
    (notification) => {
      markRead(notification.id)
      const route = notification.payload?.route || '/dashboard'
      router.push(route)
    },
    [router, markRead]
  )

  const handleNew = useCallback(
    (data) => {
      const n = data?.notification
      if (!n?.id) return
      if (seenIds.current.has(n.id)) return
      seenIds.current.add(n.id)
      if (data.recipient_id && user && String(data.recipient_id) !== String(user.id)) return
      if (data.recipient_id && !user) return

      setItems((prev) => [n, ...prev])
      if (!n.is_read) setTotalUnread((prev) => prev + 1)

      // Toast unless the dropdown is open and already showing this item.
      if (!dropdownOpenRef.current) {
        addToast(
          {
            id: `notif-${n.id}`,
            title: n.title || 'Notification',
            message: n.body || '',
            type: 'info',
            onClick: () => openNotification(n),
          },
          'info',
          6000
        )
      }
    },
    [user, addToast, openNotification]
  )

  useSocketEvents({
    'notification:new': handleNew,
    'notification:read': (data) => {
      const id = data?.id
      if (!id) return
      setItems((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)))
    },
    'notification:unread_count': (data) => {
      setTotalUnread(data?.total_unread ?? 0)
    },
  })

  const loadMore = useCallback(async () => {
    if (!hasMore || loading) return
    const next = page + 1
    setLoading(true)
    try {
      const data = await notificationsApi.list({ page: next, pageSize: PAGE_SIZE })
      const list = data?.items || []
      list.forEach((n) => seenIds.current.add(n.id))
      setItems((prev) => {
        const known = new Set(prev.map((n) => n.id))
        return [...prev, ...list.filter((n) => !known.has(n.id))]
      })
      setPage(next)
      setHasMore(data?.has_more ?? false)
    } catch (e) {
      // no-op — user can retry via scroll
    } finally {
      setLoading(false)
    }
  }, [hasMore, loading, page])

  const openDropdown = useCallback(() => {
    setDropdownOpen(true)
    fetchUnread()
    fetchFirstPage()
  }, [fetchUnread, fetchFirstPage])

  const closeDropdown = useCallback(() => {
    setDropdownOpen(false)
  }, [])

  return (
    <NotificationsContext.Provider
      value={{
        items,
        totalUnread,
        page,
        hasMore,
        loading,
        connected,
        dropdownOpen,
        markRead,
        markAllRead,
        openNotification,
        loadMore,
        openDropdown,
        closeDropdown,
      }}
    >
      {children}
    </NotificationsContext.Provider>
  )
}

export function useNotifications() {
  const ctx = useContext(NotificationsContext)
  if (!ctx) throw new Error('useNotifications must be used inside NotificationsProvider')
  return ctx
}