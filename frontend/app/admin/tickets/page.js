'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Ticket, CheckCircle } from 'lucide-react'
import { admin as adminApi } from '@/lib/api'

export default function AdminTickets() {
  const [tickets, setTickets] = useState([])
  const [summary, setSummary] = useState(null)

  useEffect(() => {
    async function load() {
      try {
        const [ticketList, ticketSummary] = await Promise.all([
          adminApi.listTickets(),
          adminApi.ticketSummary(),
        ])
        setTickets(ticketList || [])
        setSummary(ticketSummary)
      } catch (e) { console.error(e) }
    }
    load()
  }, [])

  const stats = [
    { label: 'Open', value: summary?.open ?? 0, className: 'text-amber-600 dark:text-amber-400' },
    { label: 'In Progress', value: summary?.in_progress ?? 0, className: 'text-indigo-600 dark:text-indigo-400' },
    { label: 'Resolved', value: summary?.resolved ?? 0, className: 'text-emerald-600 dark:text-emerald-400' },
  ]

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Support Tickets</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">Manage student support requests</p>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        {stats.map((s) => (
          <Card key={s.label}>
            <CardContent className="p-6 text-center">
              <p className={`text-3xl font-bold ${s.className}`}>{s.value}</p>
              <p className="text-sm text-slate-500 mt-1">{s.label}</p>
            </CardContent>
          </Card>
        ))}
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Recent Tickets</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/50">
                  <th className="text-left py-3 px-4 font-medium text-slate-500">ID</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Subject</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Department</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Priority</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Status</th>
                </tr>
              </thead>
              <tbody>
                {tickets.slice(0, 20).map((t) => (
                  <tr key={t.id} className="border-b border-slate-100 dark:border-slate-800">
                    <td className="py-3 px-4 text-slate-900 dark:text-white font-medium">{String(t.id).slice(0, 8)}</td>
                    <td className="py-3 px-4 text-slate-600 dark:text-slate-400">{t.subject}</td>
                    <td className="py-3 px-4 text-slate-600 dark:text-slate-400">{t.department || '—'}</td>
                    <td className="py-3 px-4">
                      <Badge variant={t.priority === 'high' ? 'destructive' : t.priority === 'medium' ? 'warning' : 'secondary'}>
                        {t.priority}
                      </Badge>
                    </td>
                    <td className="py-3 px-4">
                      <Badge variant={t.status === 'resolved' ? 'success' : t.status === 'in_progress' ? 'info' : 'warning'}>
                        {(t.status || '').replace('_', ' ')}
                      </Badge>
                    </td>
                  </tr>
                ))}
                {tickets.length === 0 && (
                  <tr><td colSpan={5} className="py-10 text-center text-slate-500">No tickets yet</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
