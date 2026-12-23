'use client'

import { useEffect, useMemo, useState } from 'react'
import { useRouter } from 'next/navigation'
import * as Dialog from '@radix-ui/react-dialog'
import { Search, UserRound } from 'lucide-react'
import { admin as adminApi } from '@/lib/api'
import { ACCOUNT_ITEMS, navItems } from '@/lib/nav'
import { cn } from '@/lib/utils'

/** Ctrl+K search: every page the role can open, plus students for admins. */
export default function CommandPalette({ role }) {
  const router = useRouter()
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const [students, setStudents] = useState([])
  const [index, setIndex] = useState(0)

  useEffect(() => {
    const onKey = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setOpen((v) => !v)
      }
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [])

  const q = query.trim().toLowerCase()
  const searchStudents = role === 'admin' && q.length >= 2

  useEffect(() => {
    if (!searchStudents) return
    let stale = false
    const timer = setTimeout(async () => {
      try {
        const res = await adminApi.applications({ search: q })
        const list = Array.isArray(res) ? res : res.applications || res.items || []
        if (!stale) setStudents(list.slice(0, 6))
      } catch {
        if (!stale) setStudents([])
      }
    }, 250)
    return () => { stale = true; clearTimeout(timer) }
  }, [q, searchStudents])

  const results = useMemo(() => {
    const pages = [...navItems(role), ...ACCOUNT_ITEMS]
      .filter((i) => !q || `${i.label} ${i.keywords}`.toLowerCase().includes(q))
      .map((i) => ({ href: i.href, label: i.label, icon: i.icon }))
    const people = searchStudents
      ? students.map((s) => ({
          href: `/admin/applications/${s.user_id || s.id}`,
          label: s.full_name || s.email,
          detail: s.email,
          icon: UserRound,
        }))
      : []
    return [...pages, ...people]
  }, [q, role, searchStudents, students])

  const selected = Math.min(index, Math.max(results.length - 1, 0))

  const change = (next) => {
    setOpen(next)
    if (!next) { setQuery(''); setIndex(0); setStudents([]) }
  }
  const go = (item) => {
    if (!item) return
    change(false)
    router.push(item.href)
  }
  const onKeyDown = (e) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setIndex((selected + 1) % Math.max(results.length, 1)) }
    if (e.key === 'ArrowUp') { e.preventDefault(); setIndex((selected - 1 + results.length) % Math.max(results.length, 1)) }
    if (e.key === 'Enter') { e.preventDefault(); go(results[selected]) }
  }

  const label = role === 'admin' ? 'Search pages and students' : 'Search pages'

  return (
    <Dialog.Root open={open} onOpenChange={change}>
      <Dialog.Trigger asChild>
        <button
          type="button"
          aria-label={label}
          className="flex h-10 w-10 items-center justify-center gap-2 rounded-lg text-sm text-muted-foreground transition-colors hover:text-foreground md:w-64 md:justify-start md:border md:border-input md:bg-card md:px-3"
        >
          <Search className="h-4 w-4 shrink-0" />
          <span className="hidden flex-1 text-left md:inline">Search</span>
          <kbd className="hidden rounded border border-border bg-muted px-1.5 font-sans text-xs md:inline">Ctrl K</kbd>
        </button>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/50" />
        <Dialog.Content
          aria-describedby={undefined}
          className="fixed left-1/2 top-[12vh] z-50 w-[calc(100vw-2rem)] max-w-xl -translate-x-1/2 overflow-hidden rounded-xl border border-border bg-popover text-popover-foreground shadow-modal focus:outline-none"
        >
          <Dialog.Title className="sr-only">{label}</Dialog.Title>
          <div className="flex items-center gap-3 border-b border-border px-4">
            <Search className="h-4 w-4 text-muted-foreground" />
            <input
              autoFocus
              value={query}
              onChange={(e) => { setQuery(e.target.value); setIndex(0) }}
              onKeyDown={onKeyDown}
              placeholder={label}
              role="combobox"
              aria-expanded="true"
              aria-controls="palette-results"
              aria-activedescendant={results.length ? `palette-${selected}` : undefined}
              aria-label={label}
              className="h-14 flex-1 bg-transparent text-base placeholder:text-muted-foreground focus:outline-none focus-visible:ring-0 focus-visible:ring-offset-0"
            />
          </div>
          <ul id="palette-results" role="listbox" aria-label="Results" className="max-h-[50vh] overflow-y-auto p-2">
            {results.map((item, i) => {
              const Icon = item.icon
              return (
                <li
                  key={item.href}
                  id={`palette-${i}`}
                  role="option"
                  aria-selected={i === selected}
                  onMouseMove={() => setIndex(i)}
                  onClick={() => go(item)}
                  className={cn('flex min-h-[44px] cursor-pointer items-center gap-3 rounded-lg px-3', i === selected && 'bg-accent text-accent-foreground')}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span className="truncate">{item.label}</span>
                  {item.detail && <span className="ml-auto truncate text-sm text-muted-foreground">{item.detail}</span>}
                </li>
              )
            })}
            {!results.length && <li className="px-3 py-8 text-center text-muted-foreground">Nothing matches “{query}”.</li>}
          </ul>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
