'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Activity, Server, Database, Cpu, RefreshCw } from 'lucide-react'
import { chat as chatApi } from '@/lib/api'
import { withSystemAdminRoute } from '@/lib/protected-route'

function SysAdminMonitoring() {
  const [health, setHealth] = useState(null)
  const [loading, setLoading] = useState(true)

  async function load() {
    setLoading(true)
    try {
      setHealth(await chatApi.health())
    } catch (e) {
      console.error('Health check failed', e)
      setHealth(null)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    async function init() {
      await load()
    }
    init()
  }, [])

  const ollama = health?.ollama || {}
  const vector = health?.vector_store || {}
  const agent = health?.agent_graph || {}

  const services = [
    { name: 'API Server', status: health ? 'healthy' : 'unreachable', detail: health ? 'responding' : 'backend offline?', icon: Server },
    { name: 'Vector Store', status: vector.status || 'unknown', detail: vector.document_count != null ? `${vector.document_count} docs · ${vector.embedding_model || ''}` : vector.message || '', icon: Database },
    { name: 'Ollama', status: ollama.status || 'unknown', detail: (ollama.available_models || []).join(', ') || '', icon: Cpu },
    { name: 'Agent Graph', status: agent.status || 'unknown', detail: Array.isArray(agent.nodes) ? `${agent.nodes.length} nodes` : '', icon: Activity },
  ]

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">System Monitoring</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">Live platform health from backend diagnostics</p>
        </div>
        <Button variant="outline" size="sm" onClick={load} disabled={loading}>
          <RefreshCw className={`w-3.5 h-3.5 mr-1.5 ${loading ? 'animate-spin' : ''}`} /> Re-check
        </Button>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Service Status</CardTitle>
            <CardDescription>Current health of all services</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {loading ? (
              <p className="text-sm text-slate-500 text-center py-6">Checking services…</p>
            ) : services.map((s) => {
              const Icon = s.icon
              const ok = ['healthy', 'connected', 'compiled'].includes(s.status)
              return (
                <div key={s.name} className="flex items-center justify-between p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50">
                  <div className="flex items-center gap-3 min-w-0">
                    <Icon className="w-5 h-5 text-slate-600 dark:text-slate-400 flex-shrink-0" />
                    <div className="min-w-0">
                      <p className="text-sm font-medium text-slate-900 dark:text-white">{s.name}</p>
                      {s.detail && <p className="text-xs text-slate-500 truncate">{s.detail}</p>}
                    </div>
                  </div>
                  <Badge variant={ok ? 'success' : 'warning'}>{s.status}</Badge>
                </div>
              )
            })}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Agent Graph</CardTitle>
            <CardDescription>LangGraph nodes</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex flex-wrap gap-2">
              {(agent.nodes || []).map((n) => (
                <Badge key={n} variant="secondary">{n}</Badge>
              ))}
              {(!agent.nodes || agent.nodes.length === 0) && (
                <p className="text-sm text-slate-500">No graph info - {agent.message || 'run a health check'}</p>
              )}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}

export default withSystemAdminRoute(SysAdminMonitoring)
