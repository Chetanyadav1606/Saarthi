'use client'

import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Shield, Check, X } from 'lucide-react'
import AppShell from '@/components/AppShell'
import { withSystemAdminRoute } from '@/lib/protected-route'

function SysAdminPermissions() {
  return <AppShell><SysAdminPermissionsContent /></AppShell>
}

function SysAdminPermissionsContent() {
  const roles = [
    {
      name: 'Student',
      permissions: [
        'View Dashboard', 'Manage Profile', 'Apply Admission', 'Upload Documents',
        'View Tasks', 'Chat with AI', 'View Knowledge Base', 'Create Tickets',
      ],
    },
    {
      name: 'Admin',
      permissions: [
        'View Dashboard', 'Manage Students', 'View Applications', 'Verify Documents',
        'Manage Tickets', 'Manage Knowledge Base', 'Manage Mentors', 'View Analytics',
      ],
    },
    {
      name: 'Dept. Coordinator',
      permissions: [
        'View Dashboard', 'View Department Students', 'Review Applications',
        'Approve/Reject Applications', 'View Reports', 'Schedule Interviews',
      ],
    },
    {
      name: 'Faculty Mentor',
      permissions: [
        'View Dashboard', 'View Assigned Students', 'Add Mentor Notes',
        'Track Student Progress', 'Schedule Meetings', 'Message Students',
      ],
    },
    {
      name: 'System Admin',
      permissions: [
        'Full System Access', 'Manage Users', 'Manage Roles & Permissions',
        'View Audit Logs', 'Configure System', 'Monitor Infrastructure',
      ],
    },
  ]

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-foreground">Permissions Matrix</h1>
        <p className="text-sm text-muted-foreground">Role-based access control configuration</p>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b">
              <th className="text-left py-3 px-4 font-medium text-muted-foreground w-48">Permission</th>
              {roles.map((r) => (
                <th key={r.name} className="text-center py-3 px-3 font-medium text-muted-foreground min-w-[120px]">{r.name}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {[
              'View Dashboard', 'Manage Profile', 'Apply Admission', 'Upload Documents',
              'View Tasks', 'Chat with AI', 'View Knowledge Base', 'Create Tickets',
              'Manage Students', 'View Applications', 'Verify Documents', 'Manage Tickets',
              'Manage Knowledge Base', 'View Analytics', 'Manage Mentors',
              'View Department Students', 'Review Applications', 'Approve/Reject Applications',
              'View Reports', 'Schedule Interviews', 'View Assigned Students',
              'Add Mentor Notes', 'Track Student Progress', 'Schedule Meetings',
              'Full System Access', 'Manage Users', 'Manage Roles & Permissions',
              'View Audit Logs', 'Configure System', 'Monitor Infrastructure',
            ].map((perm) => (
              <tr key={perm} className="border-b hover:bg-accent/50 transition-colors">
                <td className="py-2.5 px-4 text-foreground">{perm}</td>
                {roles.map((r) => {
                  const has = r.permissions.includes(perm) || (r.name === 'System Admin' && perm.startsWith('Full'))
                  return (
                    <td key={r.name} className="text-center py-2.5 px-3">
                      {has ? (
                        <span className="inline-flex items-center justify-center w-6 h-6 rounded-full bg-emerald-100 dark:bg-emerald-900/30">
                          <Check className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
                        </span>
                      ) : (
                        <span className="inline-flex items-center justify-center w-6 h-6 rounded-full bg-slate-100 dark:bg-slate-800">
                          <X className="w-3.5 h-3.5 text-slate-400" />
                        </span>
                      )}
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Permission Groups</CardTitle>
          <CardDescription>Permissions are grouped by functional area</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[
              { name: 'Admission', perms: 'Apply, view, and manage admission applications', count: 4 },
              { name: 'Documents', perms: 'Upload, verify, and manage documents', count: 3 },
              { name: 'Tasks', perms: 'View, complete, and track onboarding tasks', count: 2 },
              { name: 'Users', perms: 'Manage users, roles, and permissions', count: 4 },
              { name: 'System', perms: 'Configure, monitor, and audit the platform', count: 5 },
              { name: 'Communication', perms: 'Chat, tickets, and messaging', count: 3 },
            ].map((group) => (
              <div key={group.name} className="p-4 rounded-lg bg-accent/50">
                <div className="flex items-center gap-2 mb-1">
                  <Shield className="w-4 h-4 text-indigo-500" />
                  <p className="font-medium text-foreground text-sm">{group.name}</p>
                </div>
                <p className="text-xs text-muted-foreground">{group.perms}</p>
                <p className="text-[10px] text-muted-foreground mt-1">{group.count} permissions</p>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}


export default withSystemAdminRoute(SysAdminPermissions)
