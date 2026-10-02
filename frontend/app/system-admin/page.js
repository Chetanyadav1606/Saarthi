'use client';
import { useState, useEffect } from 'react'
import { useAuth } from '@/lib/auth'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { motion } from 'framer-motion'
import AppShell from '@/components/AppShell'
import {
  Users, Key, Shield, Activity, Database,
  RefreshCw, Lock, Terminal, Server, HardDrive,
  Cpu, Zap, Globe, CheckCircle, AlertTriangle,
  ChevronRight, Wifi, Clock, BarChart3, Download,
  UserCog, FileText, AlertCircle, FolderOpen, Home,
  Settings, Cog, Sliders
} from 'lucide-react'
import { useRouter } from 'next/navigation'

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'

const container = {
  hidden: { opacity: 0 },
  show: {
    opacity: 1,
    transition: { staggerChildren: 0.04 }
  }
}

const fadeUp = {
  hidden: { opacity: 0, y: 16 },
  show: { opacity: 1, y: 0 }
}

const SERVICES = [
  { name: 'API Gateway', icon: Globe, status: 'operational', uptime: '99.9%', latency: '12ms' },
  { name: 'PostgreSQL DB', icon: Database, status: 'operational', uptime: '99.8%', latency: '3ms' },
  { name: 'Vector Store (ChromaDB)', icon: HardDrive, status: 'operational', uptime: '99.5%', latency: '45ms' },
  { name: 'Auth Service (JWT)', icon: Lock, status: 'operational', uptime: '99.9%', latency: '8ms' },
  { name: 'Redis Cache', icon: Zap, status: 'degraded', uptime: '97.2%', latency: '2ms' },
  { name: 'AI Pipeline (LangGraph)', icon: Cpu, status: 'operational', uptime: '99.7%', latency: '120ms' },
  { name: 'File Storage', icon: Server, status: 'operational', uptime: '99.9%', latency: '25ms' },
  { name: 'Email Service (SMTP)', icon: Mail, status: 'operational', uptime: '99.6%', latency: '180ms' },
]

function Mail(props) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" {...props}>
      <rect width="20" height="16" x="2" y="4" rx="2" />
      <path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7" />
    </svg>
  )
}

function MetricCard({ label, value, icon: Icon, color = 'indigo', change, delay = 0, onClick }) {
  const colors = {
    indigo: 'bg-indigo-100 dark:bg-indigo-500/10 text-indigo-600 dark:text-indigo-400',
    purple: 'bg-purple-100 dark:bg-purple-500/10 text-purple-600 dark:text-purple-400',
    blue: 'bg-blue-100 dark:bg-blue-500/10 text-blue-600 dark:text-blue-400',
    emerald: 'bg-emerald-100 dark:bg-emerald-500/10 text-emerald-600 dark:text-emerald-400',
    rose: 'bg-rose-100 dark:bg-rose-500/10 text-rose-600 dark:text-rose-400',
  }
  
  const interactiveStyles = onClick ? 'cursor-pointer hover:shadow-elevated hover:-translate-y-0.5 transition-all duration-200' : ''
  
  return (
    <motion.div variants={fadeUp} className={`stats-card ${interactiveStyles}`} onClick={onClick}>
      <div className="flex items-start justify-between">
        <div className="space-y-1">
          <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider">{label}</p>
          <p className="text-2xl font-bold text-foreground">{value}</p>
          {change && <p className="text-xs text-muted-foreground">{change}</p>}
        </div>
        <div className={`h-10 w-10 rounded-xl flex items-center justify-center flex-shrink-0 ${colors[color]}`}>
          <Icon className="w-5 h-5" />
        </div>
      </div>
    </motion.div>
  )
}

export default function SystemAdminDashboard() {
  return <AppShell><SystemAdminContent /></AppShell>
}

