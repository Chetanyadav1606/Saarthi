'use client'

import { useState, useEffect } from 'react'
import { useAuth } from '@/lib/auth'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { motion } from 'framer-motion'
import AppShell from '@/components/AppShell'
import {
  Users, FileText, CheckSquare, Clock, GraduationCap,
  ChevronRight, UserCheck, AlertCircle, School, BarChart3, ClipboardList,
  BookOpen, TrendingUp, ArrowUp, ArrowDown, Calendar, Filter,
  Mail, Phone, Star, Award, Target, Zap, Activity
} from 'lucide-react'
import { useRouter } from 'next/navigation'
import { withCoordinatorRoute } from '@/lib/protected-route'
import { coordinator as coordinatorApi } from '@/lib/api'

// Backend `UserRead` exposes `admission_status` (UPPERCASE enum values).
// Normalize legacy/lowercase variants so badges + filters never silently break.
function getAdmissionStatus(s) {
  return (s.admission_status || s.status || '').toString().toUpperCase()
}

function formatStatusLabel(status) {
  return status.toString().replace(/_/g, ' ').toLowerCase().replace(/^\w/, (c) => c.toUpperCase())
}

const container = {
  hidden: { opacity: 0 },
  show: {
    opacity: 1,
    transition: { staggerChildren: 0.05 }
  }
}

const fadeUp = {
  hidden: { opacity: 0, y: 16 },
  show: { opacity: 1, y: 0 }
}

const statusMap = {
  DOCUMENTS_UPLOADED: 'warning',
  APPLIED: 'warning',
  APPROVED: 'success',
  REJECTED: 'destructive',
  ENROLLED: 'info',
  DOCUMENTS_VERIFIED: 'default',
  NOT_APPLIED: 'secondary',
}

function CoordinatorDashboard() {
  return <AppShell><CoordinatorContent /></AppShell>
}

export default withCoordinatorRoute(CoordinatorDashboard)

