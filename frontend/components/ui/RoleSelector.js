'use client'

import { motion } from 'framer-motion'
import { GraduationCap, ClipboardList, Users, Info } from 'lucide-react'
import { cn } from '@/lib/utils'

const publicRoles = [
  {
    id: 'student',
    label: 'Student Candidate',
    icon: GraduationCap,
    description: 'Post-HSC or Diploma engineering applicant',
  },
  {
    id: 'mentor',
    label: 'Faculty Mentor',
    icon: Users,
    description: 'Assigned document review & candidate guidance',
  },
  {
    id: 'department_coordinator',
    label: 'Department Coordinator',
    icon: ClipboardList,
    description: 'Branch-level scrutiny & interview scheduling',
  },
]

export default function RoleSelector({ selected, onChange, compact }) {
  return (
    <div className="space-y-3">
      <div className={cn('grid gap-2.5', compact ? 'grid-cols-3' : 'grid-cols-1')}>
        {publicRoles.map((role) => {
          const Icon = role.icon
          const isSelected = selected === role.id
          return (
            <motion.button
              key={role.id}
              type="button"
              onClick={() => onChange(role.id)}
              className={cn(
                'relative flex items-center gap-3 p-3.5 rounded-xl border text-left transition-all duration-150',
                isSelected
                  ? 'border-primary bg-primary/5 text-foreground ring-1 ring-primary/20 shadow-sm'
                  : 'border-border bg-card text-card-foreground hover:border-primary/40 hover:bg-muted/40'
              )}
            >
              <div
                className={cn(
                  'w-9 h-9 rounded-lg flex items-center justify-center shrink-0 transition-colors',
                  isSelected
                    ? 'bg-primary text-primary-foreground'
                    : 'bg-muted text-muted-foreground'
                )}
              >
                <Icon className="w-4 h-4" />
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between">
                  <p className={cn('text-sm font-semibold', isSelected ? 'text-primary' : 'text-foreground')}>
                    {role.label}
                  </p>
                  {isSelected && (
                    <span className="w-2 h-2 rounded-full bg-primary shrink-0" />
                  )}
                </div>
                {!compact && (
                  <p className="text-xs text-muted-foreground mt-0.5">{role.description}</p>
                )}
              </div>
            </motion.button>
          )
        })}
      </div>

      <div className="flex items-start gap-2 p-2.5 rounded-lg bg-muted/50 border border-border text-[11px] text-muted-foreground">
        <Info className="w-3.5 h-3.5 text-muted-foreground shrink-0 mt-0.5" />
        <span>
          Verification Admin and System Admin accounts are provisioned by institution management and cannot be self-registered.
        </span>
      </div>
    </div>
  )
}
