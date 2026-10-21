'use client'

import React from 'react'
import { CheckCircle } from 'lucide-react'

export default function StepIndicator({ steps, current, onStepClick, allDocsExtracted }) {
  return (
    <div className="relative">
      <div className="flex items-center justify-between bg-card border border-border rounded-2xl p-2 gap-1">
        {steps.map((step) => {
          const isActive = current === step.id
          const isCompleted = current > step.id
          const isClickable = step.id <= current || (step.id === 2 && allDocsExtracted)
          const Icon = step.icon

          return (
            <button
              key={step.id}
              onClick={() => isClickable && onStepClick(step.id)}
              disabled={!isClickable}
              className={`
                flex-1 flex items-center gap-2.5 px-4 py-3 rounded-xl transition-all duration-300
                ${isActive
                  ? 'bg-gradient-to-r from-indigo-500 to-purple-500 text-white shadow-lg shadow-indigo-500/25'
                  : isCompleted
                    ? 'bg-emerald-50 dark:bg-emerald-500/10 text-emerald-700 dark:text-emerald-400'
                    : 'text-muted-foreground hover:bg-accent/50'}
                ${!isClickable ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'}
              `}
            >
              <div className={`
                h-8 w-8 rounded-lg flex items-center justify-center flex-shrink-0
                ${isActive ? 'bg-white/20' : isCompleted ? 'bg-emerald-200/50 dark:bg-emerald-500/20' : 'bg-accent'}
              `}>
                {isCompleted ? (
                  <CheckCircle className="w-4 h-4" />
                ) : (
                  <Icon className="w-4 h-4" />
                )}
              </div>
              <div className="text-left min-w-0">
                <p className="text-xs font-bold tracking-tight truncate">Step {step.id}</p>
                <p className={`text-[10px] truncate ${isActive ? 'text-white/80' : 'text-muted-foreground'}`}>
                  {step.label}
                </p>
              </div>
            </button>
          )
        })}
      </div>
    </div>
  )
}
