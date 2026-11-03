'use client'

import { useState, useEffect, useCallback, Suspense } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import { admin as adminApi } from '@/lib/api'
import AppShell from '@/components/AppShell'
import { withAdminRoute } from '@/lib/protected-route'
import { Card, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { motion } from 'framer-motion'
import {
  Search, Users, Eye, FileText, ChevronRight, GraduationCap, RefreshCw
} from 'lucide-react'

const STATUS_CONFIG = {
  not_applied: { label: 'Not Applied', color: 'bg-muted text-muted-foreground border-border', dot: 'bg-muted-foreground' },
  applied: { label: 'Applied', color: 'bg-primary/10 text-primary border-primary/20', dot: 'bg-primary' },
  documents_uploaded: { label: 'Docs Uploaded', color: 'bg-amber-500/10 text-amber-700 dark:text-amber-400 border-amber-500/20', dot: 'bg-amber-500' },
  documents_verified: { label: 'Verified', color: 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border-emerald-500/20', dot: 'bg-emerald-600' },
  approved: { label: 'Approved', color: 'bg-emerald-500/20 text-emerald-800 dark:text-emerald-300 border-emerald-500/30', dot: 'bg-emerald-700' },
  rejected: { label: 'Defect / Rejected', color: 'bg-destructive/10 text-destructive border-destructive/20', dot: 'bg-destructive' },
  enrolled: { label: 'Officially Enrolled', color: 'bg-slate-900/10 dark:bg-slate-100/10 text-foreground border-border', dot: 'bg-foreground' },
}

const container = {
  hidden: { opacity: 0 },
  show: { opacity: 1, transition: { staggerChildren: 0.04 } }
}
const fadeUp = {
  hidden: { opacity: 0, y: 12 },
  show: { opacity: 1, y: 0 }
}

function AdminApplicationsPage() {
  return (
    <AppShell>
      <Suspense fallback={<div className="p-8 text-center text-sm text-muted-foreground">Loading applications ledger...</div>}>
        <AdminApplicationsContent />
      </Suspense>
    </AppShell>
  )
}

function AdminApplicationsContent() {
  const router = useRouter()
  const searchParams = useSearchParams()
  const [applications, setApplications] = useState([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  
  // Initialize from searchParams
  const initialStatus = searchParams.get('status') || ''
  const [statusFilter, setStatusFilter] = useState(initialStatus)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const data = await adminApi.applications({ status: statusFilter || undefined })
      setApplications(data || [])
    } catch (e) {
      console.error('Failed to load applications', e)
    } finally {
      setLoading(false)
    }
  }, [statusFilter])

  useEffect(() => { 
    load() // eslint-disable-line react-hooks/set-state-in-effect
  }, [load])

  const filtered = search
    ? applications.filter(a =>
        (a.full_name || '').toLowerCase().includes(search.toLowerCase()) ||
        (a.email || '').toLowerCase().includes(search.toLowerCase()) ||
        (a.program_choice || '').toLowerCase().includes(search.toLowerCase()) ||
        (a.admission_id || '').toLowerCase().includes(search.toLowerCase())
      )
    : applications

  const statusCounts = applications.reduce((acc, a) => {
    acc[a.admission_status] = (acc[a.admission_status] || 0) + 1
    return acc
  }, {})

  return (
    <motion.div variants={container} initial="hidden" animate="show" className="space-y-6">
      {/* Header */}
      <motion.div variants={fadeUp} className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-border/60">
        <div>
          <div className="flex items-center gap-2.5 mb-1">
            <div className="h-8 w-8 rounded-lg bg-primary flex items-center justify-center shadow-sm">
              <GraduationCap className="w-4 h-4 text-primary-foreground" />
            </div>
            <h1 className="text-2xl sm:text-3xl font-display font-bold tracking-tight text-foreground">
              Candidate Admission Applications Ledger
            </h1>
          </div>
          <p className="text-sm text-muted-foreground font-sans">
            Review, scrutinize, and track applicant dossier status across Centralized Admission Process (CAP) rounds
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant="secondary" className="gap-1.5 px-3 py-1 font-mono text-xs">
            <Users className="w-3 h-3 text-muted-foreground" /> {applications.length} Records
          </Badge>
          <Button variant="outline" size="sm" onClick={load} className="h-9">
            <RefreshCw className="w-3.5 h-3.5 mr-1.5" /> Refresh
          </Button>
        </div>
      </motion.div>

      {/* Status Filter Pills */}
      <motion.div variants={fadeUp} className="flex flex-wrap gap-2">
        <button
          onClick={() => setStatusFilter('')}
          className={`px-3 py-1.5 rounded-full text-xs font-medium border transition-all ${
            !statusFilter ? 'bg-primary text-primary-foreground border-primary shadow-xs font-semibold' : 'bg-card border-border text-muted-foreground hover:bg-accent/40 hover:text-foreground'
          }`}
        >
          All Dossiers ({applications.length})
        </button>
        {Object.entries(STATUS_CONFIG).map(([key, cfg]) => {
          const count = statusCounts[key] || 0
          if (count === 0 && key !== 'applied') return null
          return (
            <button
              key={key}
              onClick={() => setStatusFilter(statusFilter === key ? '' : key)}
              className={`px-3 py-1.5 rounded-full text-xs font-medium border transition-all flex items-center gap-1.5 ${
                statusFilter === key ? 'bg-primary text-primary-foreground border-primary shadow-xs font-semibold' : 'bg-card border-border text-muted-foreground hover:bg-accent/40 hover:text-foreground'
              }`}
            >
              <span className={`w-1.5 h-1.5 rounded-full ${cfg.dot}`} />
              {cfg.label} ({count})
            </button>
          )
        })}
      </motion.div>

      {/* Search */}
      <motion.div variants={fadeUp} className="relative max-w-md">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
        <input
          placeholder="Search by candidate name, email, or program..."
          value={search}
          onChange={e => setSearch(e.target.value)}
          className="w-full h-10 pl-9 pr-4 rounded-xl border border-input bg-background text-xs focus:outline-none focus:ring-2 focus:ring-ring/30 transition-all shadow-2xs"
        />
      </motion.div>

      {/* Applications Table */}
      {loading ? (
        <div className="space-y-3">
          {[...Array(5)].map((_, i) => <Skeleton key={i} className="h-16 rounded-xl" />)}
        </div>
      ) : filtered.length === 0 ? (
        <motion.div variants={fadeUp} className="flex flex-col items-center justify-center py-16 text-center">
          <div className="w-16 h-16 rounded-2xl bg-accent flex items-center justify-center mb-4">
            <FileText className="w-8 h-8 text-muted-foreground" />
          </div>
          <h3 className="text-lg font-semibold text-foreground mb-1">No applications found</h3>
          <p className="text-sm text-muted-foreground">No applications match your current filters</p>
        </motion.div>
      ) : (
        <>
          {/* Mobile card list */}
          <motion.div variants={fadeUp} className="md:hidden space-y-3">
            {filtered.map((app) => {
              const status = STATUS_CONFIG[app.admission_status] || STATUS_CONFIG.not_applied
              return (
                <Card key={app.id} className="cursor-pointer hover:bg-accent/40 border-border shadow-xs transition-colors" onClick={() => router.push(`/admin/applications/${app.id}`)}>
                  <CardContent className="p-4">
                    <div className="flex items-center gap-3 mb-3">
                      <div className="w-9 h-9 rounded-xl bg-primary/10 border border-primary/20 flex items-center justify-center text-primary text-xs font-bold font-mono flex-shrink-0">
                        {(app.full_name || '?')[0].toUpperCase()}
                      </div>
                      <div className="min-w-0 flex-1">
                        <p className="text-xs font-semibold text-foreground truncate">{app.full_name || 'Candidate'}</p>
                        <p className="text-[11px] text-muted-foreground truncate">{app.email}</p>
                        {app.admission_id && <p className="text-[10px] text-muted-foreground font-mono mt-0.5">CAP ID: {app.admission_id}</p>}
                      </div>
                      <ChevronRight className="w-4 h-4 text-muted-foreground flex-shrink-0" />
                    </div>
                    <div className="flex items-center justify-between text-xs">
                      <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-medium border ${status.color}`}>
                        <span className={`w-1.5 h-1.5 rounded-full ${status.dot}`} />
                        {status.label}
                      </span>
                      <div className="flex items-center gap-2">
                        <div className="w-16 h-1.5 rounded-full bg-muted overflow-hidden">
                          <div className="h-full rounded-full bg-primary transition-all" style={{ width: `${app.pipeline_percent || 0}%` }} />
                        </div>
                        <span className="text-[11px] font-mono text-muted-foreground">{app.pipeline_percent || 0}%</span>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              )
            })}
          </motion.div>

          {/* Desktop table */}
          <motion.div variants={fadeUp} className="hidden md:block">
            <Card className="border-border shadow-xs">
              <CardContent className="p-0">
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-border bg-muted/40">
                        <th className="text-left py-3 px-4 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">Candidate Dossier</th>
                        <th className="text-left py-3 px-4 font-mono text-[10px] uppercase tracking-wider text-muted-foreground hidden lg:table-cell">Program Choice</th>
                        <th className="text-left py-3 px-4 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">CAP Status</th>
                        <th className="text-left py-3 px-4 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">Progression</th>
                        <th className="text-left py-3 px-4 font-mono text-[10px] uppercase tracking-wider text-muted-foreground hidden lg:table-cell">Dossier Files</th>
                        <th className="text-right py-3 px-4 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {filtered.map((app, idx) => {
                        const status = STATUS_CONFIG[app.admission_status] || STATUS_CONFIG.not_applied
                        return (
                          <motion.tr
                            key={app.id}
                            initial={{ opacity: 0 }}
                            animate={{ opacity: 1 }}
                            transition={{ delay: idx * 0.02 }}
                            className="border-b border-border/40 hover:bg-accent/40 transition-colors cursor-pointer"
                            onClick={() => router.push(`/admin/applications/${app.id}`)}
                          >
                            <td className="py-3 px-4">
                              <div className="flex items-center gap-3">
                                <div className="w-9 h-9 rounded-xl bg-primary/10 border border-primary/20 flex items-center justify-center text-primary text-xs font-bold font-mono flex-shrink-0">
                                  {(app.full_name || '?')[0].toUpperCase()}
                                </div>
                                <div className="min-w-0">
                                  <p className="text-xs font-semibold text-foreground truncate">{app.full_name || 'Candidate'}</p>
                                  <div className="flex items-center gap-2 mt-0.5">
                                    <span className="text-[11px] text-muted-foreground truncate">{app.email}</span>
                                    {app.admission_id && (
                                      <span className="text-[10px] px-1 py-0.2 rounded bg-muted font-mono text-muted-foreground/80 flex-shrink-0">
                                        {app.admission_id}
                                      </span>
                                    )}
                                  </div>
                                </div>
                              </div>
                            </td>
                            <td className="py-3 px-4 hidden lg:table-cell">
                              <span className="text-xs font-medium text-foreground">{app.program_choice || 'General B.Tech'}</span>
                            </td>
                            <td className="py-3 px-4">
                              <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium border ${status.color}`}>
                                <span className={`w-1.5 h-1.5 rounded-full ${status.dot}`} />
                                {status.label}
                              </span>
                            </td>
                            <td className="py-3 px-4">
                              <div className="flex items-center gap-2">
                                <div className="w-16 h-1.5 rounded-full bg-muted overflow-hidden">
                                  <div className="h-full rounded-full bg-primary transition-all" style={{ width: `${app.pipeline_percent || 0}%` }} />
                                </div>
                                <span className="text-[11px] font-mono text-muted-foreground">{app.pipeline_percent || 0}%</span>
                              </div>
                            </td>
                            <td className="py-3 px-4 hidden lg:table-cell">
                              <span className="text-xs font-mono text-muted-foreground">{app.document_count || 0} docs</span>
                            </td>
                            <td className="py-3 px-4 text-right">
                              <Button variant="ghost" size="sm" className="h-8 gap-1.5 text-xs font-semibold" onClick={(e) => { e.stopPropagation(); router.push(`/admin/applications/${app.id}`) }}>
                                <Eye className="w-3.5 h-3.5" /> Scrutinize
                              </Button>
                            </td>
                          </motion.tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>
          </motion.div>
        </>
      )}
    </motion.div>
  )
}

export default withAdminRoute(AdminApplicationsPage)
