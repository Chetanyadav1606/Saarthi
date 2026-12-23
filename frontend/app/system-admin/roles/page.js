'use client'

import { Fragment } from 'react'
import { Check, Minus } from 'lucide-react'
import AppShell from '@/components/AppShell'
import { PageHeader } from '@/components/shared'
import { useApi } from '@/lib/api'
import { withSystemAdminRoute } from '@/lib/protected-route'
import { ROLE_LABELS, ROLE_PERMISSIONS } from '@/lib/roles'
import { humanize } from '@/lib/status'

const ROLES = Object.keys(ROLE_PERMISSIONS)

const GROUPS = [
  ['Admissions', ['apply_admission', 'view_admission', 'view_all_applications', 'review_applications', 'approve_applications', 'schedule_interviews']],
  ['Documents', ['upload_documents', 'verify_documents']],
  ['Students', ['view_department_students', 'view_assigned_students', 'view_student_progress', 'add_mentor_notes', 'manage_all_students', 'manage_mentors']],
  ['Tasks and fees', ['view_tasks', 'complete_tasks', 'view_payments']],
  ['Help and messages', ['chat_with_ai', 'view_knowledge_base', 'manage_knowledge_base', 'create_tickets', 'view_own_tickets', 'manage_tickets', 'manage_announcements']],
  ['Platform', ['manage_users', 'manage_roles', 'view_audit_logs', 'manage_system_config', 'monitor_infrastructure']],
]

function RolesPage() {
  const { data: roles } = useApi('/sysadmin/roles')
  const count = Object.fromEntries((roles || []).map((r) => [r.name, r.user_count]))

  return (
    <AppShell>
      <PageHeader title="Roles and permissions" description="What each role can do. To change someone's role, open Users." />
      <div className="overflow-x-auto rounded-xl border border-border bg-card" tabIndex={0} role="region" aria-label="Permissions by role">
        <table className="w-full min-w-[760px] text-sm">
          <thead>
            <tr className="border-b border-border">
              <th scope="col" className="px-5 py-4 text-left font-medium">Permission</th>
              {ROLES.map((r) => (
                <th key={r} scope="col" className="px-3 py-4 font-medium">
                  {ROLE_LABELS[r]}
                  <span className="block font-normal text-muted-foreground">{count[r] == null ? '–' : `${count[r]} ${count[r] === 1 ? 'person' : 'people'}`}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {GROUPS.map(([group, permissions]) => (
              <Fragment key={group}>
                <tr className="border-b border-border bg-muted/60">
                  <th scope="colgroup" colSpan={ROLES.length + 1} className="px-5 py-2 text-left font-semibold">{group}</th>
                </tr>
                {permissions.map((p) => (
                  <tr key={p} className="border-b border-border last:border-0">
                    <th scope="row" className="px-5 py-2.5 text-left font-normal">{humanize(p)}</th>
                    {ROLES.map((r) => {
                      const has = ROLE_PERMISSIONS[r].includes(p) || ROLE_PERMISSIONS[r].includes('full_access')
                      return (
                        <td key={r} className="px-3 py-2.5 text-center">
                          {has ? <Check aria-label="Yes" className="mx-auto h-4 w-4 text-success" /> : <Minus aria-label="No" className="mx-auto h-4 w-4 text-muted-foreground/40" />}
                        </td>
                      )
                    })}
                  </tr>
                ))}
              </Fragment>
            ))}
          </tbody>
        </table>
      </div>
    </AppShell>
  )
}

export default withSystemAdminRoute(RolesPage)
