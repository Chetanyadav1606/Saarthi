'use client'

import { useState, useEffect } from 'react'
import { useAuth } from '@/lib/auth'
import { api } from '@/lib/api'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { motion } from 'framer-motion'
import AppShell from '@/components/AppShell'
import {
  Users, FileText, CheckSquare, Ticket, TrendingUp, AlertCircle,
  ArrowUp, ArrowDown, RefreshCw, GraduationCap, UserPlus,
  ClipboardCheck, ChevronRight, BarChart3, School, Shield, Activity,
  Download, Filter, Search, Clock, CheckCircle2, XCircle, Eye,
  UserCheck, AlertTriangle, DollarSign, BookOpen, ArrowLeft
} from 'lucide-react'
import { useRouter } from 'next/navigation'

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

function MetricCard({ label, value, icon: Icon, change, color = 'indigo', delay = 0 }) {
  const colors = {
    indigo: 'bg-indigo-100 dark:bg-indigo-500/10 text-indigo-600 dark:text-indigo-400',
    emerald: 'bg-emerald-100 dark:bg-emerald-500/10 text-emerald-600 dark:text-emerald-400',
    amber: 'bg-amber-100 dark:bg-amber-500/10 text-amber-600 dark:text-amber-400',
    rose: 'bg-rose-100 dark:bg-rose-500/10 text-rose-600 dark:text-rose-400',
    blue: 'bg-blue-100 dark:bg-blue-500/10 text-blue-600 dark:text-blue-400',
    purple: 'bg-purple-100 dark:bg-purple-500/10 text-purple-600 dark:text-purple-400',
  }
  return (
    <motion.div variants={fadeUp} className="admin-metric-card bg-card border-border">
      <div className="flex items-start justify-between">
        <div className="space-y-1">
          <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider">{label}</p>
          <p className="text-2xl font-bold text-foreground">{value}</p>
          {change !== undefined && (
            <span className={`text-xs font-medium inline-flex items-center gap-0.5 ${change >= 0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'}`}>
              {change >= 0 ? <ArrowUp className="w-3 h-3" /> : <ArrowDown className="w-3 h-3" />}
              {Math.abs(change)}% from last week
            </span>
          )}
        </div>
        <div className={`h-10 w-10 rounded-xl flex items-center justify-center flex-shrink-0 ${colors[color]}`}>
          <Icon className="w-5 h-5" />
        </div>
      </div>
    </motion.div>
  )
}

export default function AdminDashboard() {
  return <AppShell><AdminDashboardContent /></AppShell>
}

