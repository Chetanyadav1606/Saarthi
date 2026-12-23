'use client'

import { AlertCircle, Loader2, Search } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { statusInfo } from '@/lib/status'
import { cn } from '@/lib/utils'

/** The heading of every signed-in page. */
export function PageHeader({ title, description, children }) {
  return (
    <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">{title}</h1>
        {description && <p className="mt-1 max-w-[70ch] text-muted-foreground">{description}</p>}
      </div>
      {children && <div className="flex shrink-0 flex-wrap items-center gap-2">{children}</div>}
    </div>
  )
}

export function StatusBadge({ status, className }) {
  const { label, variant } = statusInfo(status)
  return <Badge variant={variant} className={cn('whitespace-nowrap', className)}>{label}</Badge>
}

export function Panel({ title, action, className, children }) {
  return (
    <section className={cn('rounded-xl border border-border bg-card', className)}>
      {title && (
        <div className="flex items-center justify-between gap-3 px-5 pt-5">
          <h2 className="text-lg font-semibold">{title}</h2>
          {action}
        </div>
      )}
      <div className="p-5">{children}</div>
    </section>
  )
}

export function EmptyState({ title, children, action }) {
  return (
    <div className="px-4 py-12 text-center">
      <p className="font-medium">{title}</p>
      {children && <p className="mx-auto mt-1 max-w-[50ch] text-muted-foreground">{children}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function ErrorState({ message, onRetry }) {
  return (
    <div role="alert" className="flex flex-wrap items-center gap-3 rounded-xl border border-destructive/25 bg-destructive/5 p-4">
      <AlertCircle className="h-5 w-5 shrink-0 text-destructive" />
      <p className="flex-1">{message}</p>
      {onRetry && <Button variant="outline" size="sm" onClick={onRetry}>Try again</Button>}
    </div>
  )
}

export function ListSkeleton({ rows = 6 }) {
  return (
    <div role="status" aria-label="Loading" className="space-y-2">
      {Array.from({ length: rows }, (_, i) => <Skeleton key={i} className="h-14 rounded-lg" />)}
    </div>
  )
}

export function SearchField({ label, value, onChange, className }) {
  return (
    <div className={cn('relative w-full sm:w-80', className)}>
      <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
      <input
        type="search"
        aria-label={label}
        placeholder={label}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="h-11 w-full rounded-lg border border-input bg-card pl-9 pr-3 text-base placeholder:text-muted-foreground sm:h-10 sm:text-sm"
      />
    </div>
  )
}

/** Single-choice filter row; scrolls sideways on phones. */
export function FilterTabs({ label, value, onChange, options }) {
  return (
    <div role="group" aria-label={label} className="scrollbar-hide -mx-1 flex gap-1 overflow-x-auto p-1">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          aria-pressed={value === o.value}
          onClick={() => onChange(o.value)}
          className={cn(
            'min-h-[40px] shrink-0 rounded-lg px-3 text-sm font-medium transition-colors',
            value === o.value ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-accent hover:text-foreground'
          )}
        >
          {o.label}{o.count != null && <span className="ml-1.5 tabular-nums opacity-80">{o.count}</span>}
        </button>
      ))}
    </div>
  )
}

export function LoadMore({ list }) {
  if (!list.more || !list.items.length) return null
  return (
    <div className="flex justify-center p-4">
      <Button variant="outline" onClick={list.loadMore} disabled={list.loading}>
        {list.loading && <Loader2 className="mr-2 h-4 w-4 animate-spin" />} Show more
      </Button>
    </div>
  )
}

/** A row of plain figures. Each item: { label, value, href? }. */
export function Figures({ items }) {
  return (
    <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-border bg-border lg:grid-cols-4">
      {items.map(({ label, value }) => (
        <div key={label} className="bg-card px-5 py-4">
          <dt className="text-sm text-muted-foreground">{label}</dt>
          <dd className="mt-1 font-display text-3xl font-bold tabular-nums">{value ?? '–'}</dd>
        </div>
      ))}
    </dl>
  )
}

/** The one thing to do next. The only place the marigold accent fills a block. */
export function NextStep({ title, children, action }) {
  return (
    <section aria-label="Next step" className="flex flex-col gap-4 rounded-xl bg-highlight p-5 text-highlight-foreground sm:flex-row sm:items-center sm:p-6">
      <div className="flex-1">
        <h2 className="text-xl font-bold">{title}</h2>
        {children && <p className="mt-1 max-w-[65ch]">{children}</p>}
      </div>
      {action}
    </section>
  )
}

export const nextStepButton = 'inline-flex min-h-[44px] shrink-0 items-center justify-center gap-2 rounded-lg bg-highlight-foreground px-5 font-semibold text-highlight hover:opacity-90 focus-visible:ring-highlight-foreground'
