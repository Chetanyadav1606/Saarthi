'use client'

import { motion } from 'framer-motion'
import { ShieldCheck, FileCheck2, Users } from 'lucide-react'
import { Badge } from '@/components/ui/badge'

const trustPoints = [
  {
    icon: ShieldCheck,
    label: 'Statutory CAP Compliance',
    desc: 'Structured document verification aligned with Maharashtra State CET Cell criteria.',
  },
  {
    icon: FileCheck2,
    label: 'Cross-Document Discrepancy Engine',
    desc: 'Automatic detection of name, birth date, and category variations across statutory records.',
  },
  {
    icon: Users,
    label: 'Two-Step Human Scrutiny',
    desc: 'Faculty mentor review followed by certified administrative verification before FC submission.',
  },
]

export default function AuthLayout({ children, title, subtitle }) {
  return (
    <div className="min-h-screen flex bg-background text-foreground">
      {/* Brand Panel - Left (Institutional Deep Navy) */}
      <div className="hidden lg:flex lg:w-[480px] xl:w-[520px] flex-col relative overflow-hidden bg-[#0F1E36] text-white border-r border-slate-800">
        {/* Subtle architectural grid pattern */}
        <div
          className="pointer-events-none absolute inset-0 opacity-[0.06]"
          style={{
            backgroundImage:
              'linear-gradient(to right, #ffffff 1px, transparent 1px), linear-gradient(to bottom, #ffffff 1px, transparent 1px)',
            backgroundSize: '40px 40px',
          }}
        />

        <div className="relative z-10 flex flex-col h-full p-10 xl:p-12 justify-between">
          {/* Logo & Portal Identity */}
          <div>
            <div className="flex items-center gap-3">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src="/saarthi-icon.svg"
                alt="Saarthi Logo"
                className="w-10 h-10 rounded-xl object-contain shadow-md border border-slate-700"
              />
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-white font-bold text-lg font-display tracking-tight">Saarthi</span>
                  <Badge variant="outline" className="text-[10px] uppercase font-semibold text-emerald-400 border-emerald-500/30 py-0 px-1.5">
                    DTE CAP Portal
                  </Badge>
                </div>
                <p className="text-xs text-slate-400">Autonomous Engineering Verification</p>
              </div>
            </div>
          </div>

          {/* Hero Content */}
          <div className="max-w-md my-auto py-8">
            <h1 className="text-3xl xl:text-4xl font-display font-extrabold text-white leading-tight">
              {title || 'Centralized Admission Verification'}
            </h1>
            <p className="text-slate-300 text-sm mt-3 leading-relaxed">
              {subtitle || 'Guided document scrutiny, mismatch resolution, and certified application assembly for Maharashtra technical education.'}
            </p>

            {/* Institutional Trust Points */}
            <div className="space-y-4 mt-8">
              {trustPoints.map((item) => {
                const Icon = item.icon
                return (
                  <div key={item.label} className="flex items-start gap-3 p-3 rounded-lg bg-slate-900/60 border border-slate-800/80">
                    <div className="w-8 h-8 rounded-lg bg-primary/20 border border-primary/30 flex items-center justify-center shrink-0 mt-0.5">
                      <Icon className="w-4 h-4 text-emerald-400" />
                    </div>
                    <div>
                      <p className="text-xs font-semibold text-white">{item.label}</p>
                      <p className="text-[11px] text-slate-400 leading-snug mt-0.5">{item.desc}</p>
                    </div>
                  </div>
                )
              })}
            </div>
          </div>

          {/* Footer Metadata */}
          <div className="pt-6 border-t border-slate-800/80 flex items-center justify-between text-xs text-slate-400">
            <span>&copy; {new Date().getFullYear()} Saarthi Admissions</span>
            <span className="text-slate-400">DTE CAP & DSE</span>
          </div>
        </div>
      </div>

      {/* Form Panel - Right */}
      <div className="flex-1 flex flex-col justify-center items-center p-4 sm:p-8 relative min-h-screen">
        {/* Mobile Brand Header */}
        <div className="w-full max-w-md lg:hidden mb-6 pb-4 border-b border-border flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/saarthi-icon.svg"
              alt="Saarthi Logo"
              className="w-8 h-8 rounded-lg object-contain shadow-sm border border-border"
            />
            <div>
              <span className="text-sm font-bold text-foreground font-display">Saarthi</span>
              <p className="text-[10px] text-muted-foreground">Maharashtra Engineering Admissions</p>
            </div>
          </div>
          <Badge variant="outline" className="text-[10px] uppercase font-semibold text-primary border-primary/30">
            DTE CAP
          </Badge>
        </div>

        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3 }}
          className="w-full max-w-md relative z-10"
        >
          {children}
        </motion.div>
      </div>
    </div>
  )
}