function SystemAdminContent() {
  const { user } = useAuth()
  const router = useRouter()
  const [dashboard, setDashboard] = useState(null)
  const [roles, setRoles] = useState([])
  const [health, setHealth] = useState(null)
  const [config, setConfig] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    async function load() {
      try {
        const token = localStorage.getItem('token')
        const headers = { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' }
        const [dashRes, rolesRes, healthRes, configRes] = await Promise.all([
          fetch(`${API_BASE}/sysadmin/dashboard`, { headers }),
          fetch(`${API_BASE}/sysadmin/roles`, { headers }),
          fetch(`${API_BASE}/health`), // Health is public, no token needed
          fetch(`${API_BASE}/sysadmin/config`, { headers }),
        ])
        if (dashRes.ok) setDashboard(await dashRes.json())
        if (rolesRes.ok) setRoles(await rolesRes.json())
        if (healthRes.ok) setHealth(await healthRes.json())
        if (configRes.ok) setConfig(await configRes.json())
      } catch (e) {
        console.error('Failed to load sysadmin data', e)
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [])

  if (loading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-64" />
        <div className="grid gap-4 md:grid-cols-4">
          {[...Array(4)].map((_, i) => <Skeleton key={i} className="h-28 rounded-xl" />)}
        </div>
      </div>
    )
  }

  const totalUsers = dashboard?.users?.total || 0
  const totalRoles = dashboard?.roles?.total || roles.length || 0
  const totalPermissions = dashboard?.permissions?.total || 0
  const auditEntries = dashboard?.audit_entries || 0
  const activeSessions = dashboard?.active_sessions || 0

  const getStatus = (backendStatus) => {
    if (backendStatus === 'connected' || backendStatus === 'healthy') return 'operational'
    if (backendStatus === 'not_configured') return 'offline'
    return 'degraded'
  }

  const dynamicServices = [
    { name: 'API Gateway', icon: Globe, status: 'operational', uptime: '99.9%', latency: 'Live' },
    { name: 'PostgreSQL DB', icon: Database, status: getStatus(health?.database), uptime: 'Live', latency: 'Live' },
    { name: 'Vector Store (ChromaDB)', icon: HardDrive, status: getStatus(health?.vector_store?.status || 'connected'), uptime: 'Live', latency: 'Live' },
    { name: 'Auth Service (JWT)', icon: Lock, status: 'operational', uptime: '99.9%', latency: 'Live' },
    { name: 'Redis Cache', icon: Zap, status: getStatus(health?.redis), uptime: 'Live', latency: 'Live' },
    { name: 'AI Pipeline (Ollama)', icon: Cpu, status: getStatus(health?.ollama?.status), uptime: 'Live', latency: 'Live' },
  ]

  const roleColors = {
    student: 'bg-indigo-500',
    admin: 'bg-blue-500',
    department_coordinator: 'bg-emerald-500',
    mentor: 'bg-amber-500',
    system_admin: 'bg-rose-500',
  }

  return (
    <motion.div variants={container} initial="hidden" animate="show" className="space-y-8">
      {/* Header */}
      <motion.div variants={fadeUp} className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5 mb-1">
            <div className="h-8 w-8 rounded-lg bg-primary flex items-center justify-center shadow-lg shadow-primary/20">
              <Terminal className="w-4 h-4 text-primary-foreground" />
            </div>
            <h1 className="text-2xl sm:text-3xl font-bold text-foreground">System Administration</h1>
          </div>
          <p className="text-muted-foreground">Enterprise platform control center with full infrastructure oversight</p>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant="destructive" className="gap-1.5 text-[10px]">
            <Lock className="w-3 h-3" /> Restricted Access
          </Badge>
          <Button variant="outline" size="sm" onClick={() => window.location.reload()}>
            <RefreshCw className="w-3.5 h-3.5 mr-1.5" /> Refresh
          </Button>
        </div>
      </motion.div>

      {/* Platform Metrics */}
      <motion.div variants={fadeUp} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard label="Total Users" value={totalUsers} icon={Users} color="indigo" change="Across all roles" onClick={() => router.push('/system-admin/users')} />
        <MetricCard label="System Roles" value={totalRoles} icon={Key} color="purple" change={`${totalPermissions} permissions`} onClick={() => router.push('/system-admin/roles')} />
        <MetricCard label="Active Sessions" value={activeSessions} icon={Activity} color="emerald" change="Currently online" />
        <MetricCard label="Audit Entries" value={auditEntries} icon={FileText} color="blue" change="Total logged actions" onClick={() => router.push('/system-admin/audit')} />
      </motion.div>

      {/* Infrastructure Grid */}
      <div className="grid gap-6 lg:grid-cols-3">
        {/* Service Health */}
        <motion.div variants={fadeUp} className="lg:col-span-2">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h2 className="section-title">Infrastructure Health</h2>
              <p className="section-desc">Real-time system status from /api/v1/health</p>
            </div>
            <Button variant="outline" size="sm" onClick={() => router.push('/system-admin/monitoring')}>
              <Activity className="w-3.5 h-3.5 mr-1.5" /> Monitoring
            </Button>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            {dynamicServices.map((svc, i) => {
              const SvgIcon = svc.icon
              const isOp = svc.status === 'operational'
              const isOff = svc.status === 'offline'
              
              let statusColor = 'bg-amber-100 dark:bg-amber-500/10 text-amber-600 dark:text-amber-400'
              let dotColor = 'bg-amber-500'
              if (isOp) {
                statusColor = 'bg-emerald-100 dark:bg-emerald-500/10 text-emerald-600 dark:text-emerald-400'
                dotColor = 'bg-emerald-500'
              } else if (isOff) {
                statusColor = 'bg-rose-100 dark:bg-rose-500/10 text-rose-600 dark:text-rose-400'
                dotColor = 'bg-rose-500'
              }
              
              return (
                <motion.div
                  key={svc.name}
                  variants={fadeUp}
                  className="bg-card rounded-xl border border-border p-4 hover:shadow-elevated transition-all"
                >
                  <div className="flex items-center gap-3 mb-2">
                    <div className={`h-8 w-8 rounded-lg flex items-center justify-center ${statusColor.split(' ')[0]} ${statusColor.split(' ')[1]}`}>
                      <SvgIcon className={`w-4 h-4 ${statusColor.split(' ')[2]} ${statusColor.split(' ')[3]}`} />
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium text-foreground truncate">{svc.name}</p>
                      <div className="flex items-center gap-2 mt-0.5">
                        <span className={`w-1.5 h-1.5 rounded-full ${dotColor}`} />
                        <span className={`text-xs font-medium capitalize ${statusColor.split(' ')[2]} ${statusColor.split(' ')[3]}`}>
                          {svc.status}
                        </span>
                      </div>
                    </div>
                    <div className="text-right">
                      <p className="text-xs font-mono text-foreground">{svc.uptime}</p>
                      <p className="text-[10px] text-muted-foreground">{svc.latency}</p>
                    </div>
                  </div>
                </motion.div>
              )
            })}
          </div>
        </motion.div>

        {/* Role Distribution + Security */}
        <motion.div variants={fadeUp} className="space-y-6">
          <Card>
            <CardHeader className="pb-3">
              <div className="flex items-center justify-between">
                <CardTitle>Role Distribution</CardTitle>
                <Button variant="ghost" size="sm" onClick={() => router.push('/system-admin/roles')}>
                  <Settings className="w-3.5 h-3.5" />
                </Button>
              </div>
              <CardDescription>Users by role</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-2">
                {roles.length > 0 ? roles.map((r) => (
                  <div key={r.id} className="flex items-center justify-between p-2.5 rounded-lg bg-accent/30">
                    <div className="flex items-center gap-2.5">
                      <div className={`w-2 h-2 rounded-full ${roleColors[r.name] || 'bg-slate-500'}`} />
                      <span className="text-sm font-medium text-foreground capitalize">{r.name.replace(/_/g, ' ')}</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="text-sm text-muted-foreground">{r.user_count || 0}</span>
                      {r.is_system && <Badge variant="secondary" className="text-[9px] px-1 py-0">SYS</Badge>}
                    </div>
                  </div>
                )) : (
                  <p className="text-sm text-muted-foreground text-center py-4">No role data</p>
                )}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle>Security Status</CardTitle>
              <CardDescription>Live Platform Configuration</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2">
              {[
                { label: 'Authentication', status: 'Active', icon: Lock, active: true },
                { label: 'JWT Expiry', status: config?.limits?.jwt_expiry_minutes ? `${config.limits.jwt_expiry_minutes} min` : 'Loading', icon: Clock, active: true },
                { label: 'Max Upload Size', status: config?.limits?.max_upload_mb ? `${config.limits.max_upload_mb} MB` : 'Loading', icon: HardDrive, active: true },
                { label: 'Document Verification', status: config?.features?.document_verification ? 'Enabled' : 'Disabled', icon: Shield, active: config?.features?.document_verification },
                { label: 'RAG Search', status: config?.features?.rag_search ? 'Enabled' : 'Disabled', icon: FileText, active: config?.features?.rag_search },
              ].map((item) => {
                const Icon = item.icon
                return (
                  <div key={item.label} className="flex items-center justify-between py-1.5">
                    <div className="flex items-center gap-2">
                      <Icon className="w-3.5 h-3.5 text-muted-foreground" />
                      <span className="text-xs text-muted-foreground">{item.label}</span>
                    </div>
                    <Badge variant={item.active ? "success" : "secondary"} className="text-[10px] px-1.5 py-0">
                      {item.status}
                    </Badge>
                  </div>
                )
              })}
            </CardContent>
          </Card>
        </motion.div>
      </div>

      {/* Quick Actions Grid */}
      <motion.div variants={fadeUp}>
        <h2 className="section-title mb-3">Platform Management</h2>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { label: 'User Management', href: '/system-admin/users', icon: Users, desc: 'Create, edit, delete users' },
            { label: 'Roles & Permissions', href: '/system-admin/roles', icon: Key, desc: 'Configure RBAC matrix' },
            { label: 'Audit Logs', href: '/system-admin/audit', icon: FileText, desc: 'View activity trail' },
            { label: 'System Monitoring', href: '/system-admin/monitoring', icon: Activity, desc: 'Infrastructure health' },
            { label: 'Platform Settings', href: '/system-admin/settings', icon: Settings, desc: 'Configure platform' },
            { label: 'Database Management', href: '/system-admin/monitoring', icon: Database, desc: 'DB stats & backups' },
          ].map((action) => {
            const Icon = action.icon
            return (
              <button
                key={action.label}
                onClick={() => router.push(action.href)}
                className="flex items-center gap-3 p-4 rounded-xl border border-border bg-card hover:shadow-elevated hover:-translate-y-0.5 transition-all text-left"
              >
                <div className="h-10 w-10 rounded-xl bg-primary flex items-center justify-center flex-shrink-0 shadow-sm">
                  <Icon className="w-5 h-5 text-primary-foreground" />
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-semibold text-foreground">{action.label}</p>
                  <p className="text-xs text-muted-foreground truncate">{action.desc}</p>
                </div>
                <ChevronRight className="w-4 h-4 text-muted-foreground flex-shrink-0" />
              </button>
            )
          })}
        </div>
      </motion.div>
    </motion.div>
  )
}
