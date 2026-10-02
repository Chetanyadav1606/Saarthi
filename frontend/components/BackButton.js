'use client'

import { useRouter } from 'next/navigation'
import { ArrowLeft } from 'lucide-react'
import { cn } from '@/lib/utils'

/**
 * Universal back button component.
 * Renders a styled back arrow that navigates to the previous page or a specified fallback.
 */
export default function BackButton({ fallback, className, label }) {
  const router = useRouter()

  const handleBack = () => {
    if (fallback) {
      router.push(fallback)
    } else if (typeof window !== 'undefined' && window.history.length > 1) {
      router.back()
    } else {
      router.push('/')
    }
  }

  return (
    <button
      onClick={handleBack}
      className={cn(
        'inline-flex items-center gap-1.5 px-2 py-1.5 -ml-2 rounded-lg',
        'text-muted-foreground hover:text-foreground hover:bg-accent',
        'transition-all duration-200 group',
        className
      )}
      aria-label={label || 'Go back'}
    >
      <ArrowLeft className="w-4 h-4 transition-transform group-hover:-translate-x-0.5" />
      {label && <span className="text-sm font-medium">{label}</span>}
    </button>
  )
}
