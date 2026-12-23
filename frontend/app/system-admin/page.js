'use client'

import Link from 'next/link'
import { RefreshCw } from 'lucide-react'
import AppShell from '@/components/AppShell'
import { ErrorState, Figures, ListSkeleton, PageHeader, Panel } from '@/components/shared'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { useApi } from '@/lib/api'
import { withSystemAdminRoute } from '@/lib/protected-route'
import { ROLE_LABELS } from '@/lib/roles'

const UP = new Set(['connected', 'healthy', 'ok', 'ready'])

/** Only what /health actually measured; nothing here is assumed to be up. */
function services(health) {
  const read = (v) => (v && typeof v === 'object' ? v.status || (v.error ? 'error' : 'connected') : v || 'unknown')
  return [
    { name: 'Database', use: 'All records', status: read(health.database) },
    { name: 'Knowledge search', use: 'Answers in Ask Saarthi', status: read(health.vector_store) },
    { name: 'Document reading (Ollama)', use: 'Scanned documents and search', status: read(health.ollama) },
    { name: 'Cache (Redis)', use: 'Optional; speeds up dashboards', status: read(health.redis), optional: true },
  ].map((s) => ({ ...s, up: UP.has(String(s.status).toLowerCase()) }))
}

function SystemHome() {
  return <AppShell><Content /></AppShell>
}

function Content() {
  const dashboard = useApi('/sysadmin/dashboard')
  const roles = useApi('/sysadmin/roles')
  const health = useApi('/health', { refreshInterval: 60000 })
  const refresh = () => { dashboard.mutate(); roles.mutate(); health.mutate() }

  if (dashboard.error) return <ErrorState message="Could not load the system overview." onRetry={refresh} />
  if (!dashboard.data) return <ListSkeleton />

  const list = health.data ? services(health.data) : []
  const down = list.filter((s) => !s.up && !s.optional)

  return (
    <>
      <PageHeader
        title="System overview"
        description={!health.data ? 'Checking services.' : down.length ? `${down.map((s) => s.name).join(' and ')} ${down.length === 1 ? 'needs' : 'need'} attention.` : 'All required services are running.'}
      >
        <Button variant="outline" onClick={refresh} disabled={health.isValidating}>
          <RefreshCw className={`mr-2 h-4 w-4 ${health.isValidating ? 'animate-spin' : ''}`} /> Check again
        </Button>
      </PageHeader>
      <div className="space-y-6">
        <Figures items={[
          { label: 'Users', value: dashboard.data.users.total },
          { label: 'Roles', value: dashboard.data.roles.total },
          { label: 'Permissions', value: dashboard.data.permissions.total },
          { label: 'Environment', value: <span className="text-xl capitalize">{dashboard.data.app.environment}</span> },
        ]} />
        <div className="grid items-start gap-6 lg:grid-cols-2">
          <Panel title="Services">
            {health.error ? <ErrorState message="The health check did not respond." onRetry={() => health.mutate()} />
              : !health.data ? <ListSkeleton rows={4} />
              : (
                <ul className="-my-3 divide-y divide-border">
                  {list.map((s) => (
                    <li key={s.name} className="flex items-center justify-between gap-4 py-3">
                      <span>
                        <span className="block font-medium">{s.name}</span>
                        <span className="block text-sm text-muted-foreground">{s.use}</span>
                      </span>
                      <Badge variant={s.up ? 'success' : s.optional ? 'secondary' : 'destructive'}>{s.up ? 'Running' : 'Not available'}</Badge>
                    </li>
                  ))}
                </ul>
              )}
          </Panel>
          <Panel title="People by role" action={<Link href="/system-admin/users" className="text-sm font-medium text-primary hover:underline">Manage users</Link>}>
            {roles.error ? <ErrorState message="Could not load roles." onRetry={() => roles.mutate()} />
              : !roles.data ? <ListSkeleton rows={4} />
              : (
                <ul className="-my-3 divide-y divide-border">
                  {roles.data.map((r) => (
                    <li key={r.id} className="flex justify-between gap-4 py-3">
                      <span>{ROLE_LABELS[r.name] || r.name}</span>
                      <span className="font-semibold tabular-nums">{r.user_count}</span>
                    </li>
                  ))}
                </ul>
              )}
          </Panel>
        </div>
      </div>
    </>
  )
}

export default withSystemAdminRoute(SystemHome)
