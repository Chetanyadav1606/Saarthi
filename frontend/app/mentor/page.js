'use client'

import { useState, useEffect } from 'react'
import { useAuth } from '@/lib/auth'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { motion } from 'framer-motion'
import AppShell from '@/components/AppShell'
import {
  Users, GraduationCap, Clock, BookOpen, Calendar,
  Star, TrendingUp, AlertCircle, ChevronRight, FileText, MessageCircle,
  Heart, Lightbulb, Target, UserCheck, Activity, Award,
  ArrowUp, ArrowDown, Mail, Phone
} from 'lucide-react'
import { useRouter } from 'next/navigation'

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'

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

export default function MentorDashboard() {
  return <AppShell><MentorContent /></AppShell>
}

function MentorContent() {
  const { user } = useAuth()
  const router = useRouter()
  const [stats, setStats] = useState(null)
  const [students, setStudents] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    async function load() {
      try {
        const token = localStorage.getItem('token')
        const headers = { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' }
        const [statsRes, studentsRes] = await Promise.all([
          fetch(`${API_BASE}/mentor/stats`, { headers }),
          fetch(`${API_BASE}/mentor/students`, { headers }),
        ])
        if (statsRes.ok) setStats(await statsRes.json())
        if (studentsRes.ok) setStudents(await studentsRes.json())
      } catch (e) {
        console.error('Failed to load mentor data', e)
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [])

  if (loading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-48" />
        <div className="grid gap-4 md:grid-cols-3">
          {[...Array(3)].map((_, i) => <Skeleton key={i} className="h-28 rounded-xl" />)}
        </div>
      </div>
    )
  }

  const totalStudents = stats?.total_students || students.length || 0
  const enrolledCount = stats?.enrolled || 0
  const pendingCount = stats?.pending || 0
  const atRiskCount = stats?.at_risk || 0
  const meetingsScheduled = stats?.meetings_scheduled || 0
  const notesCount = stats?.notes_count || 0
  const avgProgress = stats?.avg_progress || 0

  return (
    <motion.div variants={container} initial="hidden" animate="show" className="space-y-8">
      {/* Welcome Header */}
      <motion.div variants={fadeUp} className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-amber-600 via-orange-600 to-rose-700 p-6 sm:p-8">
        <div className="absolute inset-0 bg-grid-pattern opacity-20" />
        <div className="relative z-10">
          <div className="flex items-center gap-2 mb-3">
            <Badge variant="secondary" className="bg-white/10 text-white border-white/20 backdrop-blur-sm">
              <Star className="w-3 h-3 mr-1" /> Faculty Mentor
            </Badge>
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
          </div>
          <h1 className="text-2xl sm:text-3xl font-bold text-white">Welcome, Mentor</h1>
          <p className="text-amber-100 mt-1 max-w-xl">Guide and support your assigned students through their academic journey.</p>
          <div className="flex gap-2 mt-4">
            <Button
              size="sm"
              className="bg-white text-amber-700 hover:bg-amber-50 shadow-lg"
              onClick={() => router.push('/mentor/students')}
            >
              <Users className="w-3.5 h-3.5 mr-1.5" /> View Students
            </Button>
            <Button
              size="sm"
              variant="secondary"
              className="bg-white/10 text-white border-white/20 hover:bg-white/20"
              onClick={() => router.push('/mentor/notes')}
            >
              <FileText className="w-3.5 h-3.5 mr-1.5" /> Add Notes
            </Button>
          </div>
        </div>
      </motion.div>

      {/* Mentorship Stats */}
      <motion.div variants={fadeUp} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { label: 'Assigned Students', value: totalStudents, icon: Users, trend: '+2 this month', color: 'bg-indigo-100 dark:bg-indigo-500/10 text-indigo-600' },
          { label: 'Enrolled', value: enrolledCount, icon: GraduationCap, trend: null, color: 'bg-emerald-100 dark:bg-emerald-500/10 text-emerald-600' },
          { label: 'Avg. Progress', value: `${avgProgress}%`, icon: TrendingUp, trend: '+5% this week', color: 'bg-blue-100 dark:bg-blue-500/10 text-blue-600' },
          { label: 'Meetings', value: meetingsScheduled, icon: Calendar, trend: 'This month', color: 'bg-amber-100 dark:bg-amber-500/10 text-amber-600' },
        ].map((stat) => (
          <div key={stat.label} className="stats-card">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-muted-foreground">{stat.label}</p>
                <p className="text-2xl font-bold text-foreground mt-0.5">{stat.value}</p>
                {stat.trend && <p className="text-xs text-muted-foreground mt-0.5">{stat.trend}</p>}
              </div>
              <div className={`h-11 w-11 rounded-xl flex items-center justify-center flex-shrink-0 ${stat.color}`}>
                <stat.icon className="w-5 h-5" />
              </div>
            </div>
          </div>
        ))}
      </motion.div>

      {/* At-risk Alert */}
      {atRiskCount > 0 && (
        <motion.div variants={fadeUp} className="flex items-center gap-3 p-4 rounded-xl bg-rose-50 dark:bg-rose-500/5 border border-rose-200/50 dark:border-rose-800/50">
          <AlertCircle className="w-5 h-5 text-rose-600 dark:text-rose-400 flex-shrink-0" />
          <div className="flex-1">
            <p className="text-sm font-medium text-rose-800 dark:text-rose-300">{atRiskCount} student(s) need your attention</p>
            <p className="text-xs text-rose-600 dark:text-rose-400">Low progress or pending tasks - schedule a meeting to help them get back on track</p>
          </div>
          <Button size="sm" variant="outline" onClick={() => router.push('/mentor/students')}>
            View <ChevronRight className="w-3.5 h-3.5 ml-1" />
          </Button>
        </motion.div>
      )}

      {/* Assigned Students */}
      <motion.div variants={fadeUp}>
        <div className="flex items-center justify-between mb-3">
          <div>
            <h2 className="section-title">Assigned Students</h2>
            <p className="section-desc">Students under your mentorship</p>
          </div>
          <Button variant="outline" size="sm" onClick={() => router.push('/mentor/students')}>
            View All <ChevronRight className="w-3.5 h-3.5 ml-1" />
          </Button>
        </div>
        <Card>
          <CardContent className="p-0">
            {students.length === 0 ? (
              <div className="py-12 text-center">
                <Users className="w-12 h-12 text-muted-foreground/30 mx-auto mb-3" />
                <p className="text-sm text-muted-foreground">No students assigned to you yet</p>
              </div>
            ) : (
              <div className="divide-y divide-border">
                {students.slice(0, 5).map((s) => (
                  <div
                    key={s.id}
                    className="flex items-center justify-between p-4 hover:bg-accent/30 transition-colors cursor-pointer"
                    onClick={() => router.push(`/mentor/students?id=${s.id}`)}
                  >
                    <div className="flex items-center gap-3">
                      <div className="h-10 w-10 rounded-full bg-gradient-to-br from-amber-400 to-orange-500 flex items-center justify-center text-white font-semibold">
                        {(s.full_name || s.name || '?')[0]}
                      </div>
                      <div>
                        <p className="text-sm font-medium text-foreground">{s.full_name || s.name}</p>
                        <p className="text-xs text-muted-foreground">{s.email}{s.department ? ` \u00b7 ${s.department}` : ''}</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-3">
                      <div className="flex items-center gap-1.5">
                        <div className={`w-1.5 h-1.5 rounded-full ${s.progress > 50 ? 'bg-emerald-500' : s.progress > 25 ? 'bg-amber-500' : 'bg-rose-500'}`} />
                        <span className="text-xs text-muted-foreground">{s.progress || 0}%</span>
                      </div>
                      <Badge variant={s.status === 'enrolled' ? 'success' : s.status === 'pending' ? 'warning' : 'secondary'} className="capitalize">
                        {s.status || 'active'}
                      </Badge>
                      <ChevronRight className="w-4 h-4 text-muted-foreground" />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </motion.div>

      {/* Tools & Actions */}
      <motion.div variants={fadeUp} className="grid gap-6 lg:grid-cols-3">
        {[
          { href: '/mentor/notes', icon: FileText, label: 'Mentor Notes', desc: 'Add & review notes', gradient: 'from-blue-500 to-cyan-600', color: 'blue' },
          { href: '/mentor/schedule', icon: Calendar, label: 'Meeting Schedule', desc: 'Manage sessions', gradient: 'from-emerald-500 to-teal-600', color: 'emerald' },
          { href: '/mentor/students', icon: Activity, label: 'Track Progress', desc: 'Student performance', gradient: 'from-amber-500 to-orange-600', color: 'amber' },
        ].map((action) => {
          const Icon = action.icon
          return (
            <button
              key={action.href}
              onClick={() => router.push(action.href)}
              className="flex items-center gap-3 p-4 bg-card rounded-xl border border-border hover:shadow-elevated hover:-translate-y-0.5 transition-all text-left"
            >
              <div className={`h-10 w-10 rounded-lg bg-gradient-to-br ${action.gradient} flex items-center justify-center flex-shrink-0`}>
                <Icon className="w-5 h-5 text-white" />
              </div>
              <div className="flex-1">
                <p className="text-sm font-semibold text-foreground">{action.label}</p>
                <p className="text-xs text-muted-foreground">{action.desc}</p>
              </div>
              <ChevronRight className="w-4 h-4 text-muted-foreground" />
            </button>
          )
        })}
      </motion.div>

      {/* Mentor Tips */}
      <motion.div variants={fadeUp}>
        <Card className="bg-gradient-to-br from-amber-50/50 to-orange-50/50 dark:from-amber-950/20 dark:to-orange-950/20 border-amber-200/50 dark:border-amber-800/50">
          <CardContent className="p-5">
            <div className="flex items-start gap-4">
              <div className="h-10 w-10 rounded-xl bg-gradient-to-br from-amber-500 to-orange-600 flex items-center justify-center flex-shrink-0">
                <Lightbulb className="w-5 h-5 text-white" />
              </div>
              <div>
                <h3 className="text-sm font-semibold text-foreground">Mentorship Tips</h3>
                <p className="text-xs text-muted-foreground mt-1">
                  Regular check-ins with your assigned students can improve their engagement and success rate.
                  Schedule at least one meeting per month and keep detailed notes on student progress.
                  Reach out immediately if you notice a drop in performance.
                </p>
                <div className="flex gap-3 mt-3">
                  <Badge variant="success" className="gap-1">
                    <CheckCircle className="w-3 h-3" /> {notesCount} notes
                  </Badge>
                  <Badge variant="info" className="gap-1">
                    <Calendar className="w-3 h-3" /> {meetingsScheduled} meetings
                  </Badge>
                </div>
              </div>
            </div>
          </CardContent>
        </Card>
      </motion.div>
    </motion.div>
  )
}

function CheckCircle(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" {...props}>
      <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14" />
      <polyline points="22 4 12 14.01 9 11.01" />
    </svg>
  )
}
