'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { Search, Shield, Loader2 } from 'lucide-react'
import AppShell from '@/components/AppShell'

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'

export default function SysAdminAudit() {
  return <AppShell><SysAdminAuditContent /></AppShell>
}

function SysAdminAuditContent() {
  const [logs, setLogs] = useState([])
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')

  useEffect(() => {
    async function load() {
      try {
        const token = localStorage.getItem('token')
        const res = await fetch(`${API_BASE}/sysadmin/audit`, {
          headers: { Authorization: `Bearer ${token}` }
        })
        if (res.ok) {
          const data = await res.json()
          setLogs(data.logs || [])
          setMessage(data.message || '')
        }
      } catch (e) {
        console.error('Failed to load audit logs', e)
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
        <span className="ml-2 text-muted-foreground">Loading audit logs...</span>
      </div>
    )
  }

  const filtered = logs.filter(log =>
    (log.user || '').toLowerCase().includes(search.toLowerCase()) ||
    (log.action || '').toLowerCase().includes(search.toLowerCase()) ||
    (log.resource || '').toLowerCase().includes(search.toLowerCase())
  )

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Audit Logs</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">Track all system actions for compliance</p>
        </div>
        <Badge variant="destructive">Restricted</Badge>
      </div>

      <div className="relative max-w-sm">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
        <Input placeholder="Search audit logs..." value={search} onChange={e => setSearch(e.target.value)} className="pl-9" />
      </div>

      <Card>
        <CardContent className="p-0">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b bg-slate-50 dark:bg-slate-800/50">
                  <th className="text-left py-3 px-4 font-medium text-slate-500">User</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Action</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Resource</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Details</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Time</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Status</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((log, i) => (
                  <tr key={i} className="border-b border-slate-100 dark:border-slate-800">
                    <td className="py-3 px-4 text-slate-900 dark:text-white">{log.user}</td>
                    <td className="py-3 px-4 text-slate-600 dark:text-slate-400">{log.action}</td>
                    <td className="py-3 px-4 text-slate-600 dark:text-slate-400">{log.resource}</td>
                    <td className="py-3 px-4 text-slate-600 dark:text-slate-400 max-w-xs truncate">{log.details}</td>
                    <td className="py-3 px-4 text-slate-500 text-xs">{log.time}</td>
                    <td className="py-3 px-4">
                      <Badge variant={log.status === 'success' ? 'success' : 'destructive'} className="text-[10px]">{log.status}</Badge>
                    </td>
                  </tr>
                ))}
                {filtered.length === 0 && (
                  <tr>
                    <td colSpan={6} className="py-12 text-center text-muted-foreground">
                      <p>No audit logs found.</p>
                      {message && <p className="text-xs mt-1 text-slate-400">({message})</p>}
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
