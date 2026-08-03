'use client'

import { useRef, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Bell, CheckCheck, Loader2, Inbox } from 'lucide-react'
import { useNotifications } from '@/lib/notifications'
import { cn } from '@/lib/utils'

function formatTime(dateStr) {
  if (!dateStr) return ''
  const d = new Date(dateStr)
  const now = new Date()
  const diffMs = now - d
  const diffMin = Math.floor(diffMs / 60000)
  if (diffMin < 1) return 'Just now'
  if (diffMin < 60) return `${diffMin}m ago`
  const diffHrs = Math.floor(diffMin / 60)
  if (diffHrs < 24) return `${diffHrs}h ago`
  const diffDays = Math.floor(diffHrs / 24)
  if (diffDays === 1) return 'Yesterday'
  if (diffDays < 7) return `${diffDays}d ago`
  return d.toLocaleDateString([], { month: 'short', day: 'numeric' })
}

function NotificationItem({ notification, onOpen }) {
  return (
    <button
      onClick={() => onOpen(notification)}
      className={cn(
        'w-full text-left px-3 py-3 rounded-lg transition-colors duration-150 flex items-start gap-3',
        notification.is_read
          ? 'hover:bg-accent/60'
          : 'bg-primary/5 hover:bg-primary/10'
      )}
    >
      <span
        className={cn(
          'mt-1.5 w-2 h-2 rounded-full flex-shrink-0',
          notification.is_read ? 'bg-transparent' : 'bg-primary'
        )}
      />
      <span className="flex-1 min-w-0">
        <span className={cn('block text-sm leading-snug', notification.is_read ? 'text-muted-foreground' : 'text-foreground font-medium')}>
          {notification.title}
        </span>
        {notification.body && (
          <span className="block text-xs text-muted-foreground mt-0.5 line-clamp-2 break-words">
            {notification.body}
          </span>
        )}
        <span className="block text-[10px] text-muted-foreground/70 mt-1">
          {formatTime(notification.created_at)}
        </span>
      </span>
    </button>
  )
}

export default function NotificationDropdown() {
  const {
    items,
    totalUnread,
    hasMore,
    loading,
    dropdownOpen,
    markAllRead,
    openNotification,
    loadMore,
    openDropdown,
    closeDropdown,
  } = useNotifications()

  const ref = useRef(null)

  useEffect(() => {
    if (!dropdownOpen) return
    const handleClickOutside = (e) => {
      if (ref.current && !ref.current.contains(e.target)) closeDropdown()
    }
    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [dropdownOpen, closeDropdown])

  return (
    <div ref={ref} className="relative">
      <button
        onClick={() => (dropdownOpen ? closeDropdown() : openDropdown())}
        className="relative p-2 rounded-lg text-muted-foreground hover:text-foreground hover:bg-accent transition-all duration-200"
        aria-label={`${totalUnread} unread notifications`}
        aria-expanded={dropdownOpen}
      >
        <Bell className="w-5 h-5" />
        {totalUnread > 0 && (
          <span className="absolute -top-0.5 -right-0.5 min-w-[16px] h-4 flex items-center justify-center px-1 rounded-full bg-red-500 text-[9px] font-bold text-white leading-none">
            {totalUnread > 9 ? '9+' : totalUnread}
          </span>
        )}
        <span className="sr-only">{totalUnread} unread notifications</span>
      </button>

      <AnimatePresence>
        {dropdownOpen && (
          <motion.div
            initial={{ opacity: 0, y: 8, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 8, scale: 0.96 }}
            transition={{ duration: 0.15 }}
            className="absolute right-0 top-full mt-2 w-[360px] max-w-[85vw] rounded-xl border border-border bg-popover shadow-elevated z-50 overflow-hidden"
          >
            <div className="flex items-center justify-between px-4 py-3 border-b border-border bg-card/50">
              <p className="text-sm font-semibold text-foreground">Notifications</p>
              <button
                onClick={markAllRead}
                disabled={totalUnread === 0}
                className="inline-flex items-center gap-1.5 text-xs text-primary hover:text-primary/80 disabled:opacity-40 disabled:cursor-not-allowed transition-colors font-medium"
              >
                <CheckCheck className="w-3.5 h-3.5" />
                Mark all read
              </button>
            </div>

            <div className="max-h-[380px] overflow-y-auto p-1.5">
              {loading && items.length === 0 ? (
                <div className="flex items-center justify-center py-12">
                  <Loader2 className="w-5 h-5 animate-spin text-muted-foreground" />
                </div>
              ) : items.length === 0 ? (
                <div className="flex flex-col items-center py-12 px-4 text-center">
                  <Inbox className="w-8 h-8 text-muted-foreground/30 mb-2" />
                  <p className="text-sm text-muted-foreground">No notifications yet</p>
                </div>
              ) : (
                <div className="space-y-1">
                  {items.map((n) => (
                    <NotificationItem key={n.id} notification={n} onOpen={openNotification} />
                  ))}
                </div>
              )}
            </div>

            {items.length > 0 && hasMore && (
              <div className="px-3 py-2 border-t border-border bg-card/50">
                <button
                  onClick={loadMore}
                  disabled={loading}
                  className="w-full py-1.5 text-xs text-primary hover:text-primary/80 font-medium disabled:opacity-50 inline-flex items-center justify-center gap-1.5"
                >
                  {loading && <Loader2 className="w-3 h-3 animate-spin" />}
                  Load more
                </button>
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}