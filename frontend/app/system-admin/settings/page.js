'use client'

import AppShell from '@/components/AppShell'
import { Badge } from '@/components/ui/badge'
import { ErrorState, ListSkeleton, PageHeader, Panel } from '@/components/shared'
import { useApi } from '@/lib/api'
import { withSystemAdminRoute } from '@/lib/protected-route'
import { humanize } from '@/lib/status'

const LABELS = {
  rag_search: 'Knowledge search', vector_db: 'Search database', escalation_agent: 'Hand over chats to staff',
  max_upload_mb: 'Largest upload', jwt_expiry_minutes: 'Sign-in session length', debug: 'Debug mode',
}
const UNITS = { max_upload_mb: 'MB', jwt_expiry_minutes: 'minutes' }
const TITLES = { app: 'Application', features: 'Features', limits: 'Limits' }

function Configuration() {
  const { data, error, mutate } = useApi('/sysadmin/config')
  if (error) return <ErrorState message="The configuration could not be loaded." onRetry={() => mutate()} />
  if (!data) return <ListSkeleton />
  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title="Configuration" description="How this server is set up. Values come from the server environment and are changed there, not here." />
      <div className="space-y-6">
        {Object.entries(data).map(([section, values]) => (
          <Panel key={section} title={TITLES[section] || humanize(section)}>
            <dl className="-my-3 divide-y divide-border">
              {Object.entries(values).map(([key, value]) => (
                <div key={key} className="flex items-center justify-between gap-4 py-3">
                  <dt>{LABELS[key] || humanize(key)}</dt>
                  <dd className="text-right font-medium">
                    {typeof value === 'boolean' ? <Badge variant={value ? 'success' : 'secondary'}>{value ? 'On' : 'Off'}</Badge> : [String(value), UNITS[key]].filter(Boolean).join(' ')}
                  </dd>
                </div>
              ))}
            </dl>
          </Panel>
        ))}
      </div>
    </div>
  )
}

function ConfigurationPage() {
  return <AppShell><Configuration /></AppShell>
}

export default withSystemAdminRoute(ConfigurationPage)