function CoordinatorContent() {
  const { user } = useAuth()
  const router = useRouter()
  const [stats, setStats] = useState(null)
  const [students, setStudents] = useState([])
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState(null)

  useEffect(() => {
    async function load() {
      try {
        // Guardrail: shared api client handles auth + 401 refresh.
        const [dashboardData, studentsData] = await Promise.all([
          coordinatorApi.dashboard(),
          coordinatorApi.students(),
        ])
        setStats(dashboardData)
        setStudents(Array.isArray(studentsData) ? studentsData : [])
      } catch (e) {
        console.error('Failed to load coordinator data', e)
        setLoadError(e.message || 'Failed to load coordinator data')
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [])

  if (loading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-56" />
        <div className="grid gap-4 md:grid-cols-4">
          {[...Array(4)].map((_, i) => <Skeleton key={i} className="h-28 rounded-xl" />)}
        </div>
      </div>
    )
  }

  if (loadError) {
    return (
      <div className="p-6 rounded-xl bg-destructive/10 border border-destructive/20 text-center">
        <p className="text-sm text-destructive">{loadError}</p>
        <Button size="sm" variant="outline" className="mt-3" onClick={() => window.location.reload()}>
          Retry
        </Button>
      </div>
    )
  }

  const total = stats?.total_applicants || 0
  const pending = stats?.pending_review || 0
  const approved = stats?.approved || 0
  const enrolled = stats?.enrolled || 0
  const conversionRate = total > 0 ? Math.round((enrolled / total) * 100) : 0

  return (
    <motion.div variants={container} initial="hidden" animate="show" className="space-y-6">
      {/* Header */}
      <motion.div variants={fadeUp} className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-border/60">
        <div>
          <div className="flex items-center gap-2.5 mb-1">
            <div className="h-8 w-8 rounded-lg bg-primary flex items-center justify-center shadow-sm">
              <School className="w-4 h-4 text-primary-foreground" />
            </div>
            <h1 className="text-2xl sm:text-3xl font-display font-bold tracking-tight text-foreground">
              Department Intake & Admission Operations
            </h1>
          </div>
          <p className="text-sm text-muted-foreground font-sans">
            Candidate intake review, seat matrix allocation, and academic branch scrutiny
          </p>
        </div>
        <Badge variant="outline" className="gap-2 px-3 py-1.5 font-mono text-xs">
          <School className="w-3.5 h-3.5 text-primary" />
          {stats?.department_name || 'Computer Engineering & Technology'}
        </Badge>
      </motion.div>

      {/* Department Metrics */}
      <motion.div variants={fadeUp} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { label: 'Total Intake Applicants', value: total, icon: Users, color: 'bg-primary/10 text-primary border border-primary/20', href: '/coordinator/students' },
          { label: 'Pending Dept Scrutiny', value: pending, icon: Clock, color: pending > 0 ? 'bg-amber-500/10 text-amber-600 dark:text-amber-400 border border-amber-500/20' : 'bg-muted text-muted-foreground border border-border', href: '/coordinator/applications' },
          { label: 'Intake Qualified', value: approved, icon: UserCheck, color: 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20', href: '/coordinator/students?status=APPROVED' },
          { label: 'Confirmed Enrolled', value: enrolled, icon: GraduationCap, color: 'bg-muted text-foreground border border-border', href: '/coordinator/students?status=ENROLLED' },
        ].map((stat) => (
          <div 
            key={stat.label} 
            className="rounded-xl border border-border bg-card p-4 hover:border-primary/40 hover:bg-accent/30 transition-all cursor-pointer shadow-xs"
            onClick={() => router.push(stat.href)}
          >
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs font-medium text-muted-foreground">{stat.label}</p>
                <p className="text-2xl font-display font-bold text-foreground mt-1">{stat.value}</p>
              </div>
              <div className={`h-11 w-11 rounded-xl flex items-center justify-center flex-shrink-0 ${stat.color}`}>
                <stat.icon className="w-5 h-5" />
              </div>
            </div>
          </div>
        ))}
      </motion.div>

      {/* Pending Alert + Conversion */}
      <motion.div variants={fadeUp} className="grid gap-4 lg:grid-cols-3">
        {pending > 0 && (
          <div className="flex items-center gap-3 p-4 rounded-xl bg-amber-500/10 border border-amber-500/20 shadow-xs lg:col-span-2">
            <AlertCircle className="w-5 h-5 text-amber-600 dark:text-amber-400 flex-shrink-0" />
            <div className="flex-1 min-w-0">
              <p className="text-xs font-semibold text-foreground">{pending} candidate dossier(s) awaiting department scrutiny</p>
              <p className="text-[11px] text-muted-foreground mt-0.5">Scrutinize program eligibility, branch cutoffs, and seat preferences</p>
            </div>
            <Button size="sm" onClick={() => router.push('/coordinator/applications')} className="h-8 text-xs font-semibold">
              Scrutinize Queue <ChevronRight className="w-3.5 h-3.5 ml-1" />
            </Button>
          </div>
        )}

        <div className="flex items-center gap-3.5 p-4 rounded-xl bg-card border border-border shadow-xs">
          <div className="h-10 w-10 rounded-xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center flex-shrink-0">
            <Target className="w-5 h-5 text-emerald-600 dark:text-emerald-400" />
          </div>
          <div>
            <p className="text-xs font-semibold text-foreground">Intake Fill Ratio</p>
            <p className="text-[11px] text-muted-foreground">{conversionRate}% seat conversion achieved</p>
          </div>
          <span className="text-2xl font-display font-bold text-foreground ml-auto">{conversionRate}%</span>
        </div>
      </motion.div>

      {/* Recent Applicants */}
      <motion.div variants={fadeUp}>
        <div className="flex items-center justify-between mb-3">
          <div>
            <h2 className="text-base font-display font-semibold text-foreground tracking-tight">Department Candidates Ledger</h2>
            <p className="text-xs text-muted-foreground">Recent candidate admissions allocated to this academic department</p>
          </div>
          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm" onClick={() => router.push('/coordinator/students')} className="h-8 text-xs">
              <Filter className="w-3.5 h-3.5 mr-1.5" /> Filter Cohort
            </Button>
            <Button variant="outline" size="sm" onClick={() => router.push('/coordinator/applications')} className="h-8 text-xs">
              All Applications <ChevronRight className="w-3.5 h-3.5 ml-1" />
            </Button>
          </div>
        </div>
        <Card className="border-border shadow-xs">
          <CardContent className="p-0">
            {students.length === 0 ? (
              <div className="py-12 text-center">
                <Users className="w-12 h-12 text-muted-foreground/30 mx-auto mb-3" />
                <p className="text-xs text-muted-foreground">No candidate dossiers allocated to this department</p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-border bg-muted/40">
                      <th className="text-left py-3 px-4 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">Candidate Identity</th>
                      <th className="text-left py-3 px-4 font-mono text-[10px] uppercase tracking-wider text-muted-foreground hidden sm:table-cell">Contact Email</th>
                      <th className="text-left py-3 px-4 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">CAP Status</th>
                      <th className="text-left py-3 px-4 font-mono text-[10px] uppercase tracking-wider text-muted-foreground hidden md:table-cell">Lifecycle Stage</th>
                      <th className="text-right py-3 px-4 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {students.slice(0, 8).map((s) => {
                      const st = getAdmissionStatus(s)
                      return (
                      <tr key={s.id} className="border-b border-border/40 hover:bg-accent/40 transition-colors cursor-pointer" onClick={() => router.push('/coordinator/applications')}>
                        <td className="py-3 px-4">
                          <div className="flex items-center gap-3">
                            <div className="h-8 w-8 rounded-xl bg-primary/10 border border-primary/20 flex items-center justify-center text-primary font-bold font-mono text-xs">
                              {(s.full_name || s.email || '?')[0].toUpperCase()}
                            </div>
                            <span className="text-xs font-semibold text-foreground">{s.full_name || s.email}</span>
                          </div>
                        </td>
                        <td className="py-3 px-4 text-xs text-muted-foreground hidden sm:table-cell font-mono">{s.email}</td>
                        <td className="py-3 px-4">
                          <Badge variant={statusMap[st] || 'secondary'} className="capitalize text-[10px]">{formatStatusLabel(st)}</Badge>
                        </td>
                        <td className="py-3 px-4 text-xs text-muted-foreground capitalize hidden md:table-cell">{s.stage || 'Dossier Review'}</td>
                        <td className="py-3 px-4 text-right">
                          <Button variant="ghost" size="sm" className="h-8 text-xs font-semibold" onClick={(e) => { e.stopPropagation(); router.push('/coordinator/applications') }}>
                            Scrutinize
                          </Button>
                        </td>
                      </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>
      </motion.div>

      {/* Department Overview + Quick Actions */}
      <div className="grid gap-6 lg:grid-cols-2">
        <motion.div variants={fadeUp}>
          <Card className="border-border shadow-xs">
            <CardHeader className="pb-3">
              <CardTitle className="text-base font-display font-semibold">Seat Matrix & Intake Health</CardTitle>
              <CardDescription className="text-xs">Capacity allocation and processing benchmarks</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-3">
                {[
                  { label: 'Intake Conversion Rate', value: `${conversionRate}%`, icon: TrendingUp, trend: 'up' },
                  { label: 'Sanctioned Seat Capacity', value: stats?.seats_available || '120 Seats', icon: Award },
                  { label: 'Confirmed Admissions', value: stats?.seats_filled || `${enrolled} Seats`, icon: Target },
                  { label: 'Mean Scrutiny Turnaround', value: stats?.avg_processing_time || '2.5 Days', icon: Clock },
                ].map((item) => (
                  <div key={item.label} className="flex items-center justify-between py-2 border-b border-border/40 last:border-0 text-xs">
                    <div className="flex items-center gap-2.5">
                      <item.icon className="w-4 h-4 text-primary" />
                      <span className="text-muted-foreground font-medium">{item.label}</span>
                    </div>
                    <span className="font-mono font-semibold text-foreground">{item.value}</span>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </motion.div>

        <motion.div variants={fadeUp}>
          <Card className="border-border shadow-xs">
            <CardHeader className="pb-3">
              <CardTitle className="text-base font-display font-semibold">Intake Operations Tools</CardTitle>
              <CardDescription className="text-xs">Administrative department management</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {[
                { label: 'Admission Analytics & Reports', desc: 'Branch intake distribution & quota utilization', href: '/coordinator/reports', icon: BarChart3 },
                { label: 'Candidate Roster Directory', desc: 'Inspect all departmental applicant dossiers', href: '/coordinator/students', icon: Users },
                { label: 'Department Scrutiny Sessions', desc: 'Schedule counseling & interview slots', href: '/coordinator/interviews', icon: Calendar },
                { label: 'Cohort Communication', desc: 'Dispatch official circulars to applicants', href: '/coordinator/students', icon: Mail },
              ].map((action) => {
                const Icon = action.icon
                return (
                  <button
                    key={action.label}
                    onClick={() => router.push(action.href)}
                    className="w-full flex items-center gap-3 p-3 rounded-xl border border-border hover:border-primary/40 hover:bg-accent/40 transition-all text-left shadow-2xs group"
                  >
                    <div className="h-9 w-9 rounded-lg bg-primary/10 border border-primary/20 flex items-center justify-center flex-shrink-0 group-hover:bg-primary group-hover:text-primary-foreground transition-colors">
                      <Icon className="w-4 h-4 text-primary group-hover:text-primary-foreground transition-colors" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-xs font-semibold text-foreground">{action.label}</p>
                      <p className="text-[11px] text-muted-foreground truncate">{action.desc}</p>
                    </div>
                    <ChevronRight className="w-4 h-4 text-muted-foreground flex-shrink-0" />
                  </button>
                )
              })}
            </CardContent>
          </Card>
        </motion.div>
      </div>
    </motion.div>
  )
}
