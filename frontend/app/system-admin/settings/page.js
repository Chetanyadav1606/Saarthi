'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Settings } from 'lucide-react'
import { sysadmin as sysadminApi } from '@/lib/api'
import { withSystemAdminRoute } from '@/lib/protected-route'

function SysAdminSettings() {
  const [config, setConfig] = useState(null)

  useEffect(() => {
    sysadminApi.config()
      .then(setConfig)
      .catch(e => console.error('Failed to load config', e))
  }, [])

  const app = config?.app || {}
  const features = config?.features || {}
  const limits = config?.limits || {}

  const general = [
    { label: 'Platform Name', value: app.name || '—' },
    { label: 'Version', value: app.version || '—' },
    { label: 'Environment', value: app.environment || '—' },
    { label: 'Debug Mode', value: app.debug ? 'On' : 'Off' },
    { label: 'Max Upload Size (MB)', value: limits.max_upload_mb ?? '—' },
    { label: 'JWT Expiry (mins)', value: limits.jwt_expiry_minutes ?? '—' },
  ]

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">System Settings</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Live backend configuration (read-only — changes require editing the backend .env)
        </p>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>General</CardTitle>
            <CardDescription>Basic platform configuration</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {general.map((s) => (
              <div key={s.label} className="flex items-center justify-between py-1.5 border-b border-border/50 last:border-0">
                <span className="text-sm text-slate-700 dark:text-slate-300">{s.label}</span>
                <span className="text-sm font-medium text-foreground">{String(s.value)}</span>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Feature Flags</CardTitle>
            <CardDescription>Enabled platform features</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {Object.entries(features).length === 0 && (
              <p className="text-sm text-slate-500">Loading...</p>
            )}
            {Object.entries(features).map(([key, enabled]) => (
              <div key={key} className="flex items-center justify-between py-2">
                <span className="text-sm text-slate-700 dark:text-slate-300 capitalize">{key.replace(/_/g, ' ')}</span>
                <Badge variant={enabled ? 'success' : 'secondary'}>{enabled ? 'Enabled' : 'Disabled'}</Badge>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}

export default withSystemAdminRoute(SysAdminSettings)
