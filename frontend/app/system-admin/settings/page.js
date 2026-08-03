'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Settings, Save, Loader2 } from 'lucide-react'
import AppShell from '@/components/AppShell'

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'

export default function SysAdminSettings() {
  return <AppShell><SysAdminSettingsContent /></AppShell>
}

function SysAdminSettingsContent() {
  const [config, setConfig] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    async function load() {
      try {
        const token = localStorage.getItem('token')
        const res = await fetch(`${API_BASE}/sysadmin/config`, {
          headers: { Authorization: `Bearer ${token}` }
        })
        if (res.ok) {
          setConfig(await res.json())
        }
      } catch (e) {
        console.error('Failed to load system settings', e)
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
        <span className="ml-2 text-muted-foreground">Loading system settings...</span>
      </div>
    )
  }

  const appSettings = [
    { label: 'Platform Name', value: config?.app?.name || 'Saarthi' },
    { label: 'Version', value: config?.app?.version || '1.0.0' },
    { label: 'Environment', value: config?.app?.environment || 'development' },
    { label: 'Max Upload Size (MB)', value: String(config?.limits?.max_upload_mb || '10') },
    { label: 'JWT Expiry (minutes)', value: String(config?.limits?.jwt_expiry_minutes || '60') },
  ]

  const featureFlags = [
    { label: 'Admin Dashboard', enabled: config?.features?.admin_dashboard ?? true },
    { label: 'Document Auto-Verification', enabled: config?.features?.document_verification ?? true },
    { label: 'RAG Search & AI Assistance', enabled: config?.features?.rag_search ?? true },
    { label: 'Escalation Agent', enabled: config?.features?.escalation_agent ?? true },
    { label: 'Vector Database (ChromaDB)', enabled: config?.features?.vector_db ?? true },
  ]

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">System Settings</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">Configure platform settings</p>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>General Config</CardTitle>
            <CardDescription>Active platform configuration values</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {appSettings.map((s) => (
              <div key={s.label}>
                <label className="text-sm font-medium text-slate-700 dark:text-slate-300">{s.label}</label>
                <Input defaultValue={s.value} disabled className="mt-1 bg-slate-50 dark:bg-slate-800" />
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Feature Flags</CardTitle>
            <CardDescription>Backend environment feature toggles</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {featureFlags.map((f) => (
              <div key={f.label} className="flex items-center justify-between py-2 border-b border-border/50">
                <span className="text-sm text-slate-700 dark:text-slate-300">{f.label}</span>
                <Badge variant={f.enabled ? 'success' : 'secondary'}>{f.enabled ? 'Enabled' : 'Disabled'}</Badge>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      <div className="flex justify-end">
        <Button disabled><Save className="w-4 h-4 mr-2" /> Settings (Read-Only via ENV)</Button>
      </div>
    </div>
  )
}