function AdminDashboardContent() {
  const { user, loading: authLoading } = useAuth()
  const router = useRouter()
  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!authLoading && !user) {
      router.push('/login')
      return
    }
  }, [user, authLoading, router])

  useEffect(() => {
    if (!user) return
    
    async function load() {
      try {
        const data = await api.get('/admin/dashboard')
        setStats(data)
      } catch (e) {
        console.error('Failed to load admin dashboard', e)
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [user])

  if (authLoading || !user) {
    return (
      <div className="flex items-center justify-center min-h-[50vh]">
        <div className="text-muted-foreground">Redirecting to login...</div>
      </div>
    )
  }

  if (loading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-48" />
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          {[...Array(4)].map((_, i) => <Skeleton key={i} className="h-28 rounded-xl" />)}
        </div>
      </div>
    )
  }

  const pendingDocs = stats?.pending_documents || 0
  const activeTickets = stats?.active_tickets || 0
  const completionRate = stats?.completion_rate || 0
  const totalStudents = stats?.total_students || 0
  const pendingVerification = stats?.pending_verification || 0
  const enrolledCount = stats?.enrolled || 0

  return (
    <motion.div variants={container} initial="hidden" animate="show" className="space-y-8">
      {/* Header */}
      <motion.div variants={fadeUp} className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Button variant="ghost" size="sm" onClick={() => router.back()}>
            <ArrowLeft className="w-4 h-4 mr-1" /> Back
          </Button>
          <div>
            <div className="flex items-center gap-2.5 mb-1">
              <div className="h-8 w-8 rounded-lg bg-gradient-to-br from-blue-500 to-cyan-600 flex items-center justify-center">
                <Shield className="w-4 h-4 text-white" />
              </div>
              <h1 className="text-2xl sm:text-3xl font-bold text-foreground">Admin Operations</h1>
            </div>
            <p className="text-muted-foreground">Admission management, verification, and analytics center</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => router.push('/admin/analytics')}>
            <BarChart3 className="w-3.5 h-3.5 mr-1.5" /> Analytics
          </Button>
          <Button variant="ghost" size="sm" onClick={() => window.location.reload()}>
            <RefreshCw className="w-3.5 h-3.5 mr-1.5" /> Refresh
          </Button>
        </div>
      </motion.div>

      {/* Key Metrics */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard label="Total Students" value={totalStudents} icon={Users} change={12} color="indigo" />
        <MetricCard label="Pending Documents" value={pendingDocs} icon={FileText} change={-5} color="amber" />
        <MetricCard label="Active Tickets" value={activeTickets} icon={Ticket} change={3} color="rose" />
        <MetricCard label="Completion Rate" value={`${completionRate}%`} icon={TrendingUp} change={8} color="emerald" />
      </div>

      {/* Verification Queue + Pipeline */}
      <div className="grid gap-6 lg:grid-cols-3">
        <motion.div variants={fadeUp} className="lg:col-span-2">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h2 className="section-title">Admission Pipeline</h2>
              <p className="section-desc">Application lifecycle overview</p>
            </div>
          </div>
          <Card>
            <CardContent className="p-5">
              <div className="grid gap-4 sm:grid-cols-5">
                {[
                  { label: 'Applied', value: stats?.applied || 0, color: 'bg-blue-500', pct: 35, icon: FileText },
                  { label: 'Docs Uploaded', value: stats?.documents_uploaded || 0, color: 'bg-amber-500', pct: 28, icon: FileText },
                  { label: 'Verified', value: stats?.verified || 0, color: 'bg-indigo-500', pct: 20, icon: ClipboardCheck },
                  { label: 'Approved', value: stats?.approved || 0, color: 'bg-emerald-500', pct: 12, icon: CheckCircle2 },
                  { label: 'Enrolled', value: enrolledCount, color: 'bg-purple-500', pct: 8, icon: GraduationCap },
                ].map((stage) => (
                  <div key={stage.label} className="text-center p-3 rounded-xl bg-accent/30 hover:bg-accent/50 transition-colors">
                    <div className={`h-1.5 w-full rounded-full mb-3 ${stage.color} opacity-50`} style={{ width: `${stage.pct}%` }} />
                    <p className="text-xl font-bold text-foreground">{stage.value}</p>
                    <p className="text-xs text-muted-foreground mt-0.5">{stage.label}</p>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </motion.div>

        <motion.div variants={fadeUp}>
          <Card className="h-full">
            <CardHeader className="pb-3">
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle>Verification Queue</CardTitle>
                  <CardDescription>Docs awaiting review</CardDescription>
                </div>
                <Badge variant={pendingDocs > 0 ? 'warning' : 'success'} className="text-xs">
                  {pendingDocs} pending
                </Badge>
              </div>
            </CardHeader>
            <CardContent>
              {pendingDocs > 0 ? (
                <div className="space-y-3">
                  <div className="flex items-start gap-3 p-3 rounded-lg bg-amber-50 dark:bg-amber-500/5 border border-amber-200/50 dark:border-amber-800/50">
                    <AlertCircle className="w-5 h-5 text-amber-600 dark:text-amber-400 flex-shrink-0 mt-0.5" />
                    <div>
                      <p className="text-sm font-medium text-amber-800 dark:text-amber-300">{pendingDocs} document(s) need verification</p>
                      <p className="text-xs text-amber-600 dark:text-amber-400 mt-0.5">AI confidence scores available for review</p>
                    </div>
                  </div>
                  <Button onClick={() => router.push('/admin/documents')} className="w-full gap-1">
                    <Eye className="w-4 h-4" /> Review Documents
                  </Button>
                </div>
              ) : (
                <div className="flex flex-col items-center gap-2 py-6 text-center">
                  <ClipboardCheck className="w-10 h-10 text-emerald-500" />
                  <p className="text-sm font-medium text-emerald-600 dark:text-emerald-400">All clear!</p>
                  <p className="text-xs text-muted-foreground">No documents pending verification</p>
                </div>
              )}
            </CardContent>
          </Card>
        </motion.div>
      </div>

      {/* Quick Actions + Recent Activity */}
      <div className="grid gap-6 lg:grid-cols-2">
        <motion.div variants={fadeUp}>
          <Card>
            <CardHeader className="pb-3">
              <CardTitle>Quick Actions</CardTitle>
              <CardDescription>Common admission tasks</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="grid gap-2 sm:grid-cols-2">
                {[
                  { label: 'Manage Students', href: '/admin/students', icon: Users, desc: 'View all applicants' },
                  { label: 'Assign Mentors', href: '/admin/mentors', icon: UserPlus, desc: 'Link mentors to students' },
                  { label: 'View Applications', href: '/admin/applications', icon: GraduationCap, desc: 'Review submissions' },
                  { label: 'Knowledge Base', href: '/admin/knowledge', icon: BookOpen, desc: 'Manage FAQs' },
                ].map((action) => {
                  const Icon = action.icon
                  return (
                    <button
                      key={action.label}
                      onClick={() => router.push(action.href)}
                      className="flex items-center gap-3 p-3 rounded-lg border border-border hover:border-blue-200 dark:hover:border-blue-800 hover:bg-blue-50/50 dark:hover:bg-blue-500/5 transition-all text-left"
                    >
                      <div className="h-9 w-9 rounded-lg bg-blue-100 dark:bg-blue-500/10 flex items-center justify-center flex-shrink-0">
                        <Icon className="w-4 h-4 text-blue-600 dark:text-blue-400" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-medium text-foreground">{action.label}</p>
                        <p className="text-xs text-muted-foreground truncate">{action.desc}</p>
                      </div>
                    </button>
                  )
                })}
              </div>
            </CardContent>
          </Card>
        </motion.div>

        <motion.div variants={fadeUp}>
          <Card>
            <CardHeader className="pb-3">
              <CardTitle>Recent Activity</CardTitle>
              <CardDescription>Latest system actions</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-3">
                {[
                  { action: 'New student registered: Priya Sharma', time: '5 min ago', icon: UserPlus, color: 'text-blue-500' },
                  { action: 'Document verified for Rahul S.', time: '15 min ago', icon: ClipboardCheck, color: 'text-emerald-500' },
                  { action: 'Application approved for Amit K.', time: '1 hour ago', icon: CheckCircle2, color: 'text-emerald-500' },
                  { action: 'Support ticket #1024 opened', time: '2 hours ago', icon: Ticket, color: 'text-rose-500' },
                  { action: 'Mentor assigned to 3 students', time: '3 hours ago', icon: UserPlus, color: 'text-indigo-500' },
                  { action: 'Payment received from Sneha M.', time: '4 hours ago', icon: DollarSign, color: 'text-emerald-500' },
                ].map((activity, i) => {
                  const Icon = activity.icon
                  return (
                    <div key={i} className="flex items-center gap-3 text-sm">
                      <div className="h-7 w-7 rounded-lg bg-accent flex items-center justify-center flex-shrink-0">
                        <Icon className={`w-3.5 h-3.5 ${activity.color}`} />
                      </div>
                      <span className="text-foreground flex-1">{activity.action}</span>
                      <span className="text-muted-foreground text-xs">{activity.time}</span>
                    </div>
                  )
                })}
              </div>
            </CardContent>
          </Card>
        </motion.div>
      </div>

      {/* AI Verification Summary */}
      <motion.div variants={fadeUp}>
        <Card className="bg-gradient-to-br from-blue-50/50 to-indigo-50/50 dark:from-blue-950/20 dark:to-indigo-950/20 border-blue-200/50 dark:border-blue-800/50">
          <CardContent className="p-5">
            <div className="flex items-start gap-4">
              <div className="h-12 w-12 rounded-xl bg-gradient-to-br from-blue-500 to-indigo-600 flex items-center justify-center flex-shrink-0 shadow-lg shadow-blue-500/20">
                <Activity className="w-6 h-6 text-white" />
              </div>
              <div className="flex-1">
                <h3 className="text-base font-semibold text-foreground">AI Verification System</h3>
                <p className="text-sm text-muted-foreground mt-1">
                  AI-assisted document verification is active. Documents are automatically analyzed using OCR
                  technology to extract and validate student information against submitted data.
                </p>
                <div className="flex flex-wrap gap-4 mt-3">
                  {[
                    { label: 'Documents Processed', value: stats?.ai_processed || 0 },
                    { label: 'Auto-Verified', value: stats?.auto_verified || 0 },
                    { label: 'Flagged for Review', value: pendingDocs },
                    { label: 'Avg. Confidence', value: '87%' },
                  ].map((item) => (
                    <div key={item.label} className="text-center">
                      <p className="text-lg font-bold text-foreground">{item.value}</p>
                      <p className="text-xs text-muted-foreground">{item.label}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </CardContent>
        </Card>
      </motion.div>
    </motion.div>
  )
}
