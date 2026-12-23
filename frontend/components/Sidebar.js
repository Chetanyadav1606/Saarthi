'use client'

import { usePathname } from 'next/navigation'
import Link from 'next/link'
import { ChevronsLeft, ChevronsRight } from 'lucide-react'
import { useAuth } from '@/lib/auth'
import { useApi, CACHE_KEYS } from '@/lib/api'
import { useSidebar } from '@/lib/sidebar-context'
import { ROLE_LABELS, isRouteAuthorized } from '@/lib/roles'
import { NAV_CONFIG, activeItem } from '@/lib/nav'
import { cn } from '@/lib/utils'

const POLL = { refreshInterval: 15000 }

function useBadges(role, pathname) {
  const hasMessages = isRouteAuthorized(role, '/messages')
  const { data: unread } = useApi(hasMessages ? CACHE_KEYS.unreadMessagesCount : null, POLL)
  const { data: queue } = useApi(role === 'admin' ? CACHE_KEYS.verificationQueueCount : null, POLL)
  return {
    unread: pathname === '/messages' ? 0 : unread?.total_unread || 0,
    queue: queue?.count || 0,
  }
}

/** `mobile` renders the drawer version, which is never collapsed. */
export default function Sidebar({ mobile = false }) {
  const pathname = usePathname()
  const { user } = useAuth()
  const sidebar = useSidebar()
  const collapsed = !mobile && sidebar.collapsed
  const role = user?.role || 'student'
  const badges = useBadges(role, pathname)
  const current = activeItem(role, pathname)?.href

  return (
    <aside className="flex h-full w-full flex-col bg-sidebar text-sidebar-foreground">
      <div className={cn('flex h-16 shrink-0 items-center gap-3', collapsed ? 'justify-center' : 'px-5')}>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/saarthi-icon.svg" alt="" className="h-9 w-9 rounded-lg" />
        {!collapsed && (
          <div className="min-w-0 leading-tight">
            <p className="font-display text-lg font-bold">Saarthi</p>
            <p className="truncate text-xs text-sidebar-muted">{ROLE_LABELS[role]}</p>
          </div>
        )}
      </div>

      <nav aria-label="Main" className="flex-1 overflow-y-auto scrollbar-hide px-3 py-3">
        {(NAV_CONFIG[role] || []).map((section, i) => (
          <div key={section.group || 'main'} className={cn(i > 0 && (collapsed ? 'mt-3 border-t border-sidebar-border pt-3' : 'mt-6'))}>
            {section.group && !collapsed && (
              <h2 className="mb-1 px-3 font-sans text-xs font-medium text-sidebar-muted">{section.group}</h2>
            )}
            <ul className="space-y-0.5">
              {section.items.map(({ href, label, icon: Icon, badge }) => {
                const active = href === current
                const count = badges[badge] || 0
                const shown = count > 99 ? '99+' : count
                return (
                  <li key={href}>
                    <Link
                      href={href}
                      onClick={sidebar.closeMobile}
                      title={collapsed ? label : undefined}
                      aria-label={count ? `${label}, ${count} waiting` : label}
                      aria-current={active ? 'page' : undefined}
                      className={cn(
                        'relative flex min-h-[44px] items-center gap-3 rounded-lg text-[15px] transition-colors focus-visible:ring-highlight focus-visible:ring-offset-0 md:min-h-[40px]',
                        collapsed ? 'justify-center' : 'px-3',
                        active
                          ? 'bg-sidebar-accent font-semibold text-sidebar-foreground'
                          : 'text-sidebar-foreground/80 hover:bg-sidebar-accent/60 hover:text-sidebar-foreground'
                      )}
                    >
                      <Icon aria-hidden="true" className={cn('h-5 w-5 shrink-0', active && 'text-highlight')} />
                      {!collapsed && <span className="flex-1 truncate">{label}</span>}
                      {count > 0 && (collapsed
                        ? <span className="absolute right-2 top-1.5 h-2 w-2 rounded-full bg-highlight" />
                        : <span className="rounded-full bg-highlight px-2 text-xs font-semibold leading-5 text-highlight-foreground tabular-nums">{shown}</span>
                      )}
                    </Link>
                  </li>
                )
              })}
            </ul>
          </div>
        ))}
      </nav>

      {!mobile && (
        <button
          type="button"
          onClick={sidebar.toggleCollapsed}
          aria-label={collapsed ? 'Expand menu' : 'Collapse menu'}
          className={cn(
            'm-3 flex h-10 items-center gap-3 rounded-lg text-sm text-sidebar-muted transition-colors hover:bg-sidebar-accent/60 hover:text-sidebar-foreground focus-visible:ring-highlight focus-visible:ring-offset-0',
            collapsed ? 'justify-center' : 'px-3'
          )}
        >
          {collapsed ? <ChevronsRight className="h-5 w-5" /> : <><ChevronsLeft className="h-5 w-5" /> Collapse</>}
        </button>
      )}
    </aside>
  )
}
