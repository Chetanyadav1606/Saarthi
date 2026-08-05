'use client'

import { useState, useEffect } from 'react'
import AppShell from '@/components/AppShell'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Key, Shield, Users, ChevronRight, ArrowLeft, Plus, Trash2,
  Check, X, Edit2, GraduationCap, Terminal, ClipboardList, Eye, Loader2
} from 'lucide-react'
import { useRouter } from 'next/navigation'
import { ROLE_PERMISSIONS } from '@/lib/roles'

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'

const ROLE_ICONS = {
  student: GraduationCap,
  admin: Shield,
  mentor: Users,
  department_coordinator: ClipboardList,
  system_admin: Terminal,
}

const ROLE_GRADIENTS = {
  student: 'bg-primary',
  admin: 'bg-primary',
  mentor: 'bg-primary',
  department_coordinator: 'bg-primary',
  system_admin: 'bg-primary',
}

const ROLES_DATA = [
  { name: 'student', description: 'Admission applicants and enrolled students', users: 245, system: false },
  { name: 'admin', description: 'Admission operations managers, document verification', users: 8, system: false },
  { name: 'mentor', description: 'Faculty mentors guiding assigned students', users: 25, system: false },
  { name: 'department_coordinator', description: 'Department-level admission coordinators', users: 6, system: false },
  { name: 'system_admin', description: 'Full platform administration and infrastructure', users: 2, system: true },
]

const ALL_PERMISSIONS = [
  { group: 'Dashboard', perms: ['view_own_dashboard', 'view_admin_dashboard', 'view_mentor_dashboard', 'view_coordinator_dashboard'] },
  { group: 'Admissions', perms: ['view_admission', 'apply_admission', 'view_all_applications', 'approve_applications', 'review_applications'] },
  { group: 'Documents', perms: ['upload_documents', 'verify_documents', 'view_student_progress'] },
  { group: 'Users', perms: ['manage_own_profile', 'manage_all_students', 'view_assigned_students', 'view_department_students'] },
  { group: 'Tasks', perms: ['view_tasks', 'complete_tasks', 'schedule_meetings'] },
  { group: 'Communication', perms: ['chat_with_ai', 'communicate_with_students', 'communicate_with_applicants', 'manage_announcements'] },
  { group: 'Knowledge', perms: ['view_knowledge_base', 'manage_knowledge_base'] },
  { group: 'Tickets', perms: ['create_tickets', 'view_own_tickets', 'manage_tickets'] },
  { group: 'System', perms: ['full_access', 'manage_users', 'manage_roles', 'manage_permissions', 'view_audit_logs', 'manage_system_config', 'monitor_infrastructure', 'manage_backups'] },
]

const container = { hidden: { opacity: 0 }, show: { opacity: 1, transition: { staggerChildren: 0.05 } } }
const fadeUp = { hidden: { opacity: 0, y: 12 }, show: { opacity: 1, y: 0 } }

export default function SysAdminRolesPage() {
  return <AppShell><SysAdminRolesContent /></AppShell>
}

