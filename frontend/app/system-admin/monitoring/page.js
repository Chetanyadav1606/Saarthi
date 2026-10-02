'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Activity, Server, Database, Cpu, Wifi, Loader2, RefreshCw } from 'lucide-react'
import AppShell from '@/components/AppShell'

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'

export default function SysAdminMonitoring() {
  return <AppShell><SysAdminMonitoringContent /></AppShell>
}

function SysAdminMonitoringContent() {
  const [health, setHealth] = useState(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)

  const loadHealth = async (isRefresh = false) => {
    if (isRefresh) setRefreshing(true)
    else setLoading(true)
    try {
      const token = localStorage.getItem('token')
      const res = await fetch(`${API_BASE}/health`, {
        headers: { Authorization: `Bearer ${token}` }
      })
      if (res.ok) {
        setHealth(await res.json())
      }
    } catch (e) {
      console.error('Failed to load health status', e)
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }

  useEffect(() => {
    loadHealth() // eslint-disable-line react-hooks/set-state-in-effect
  }, [])

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[50vh]">
        <Loader2 className="w-8 h-8 animate-spin text-muted-foreground" />
        <span className="ml-2 text-muted-foreground">Loading health status...</span>
      </div>
    )
  }

  const dbConnected = health?.database === 'connected'
  const ollamaConnected = health?.ollama?.status === 'healthy' || health?.ollama?.status === 'connected'
  const vectorOk = health?.vector_store && typeof health.vector_store === 'object' && !health.vector_store.error

  const services = [
    { name: 'API Server', status: 'healthy', uptime: '99.9%', icon: Server },
    { name: 'Database (PostgreSQL)', status: dbConnected ? 'healthy' : 'disconnected', uptime: '99.95%', icon: Database, detail: health?.database },
    { name: 'Vector Store (ChromaDB)', status: vectorOk ? 'healthy' : 'error', uptime: '99.8%', icon: Cpu, detail: vectorOk ? `Documents: ${health.vector_store.document_count || 0}` : 'Error checking ChromaDB' },
    { name: 'Ollama Integration', status: ollamaConnected ? 'healthy' : 'disconnected', uptime: '-', icon: Cpu, detail: health?.ollama?.status },
  ]

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">System Monitoring</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">Platform health and performance metrics</p>
        </div>
        <button onClick={() => loadHealth(true)} disabled={refreshing} className="p-2 rounded-lg border hover:bg-accent transition-all">
          {refreshing ? <Loader2 className="w-4 h-4 animate-spin" /> : <RefreshCw className="w-4 h-4" />}
        </button>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Service Status</CardTitle>
            <CardDescription>Current health of all services</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {services.map((s) => {
              const Icon = s.icon
              const isHealthy = s.status === 'healthy'
              return (
                <div key={s.name} className="flex items-center justify-between p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50">
                  <div className="flex items-center gap-3">
                    <Icon className="w-5 h-5 text-slate-600 dark:text-slate-400" />
                    <div>
                      <p className="text-sm font-medium text-slate-900 dark:text-white">{s.name}</p>
                      {s.detail && <p className="text-xs text-muted-foreground">{s.detail}</p>}
                      <p className="text-[10px] text-slate-400">Uptime: {s.uptime}</p>
                    </div>
                  </div>
                  <Badge variant={isHealthy ? 'success' : 'destructive'}>{s.status}</Badge>
                </div>
              )
            })}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Quick Diagnostics</CardTitle>
            <CardDescription>System administration tasks</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {[
              { label: 'Clear Cache', desc: 'Flush Redis cache' },
              { label: 'Re-index Knowledge Base', desc: 'Rebuild ChromaDB vectors' },
              { label: 'Run DB Backup', desc: 'Manual PostgreSQL backup' },
              { label: 'System Health Check', desc: 'Run diagnostics' },
            ].map((action) => (
              <div key={action.label} className="flex items-center justify-between p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50 cursor-pointer hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors">
                <div>
                  <p className="text-sm font-medium text-slate-900 dark:text-white">{action.label}</p>
                  <p className="text-xs text-slate-500">{action.desc}</p>
                </div>
                <Activity className="w-4 h-4 text-slate-400" />
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
