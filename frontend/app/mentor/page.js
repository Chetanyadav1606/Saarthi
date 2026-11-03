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
  ArrowUp, ArrowDown, Mail, Phone, Shield
} from 'lucide-react'
import { useRouter } from 'next/navigation'
import { mentor as mentorApi } from '@/lib/api'
import { withMentorRoute } from '@/lib/protected-route'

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

function MentorDashboard() {
  return (
    <AppShell>
      <MentorContent />
    </AppShell>
  )
}

export default withMentorRoute(MentorDashboard)

function MentorContent() {
  const { user } = useAuth()
  const router = useRouter()
  const [stats, setStats] = useState(null)
  const [students, setStudents] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    async function load() {
      try {
        const [statsData, studentsData, notesData] = await Promise.all([
          mentorApi.stats(),
          mentorApi.students(),
          mentorApi.notes(),
        ])
        setStats(statsData)
        if (Array.isArray(studentsData) && studentsData.length > 0) {
          setStudents(studentsData)
        } else if (Array.isArray(notesData) && notesData.length > 0) {
          const seen = new Set()
          const uniqueStudents = []
          for (const n of notesData) {
            const sId = n.student_id || n.id
            if (sId && !seen.has(sId)) {
              seen.add(sId)
              uniqueStudents.push({
                id: sId,
                full_name: n.student_name || n.full_name || 'Unknown',
                email: n.student_email || n.email || '',
              })
            }
          }
          setStudents(uniqueStudents)
        } else {
          setStudents([])
        }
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
    <motion.div variants={container} initial="hidden" animate="show" className="space-y-6">
      {/* Institutional Scrutiny Header */}
      <motion.div variants={fadeUp} className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-border/60">
        <div>
          <div className="flex items-center gap-2.5 mb-1">
            <div className="h-8 w-8 rounded-lg bg-primary flex items-center justify-center shadow-sm">
              <Award className="w-4 h-4 text-primary-foreground" />
            </div>
            <h1 className="text-2xl sm:text-3xl font-display font-bold tracking-tight text-foreground">
              Faculty Mentor Scrutiny Desk
            </h1>
          </div>
          <p className="text-sm text-muted-foreground font-sans">
            Candidate dossier pre-verification, scrutiny recommendations, and mentee cohort guidance
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button size="sm" onClick={() => router.push('/mentor/students')} className="h-9">
            <Users className="w-3.5 h-3.5 mr-1.5" /> Mentee Directory
          </Button>
          <Button size="sm" variant="outline" onClick={() => router.push('/mentor/notes')} className="h-9">
            <FileText className="w-3.5 h-3.5 mr-1.5" /> Scrutiny Notes
          </Button>
        </div>
      </motion.div>

      {/* Two-Step Verification Operational Banner */}
      <motion.div variants={fadeUp} className="p-3.5 rounded-xl border border-primary/20 bg-primary/5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-xs">
        <div className="flex items-center gap-3">
          <div className="h-8 w-8 rounded-lg bg-primary/10 border border-primary/20 flex items-center justify-center flex-shrink-0">
            <Shield className="w-4 h-4 text-primary" />
          </div>
          <div>
            <p className="text-xs font-semibold text-foreground">Two-Step Verification Protocol (Rule A-18)</p>
            <p className="text-[11px] text-muted-foreground mt-0.5">
              Mentor accept records your formal scrutiny recommendation and notes. Final certified status is enacted exclusively at the central admin desk.
            </p>
          </div>
        </div>
        <Badge variant="outline" className="text-[10px] uppercase font-mono px-2 py-0.5 whitespace-nowrap self-start sm:self-auto">
          Stage 1 Recommendation
        </Badge>
      </motion.div>

      {/* Mentorship Stats */}
      <motion.div variants={fadeUp} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { label: 'Assigned Candidates', value: totalStudents, icon: Users, trend: '+2 this round', color: 'bg-primary/10 text-primary border border-primary/20', href: '/mentor/students' },
          { label: 'Certified Enrolled', value: enrolledCount, icon: GraduationCap, trend: null, color: 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20', href: '/mentor/students?status=enrolled' },
          { label: 'Cohort Progression', value: `${avgProgress}%`, icon: TrendingUp, trend: 'Mean dossier completion', color: 'bg-muted text-foreground border border-border', href: '/mentor/students' },
          { label: 'Consultations', value: meetingsScheduled, icon: Calendar, trend: `${notesCount} total notes`, color: 'bg-amber-500/10 text-amber-600 dark:text-amber-400 border border-amber-500/20', href: '/mentor/schedule' },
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
                {stat.trend && <p className="text-[11px] text-muted-foreground mt-0.5 font-sans">{stat.trend}</p>}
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
        <motion.div variants={fadeUp} className="flex items-center gap-3 p-4 rounded-xl bg-destructive/10 border border-destructive/20 shadow-xs">
          <AlertCircle className="w-5 h-5 text-destructive flex-shrink-0" />
          <div className="flex-1 min-w-0">
            <p className="text-xs font-semibold text-destructive">{atRiskCount} candidate(s) require scrutiny follow-up</p>
            <p className="text-[11px] text-muted-foreground mt-0.5">Dossier upload incomplete or milestone pending — schedule a consultation</p>
          </div>
          <Button size="sm" variant="outline" onClick={() => router.push('/mentor/students')} className="h-8 text-xs">
            Review <ChevronRight className="w-3.5 h-3.5 ml-1" />
          </Button>
        </motion.div>
      )}

      {/* Assigned Students */}
      <motion.div variants={fadeUp}>
        <div className="flex items-center justify-between mb-3">
          <div>
            <h2 className="text-base font-display font-semibold text-foreground tracking-tight">Active Mentee Cohort</h2>
            <p className="text-xs text-muted-foreground">Candidates currently allocated for academic scrutiny & guidance</p>
          </div>
          <Button variant="outline" size="sm" onClick={() => router.push('/mentor/students')} className="h-8 text-xs">
            Full Mentee Directory <ChevronRight className="w-3.5 h-3.5 ml-1" />
          </Button>
        </div>
        <Card className="border-border shadow-xs">
          <CardContent className="p-0">
            {students.length === 0 ? (
              <div className="py-12 text-center">
                <Users className="w-12 h-12 text-muted-foreground/30 mx-auto mb-3" />
                <p className="text-xs text-muted-foreground">No candidate dossiers assigned to this mentor desk</p>
              </div>
            ) : (
              <div className="divide-y divide-border/60">
                {students.slice(0, 5).map((s, index) => (
                  <div
                    key={s.id ? `student-${s.id}-${index}` : `student-${index}`}
                    className="flex items-center justify-between p-3.5 hover:bg-accent/40 transition-colors cursor-pointer"
                    onClick={() => router.push(`/mentor/students?id=${s.id}`)}
                  >
                    <div className="flex items-center gap-3">
                      <div className="h-9 w-9 rounded-xl bg-primary/10 border border-primary/20 flex items-center justify-center text-primary font-bold font-mono text-xs">
                        {(s.full_name || s.name || '?')[0].toUpperCase()}
                      </div>
                      <div>
                        <p className="text-xs font-semibold text-foreground">{s.full_name || s.name}</p>
                        <p className="text-[11px] text-muted-foreground">{s.email}{s.department ? ` \u00b7 ${s.department}` : ''}</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-3">
                      <div className="flex items-center gap-2">
                        <div className="w-14 h-1.5 rounded-full bg-muted overflow-hidden">
                          <div className={`h-full rounded-full transition-all ${s.progress > 50 ? 'bg-emerald-600' : s.progress > 25 ? 'bg-amber-500' : 'bg-destructive'}`} style={{ width: `${s.progress || 0}%` }} />
                        </div>
                        <span className="text-[11px] font-mono text-muted-foreground">{s.progress || 0}%</span>
                      </div>
                      <Badge variant={s.status === 'enrolled' ? 'success' : s.status === 'pending' ? 'warning' : 'secondary'} className="capitalize text-[10px]">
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
      <motion.div variants={fadeUp} className="grid gap-4 sm:grid-cols-2">
        {[
          { href: '/mentor/notes', icon: FileText, label: 'Candidate Scrutiny Notes', desc: 'Record dossier findings & consultation logs' },
          { href: '/mentor/students', icon: Activity, label: 'Track Cohort Progress', desc: 'Inspect CAP completion & marksheet status' },
        ].map((action) => {
          const Icon = action.icon
          return (
            <button
              key={action.href}
              onClick={() => router.push(action.href)}
              className="flex items-center gap-3.5 p-3.5 bg-card rounded-xl border border-border hover:border-primary/40 hover:bg-accent/40 transition-all text-left shadow-xs group"
            >
              <div className="h-10 w-10 rounded-xl bg-primary/10 border border-primary/20 flex items-center justify-center flex-shrink-0 group-hover:bg-primary group-hover:text-primary-foreground transition-colors">
                <Icon className="w-5 h-5 text-primary group-hover:text-primary-foreground transition-colors" />
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-xs font-semibold text-foreground">{action.label}</p>
                <p className="text-[11px] text-muted-foreground truncate mt-0.5">{action.desc}</p>
              </div>
              <ChevronRight className="w-4 h-4 text-muted-foreground flex-shrink-0" />
            </button>
          )
        })}
      </motion.div>

      {/* Institutional Mentorship Guidance */}
      <motion.div variants={fadeUp}>
        <Card className="bg-card border-border shadow-xs">
          <CardContent className="p-5">
            <div className="flex items-start gap-4">
              <div className="h-10 w-10 rounded-xl bg-primary/10 border border-primary/20 flex items-center justify-center flex-shrink-0">
                <Lightbulb className="w-5 h-5 text-primary" />
              </div>
              <div>
                <h3 className="text-xs font-display font-bold text-foreground">Scrutinizer Quality Guidelines</h3>
                <p className="text-xs text-muted-foreground mt-1 leading-relaxed">
                  Verify domicile documents against State Board division criteria. For candidates with discrepancies in marksheet or caste validity certificates, enter explicit defect notes before forwarding recommendations to central administration.
                </p>
                <div className="flex gap-2.5 mt-3">
                  <Badge variant="outline" className="gap-1 text-[10px] font-mono">
                    <CheckCircle className="w-3 h-3 text-emerald-600" /> {notesCount} notes logged
                  </Badge>
                  <Badge variant="outline" className="gap-1 text-[10px] font-mono">
                    <Calendar className="w-3 h-3 text-primary" /> {meetingsScheduled} sessions scheduled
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