function SysAdminRolesContent() {
  const router = useRouter()
  const [selectedRole, setSelectedRole] = useState(null)
  const [showMatrix, setShowMatrix] = useState(false)
  const [rolesData, setRolesData] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    async function load() {
      try {
        const token = localStorage.getItem('token')
        const res = await fetch(`${API_BASE}/sysadmin/roles`, {
          headers: { Authorization: `Bearer ${token}` }
        })
        if (res.ok) {
          const data = await res.json()
          const mapped = data.map(r => ({
            name: r.name,
            description: r.description || (ROLES_DATA.find(d => d.name === r.name)?.description || ''),
            users: r.user_count,
            system: r.is_system,
          }))
          setRolesData(mapped)
        }
      } catch (e) {
        console.error('Failed to load roles', e)
        setRolesData(ROLES_DATA)
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [])

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[50vh]">
        <Loader2 className="w-8 h-8 animate-spin text-muted-foreground" />
        <span className="ml-2 text-muted-foreground">Loading roles...</span>
      </div>
    )
  }

  return (
    <motion.div variants={container} initial="hidden" animate="show" className="space-y-6">
      {/* Header */}
      <motion.div variants={fadeUp} className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <button onClick={() => router.push('/system-admin')} className="p-2 -ml-2 rounded-lg hover:bg-accent transition-colors">
            <ArrowLeft className="w-5 h-5 text-muted-foreground" />
          </button>
          <div>
            <h1 className="text-2xl font-bold text-foreground">Roles & Permissions</h1>
            <p className="text-sm text-muted-foreground">Enterprise RBAC configuration</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant={showMatrix ? 'default' : 'outline'}
            size="sm"
            onClick={() => setShowMatrix(!showMatrix)}
            className="gap-1.5"
          >
            <Eye className="w-3.5 h-3.5" />
            {showMatrix ? 'Hide Matrix' : 'Permission Matrix'}
          </Button>
        </div>
      </motion.div>

      {/* Role Cards */}
      <motion.div variants={fadeUp} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {rolesData.map(role => {
          const Icon = ROLE_ICONS[role.name] || Shield
          const gradient = ROLE_GRADIENTS[role.name] || 'bg-primary'
          const permissions = ROLE_PERMISSIONS[role.name] || []
          const isSelected = selectedRole === role.name

          return (
            <motion.div key={role.name} variants={fadeUp}>
              <Card
                className={`cursor-pointer transition-all duration-200 hover:shadow-elevated ${
                  isSelected ? 'ring-2 ring-primary shadow-elevated' : ''
                }`}
                onClick={() => setSelectedRole(isSelected ? null : role.name)}
              >
                <CardContent className="p-5">
                  <div className="flex items-start justify-between mb-3">
                    <div className="h-10 w-10 rounded-xl bg-primary flex items-center justify-center shadow-sm">
                      <Icon className="w-5 h-5 text-primary-foreground" />
                    </div>
                    <div className="flex items-center gap-1.5">
                      {role.system && (
                        <Badge variant="destructive" className="text-[10px]">System</Badge>
                      )}
                      <Badge variant="secondary" className="text-[10px]">{role.users} users</Badge>
                    </div>
                  </div>
                  <h3 className="text-base font-semibold text-foreground capitalize mb-0.5">
                    {role.name.replace(/_/g, ' ')}
                  </h3>
                  <p className="text-xs text-muted-foreground mb-3">{role.description}</p>
                  <div className="flex items-center justify-between">
                    <span className="text-xs text-muted-foreground">{permissions.length} permissions</span>
                    <ChevronRight className={`w-4 h-4 text-muted-foreground transition-transform ${isSelected ? 'rotate-90' : ''}`} />
                  </div>
                </CardContent>
              </Card>
            </motion.div>
          )
        })}
      </motion.div>

      {/* Selected Role Permissions */}
      <AnimatePresence>
        {selectedRole && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
          >
            <Card>
              <CardHeader className="pb-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Key className="w-4 h-4 text-primary" />
                    <CardTitle className="text-base capitalize">{selectedRole.replace(/_/g, ' ')} Permissions</CardTitle>
                  </div>
                  <Badge variant="outline">{(ROLE_PERMISSIONS[selectedRole] || []).length} active</Badge>
                </div>
              </CardHeader>
              <CardContent>
                <div className="flex flex-wrap gap-2">
                  {(ROLE_PERMISSIONS[selectedRole] || []).map(perm => (
                    <div key={perm} className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-50 dark:bg-emerald-500/10 border border-emerald-200 dark:border-emerald-800">
                      <Check className="w-3 h-3 text-emerald-600 dark:text-emerald-400" />
                      <span className="text-xs font-medium text-emerald-700 dark:text-emerald-300">{perm.replace(/_/g, ' ')}</span>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Permission Matrix */}
      <AnimatePresence>
        {showMatrix && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
          >
            <Card>
              <CardHeader className="pb-3">
                <div className="flex items-center gap-2">
                  <Shield className="w-4 h-4 text-primary" />
                  <CardTitle className="text-base">Permission Matrix</CardTitle>
                </div>
                <CardDescription>Visual overview of role-permission assignments</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="border-b border-border">
                        <th className="text-left py-2 px-3 font-medium text-muted-foreground sticky left-0 bg-card z-10 min-w-[180px]">Permission</th>
                        {rolesData.map(r => (
                          <th key={r.name} className="text-center py-2 px-2 font-medium text-muted-foreground capitalize whitespace-nowrap">
                            {r.name.replace(/_/g, ' ')}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {ALL_PERMISSIONS.map(group => (
                        <>
                          <tr key={group.group}>
                            <td colSpan={rolesData.length + 1} className="py-2 px-3 font-semibold text-foreground bg-accent/30 text-[11px] uppercase tracking-wider">
                              {group.group}
                            </td>
                          </tr>
                          {group.perms.map(perm => (
                            <tr key={perm} className="border-b border-border/50 hover:bg-accent/20 transition-colors">
                              <td className="py-1.5 px-3 text-muted-foreground sticky left-0 bg-card z-10">
                                {perm.replace(/_/g, ' ')}
                              </td>
                              {rolesData.map(r => {
                                const hasIt = (ROLE_PERMISSIONS[r.name] || []).includes(perm) ||
                                  (r.name === 'system_admin' && (ROLE_PERMISSIONS[r.name] || []).includes('full_access'))
                                return (
                                  <td key={r.name} className="py-1.5 px-2 text-center">
                                    {hasIt ? (
                                      <span className="inline-flex items-center justify-center w-5 h-5 rounded bg-emerald-100 dark:bg-emerald-500/15">
                                        <Check className="w-3 h-3 text-emerald-600 dark:text-emerald-400" />
                                      </span>
                                    ) : (
                                      <span className="inline-flex items-center justify-center w-5 h-5 rounded bg-slate-100 dark:bg-slate-800">
                                        <X className="w-3 h-3 text-slate-300 dark:text-slate-600" />
                                      </span>
                                    )}
                                  </td>
                                )
                              })}
                            </tr>
                          ))}
                        </>
                      ))}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  )
}
