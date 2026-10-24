'use client'

import { createContext, useContext, useState, useCallback } from 'react'
import { X, CheckCircle, AlertCircle, Info } from 'lucide-react'

const ToastContext = createContext(null)

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([])

  const addToast = useCallback((message, type = 'info', duration = 4000) => {
    const toast =
      typeof message === 'object' && message !== null
        ? { ...message, type: message.type || type, duration: message.duration || duration }
        : { message, type, duration }
    const id = toast.id != null ? toast.id : Date.now()
    setToasts((prev) => [...prev, { ...toast, id }])
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id))
    }, toast.duration || duration)
  }, [])

  const removeToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id))
  }, [])

  return (
    <ToastContext.Provider value={{ addToast }}>
      {children}
      <div className="fixed top-4 right-4 z-[9999] flex flex-col gap-3 max-w-sm w-full pointer-events-none">
        {toasts.map((toast) => (
          <ToastItem key={toast.id} toast={toast} onDismiss={() => removeToast(toast.id)} />
        ))}
      </div>
    </ToastContext.Provider>
  )
}

function ToastItem({ toast, onDismiss }) {
  const icons = {
    success: <CheckCircle size={18} className="text-emerald-400" />,
    error: <AlertCircle size={18} className="text-red-400" />,
    info: <Info size={18} className="text-indigo-400" />,
  }

  const borders = {
    success: 'border-emerald-500/30',
    error: 'border-red-500/30',
    info: 'border-indigo-500/30',
  }

  const bg = {
    success: 'bg-emerald-500/10',
    error: 'bg-red-500/10',
    info: 'bg-indigo-500/10',
  }

  const hasAction = typeof toast.onClick === 'function'

  return (
    <div
      onClick={hasAction ? () => toast.onClick() : undefined}
      className={`pointer-events-auto flex items-start gap-3 p-4 rounded-xl border ${borders[toast.type]} ${bg[toast.type]} backdrop-blur-xl shadow-lg transition-all duration-200 animate-in fade-in slide-in-from-right-8 zoom-in-95 ${hasAction ? 'cursor-pointer' : ''}`}
    >
      <span className="mt-0.5">{icons[toast.type]}</span>
      <div className="flex-1 min-w-0">
        {toast.title && (
          <p className="text-sm text-foreground font-semibold leading-tight">{toast.title}</p>
        )}
        <p className="text-sm text-foreground font-medium break-words">{toast.message}</p>
      </div>
      <button
        onClick={(e) => {
          e.stopPropagation()
          onDismiss()
        }}
        className="text-muted-foreground hover:text-foreground transition-colors flex-shrink-0"
      >
        <X size={16} />
      </button>
    </div>
  )
}

export function useToast() {
  const ctx = useContext(ToastContext)
  if (!ctx) throw new Error('useToast must be used within ToastProvider')
  return ctx
}