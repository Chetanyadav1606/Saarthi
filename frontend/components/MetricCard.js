// components/MetricCard.js

import { cn } from '@/lib/utils'

const colorMap = {
  // Institutional semantic tokens
  primary: 'bg-primary/10 text-primary border-primary/20',
  verified: 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20',
  flag: 'bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20',
  destructive: 'bg-destructive/10 text-destructive border-destructive/20',
  slate: 'bg-muted text-muted-foreground border-border',
  muted: 'bg-muted text-muted-foreground border-border',

  // Legacy mappings for backward compatibility
  indigo: 'bg-primary/10 text-primary border-primary/20',
  blue: 'bg-primary/10 text-primary border-primary/20',
  purple: 'bg-primary/10 text-primary border-primary/20',
  emerald: 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20',
  amber: 'bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20',
  rose: 'bg-destructive/10 text-destructive border-destructive/20',
}

export function MetricCard({
  label,
  value,
  icon: Icon,
  color = 'primary',
  change,
  delay = 0,
  onClick,
  className,
}) {
  const iconColorClasses = colorMap[color] || colorMap.primary
  const interactiveStyles = onClick ? 'cursor-pointer hover:border-primary/40 hover:bg-muted/20' : ''

  return (
    <div
      className={cn(
        'bg-card text-card-foreground border border-border rounded-xl p-5 shadow-sm transition-colors duration-150',
        interactiveStyles,
        className
      )}
      style={delay ? { animationDelay: `${delay * 1000}ms` } : undefined}
      onClick={onClick}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="space-y-1.5 min-w-0">
          <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider truncate">
            {label}
          </p>
          <p className="text-2xl font-display font-extrabold text-foreground tracking-tight">
            {value}
          </p>
          {change && <p className="text-xs text-muted-foreground truncate">{change}</p>}
        </div>
        {Icon && (
          <div
            className={cn(
              'h-10 w-10 rounded-lg flex items-center justify-center shrink-0 border',
              iconColorClasses
            )}
          >
            <Icon className="w-5 h-5" />
          </div>
        )}
      </div>
    </div>
  )
}
