'use client'

import { useState, useEffect, Suspense } from 'react'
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
  Search, Filter, Users, Eye, CheckCircle2, XCircle, Clock,
  FileText, ChevronRight, GraduationCap, AlertCircle,
  TrendingUp, Shield, RefreshCw
} from 'lucide-react'

const STATUS_CONFIG = {
  not_applied: { label: 'Not Applied', color: 'bg-accent text-muted-foreground', dot: 'bg-muted-foreground' },
  applied: { label: 'Applied', color: 'bg-blue-100 dark:bg-blue-500/10 text-blue-700 dark:text-blue-400', dot: 'bg-blue-500' },
  documents_uploaded: { label: 'Docs Uploaded', color: 'bg-amber-100 dark:bg-amber-500/10 text-amber-700 dark:text-amber-400', dot: 'bg-amber-500' },
  documents_verified: { label: 'Verified', color: 'bg-indigo-100 dark:bg-indigo-500/10 text-indigo-700 dark:text-indigo-400', dot: 'bg-indigo-500' },
  approved: { label: 'Approved', color: 'bg-emerald-100 dark:bg-emerald-500/10 text-emerald-700 dark:text-emerald-400', dot: 'bg-emerald-500' },
  rejected: { label: 'Rejected', color: 'bg-accent text-destructive', dot: 'bg-destructive' },
  enrolled: { label: 'Enrolled', color: 'bg-purple-100 dark:bg-purple-500/10 text-purple-700 dark:text-purple-400', dot: 'bg-purple-700' },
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
      <Suspense fallback={<div className="p-8 text-center text-sm text-muted-foreground">Loading applications...</div>}>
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

  const load = async () => {
    setLoading(true)
    try {
      const data = await adminApi.applications({ status: statusFilter || undefined, search: search || undefined })
      setApplications(data)
    } catch (e) {
      console.error('Failed to load applications', e)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [statusFilter]) // eslint-disable-line react-hooks/set-state-in-effect

  const filtered = search
    ? applications.filter(a =>
        (a.full_name || '').toLowerCase().includes(search.toLowerCase()) ||
        (a.email || '').toLowerCase().includes(search.toLowerCase())
      )
    : applications

  const statusCounts = applications.reduce((acc, a) => {
    acc[a.admission_status] = (acc[a.admission_status] || 0) + 1
    return acc
  }, {})

  return (
    <motion.div variants={container} initial="hidden" animate="show" className="space-y-6">
      {/* Header */}
      <motion.div variants={fadeUp} className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div>
            <h1 className="text-2xl font-bold text-foreground">Applications</h1>
            <p className="text-sm text-muted-foreground">Review and manage student admission applications</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant="secondary" className="gap-1.5">
            <Users className="w-3 h-3" /> {applications.length} total
          </Badge>
          <Button variant="ghost" size="sm" onClick={load}>
            <RefreshCw className="w-3.5 h-3.5 mr-1.5" /> Refresh
          </Button>
        </div>
      </motion.div>

      {/* Status Filter Pills */}
      <motion.div variants={fadeUp} className="flex flex-wrap gap-2">
        <button
          onClick={() => setStatusFilter('')}
          className={`px-3 py-1.5 rounded-full text-xs font-medium transition-all ${
            !statusFilter ? 'bg-primary text-primary-foreground shadow-sm' : 'bg-accent text-muted-foreground hover:text-foreground'
          }`}
        >
          All ({applications.length})
        </button>
        {Object.entries(STATUS_CONFIG).map(([key, cfg]) => {
          const count = statusCounts[key] || 0
          if (count === 0 && key !== 'applied') return null
          return (
            <button
              key={key}
              onClick={() => setStatusFilter(statusFilter === key ? '' : key)}
              className={`px-3 py-1.5 rounded-full text-xs font-medium transition-all flex items-center gap-1.5 ${
                statusFilter === key ? 'bg-primary text-primary-foreground shadow-sm' : 'bg-accent text-muted-foreground hover:text-foreground'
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
          placeholder="Search by name or email..."
          value={search}
          onChange={e => setSearch(e.target.value)}
          className="w-full h-10 pl-9 pr-4 rounded-lg border border-input bg-background text-sm focus:outline-none focus:ring-2 focus:ring-ring/30 transition-all"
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
                <Card key={app.id} className="cursor-pointer hover:bg-accent/30 transition-colors" onClick={() => router.push(`/admin/applications/${app.id}`)}>
                  <CardContent className="p-4">
                    <div className="flex items-center gap-3 mb-3">
                      <div className="w-9 h-9 rounded-full bg-primary flex items-center justify-center text-primary-foreground text-xs font-bold flex-shrink-0">
                        {(app.full_name || '?')[0].toUpperCase()}
                      </div>
                      <div className="min-w-0 flex-1">
                        <p className="text-sm font-medium text-foreground truncate">{app.full_name || 'Unknown'}</p>
                        <p className="text-xs text-muted-foreground truncate">{app.email}</p>
                      </div>
                      <ChevronRight className="w-4 h-4 text-muted-foreground flex-shrink-0" />
                    </div>
                    <div className="flex items-center justify-between text-xs">
                      <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full font-medium ${status.color}`}>
                        <span className={`w-1.5 h-1.5 rounded-full ${status.dot}`} />
                        {status.label}
                      </span>
                      <div className="flex items-center gap-2">
                        <div className="w-12 h-1.5 rounded-full bg-muted overflow-hidden">
                          <div className="h-full rounded-full bg-primary transition-all" style={{ width: `${app.pipeline_percent || 0}%` }} />
                        </div>
                        <span className="text-muted-foreground">{app.pipeline_percent || 0}%</span>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              )
            })}
          </motion.div>

          {/* Desktop table */}
          <motion.div variants={fadeUp} className="hidden md:block">
            <Card>
              <CardContent className="p-0">
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-border bg-accent/30">
                        <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Student</th>
                        <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider hidden lg:table-cell">Program</th>
                        <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Status</th>
                        <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Progress</th>
                        <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider hidden lg:table-cell">Docs</th>
                        <th className="text-right py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Action</th>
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
                            transition={{ delay: idx * 0.03 }}
                            className="border-b border-border/50 hover:bg-accent/30 transition-colors cursor-pointer"
                            onClick={() => router.push(`/admin/applications/${app.id}`)}
                          >
                            <td className="py-3 px-4">
                              <div className="flex items-center gap-3">
                                <div className="w-9 h-9 rounded-full bg-primary flex items-center justify-center text-primary-foreground text-xs font-bold flex-shrink-0">
                                  {(app.full_name || '?')[0].toUpperCase()}
                                </div>
                                <div className="min-w-0">
                                  <p className="text-sm font-medium text-foreground truncate">{app.full_name || 'Unknown'}</p>
                                  <p className="text-xs text-muted-foreground truncate">{app.email}</p>
                                </div>
                              </div>
                            </td>
                            <td className="py-3 px-4 hidden lg:table-cell">
                              <span className="text-sm text-foreground">{app.program_choice || '—'}</span>
                            </td>
                            <td className="py-3 px-4">
                              <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium ${status.color}`}>
                                <span className={`w-1.5 h-1.5 rounded-full ${status.dot}`} />
                                {status.label}
                              </span>
                            </td>
                            <td className="py-3 px-4">
                              <div className="flex items-center gap-2">
                                <div className="w-16 h-1.5 rounded-full bg-muted overflow-hidden">
                                  <div className="h-full rounded-full bg-primary transition-all" style={{ width: `${app.pipeline_percent || 0}%` }} />
                                </div>
                                <span className="text-xs text-muted-foreground">{app.pipeline_percent || 0}%</span>
                              </div>
                            </td>
                            <td className="py-3 px-4 hidden lg:table-cell">
                              <span className="text-sm text-muted-foreground">{app.document_count || 0}</span>
                            </td>
                            <td className="py-3 px-4 text-right">
                              <Button variant="ghost" size="sm" className="gap-1.5" onClick={(e) => { e.stopPropagation(); router.push(`/admin/applications/${app.id}`) }}>
                                <Eye className="w-3.5 h-3.5" /> Review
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
