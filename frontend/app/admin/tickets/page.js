'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Ticket, CheckCircle, Loader2 } from 'lucide-react'
import AppShell from '@/components/AppShell'

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'

function getPriorityBadge(p) {
  const clean = String(p).toLowerCase()
  return clean === 'high' || clean === 'urgent' ? 'destructive' : clean === 'medium' ? 'warning' : 'secondary'
}

function getStatusBadge(s) {
  const clean = String(s).toLowerCase()
  return clean === 'resolved' || clean === 'closed' ? 'success' : clean === 'in_progress' ? 'info' : 'warning'
}

function TicketCard({ t }) {
  const displayId = String(t.id).includes('-') ? `TKT-${String(t.id).substring(0, 8)}` : t.id
  return (
    <Card key={t.id}>
      <CardContent className="p-4">
        <div className="flex items-start justify-between mb-2">
          <span className="text-xs font-mono text-muted-foreground">{displayId}</span>
          <Badge variant={getPriorityBadge(t.priority)} className="text-[10px]">{t.priority}</Badge>
        </div>
        <p className="text-sm font-medium text-foreground">{t.subject}</p>
        <div className="flex items-center justify-between mt-2">
          <span className="text-xs text-muted-foreground">{t.department || t.dept || 'General'}</span>
          <Badge variant={getStatusBadge(t.status)} className="text-[10px]">{t.status.replace('_', ' ')}</Badge>
        </div>
      </CardContent>
    </Card>
  )
}

function TicketTableRow({ t }) {
  const displayId = String(t.id).includes('-') ? `TKT-${String(t.id).substring(0, 8)}` : t.id
  return (
    <tr key={t.id} className="border-b border-border hover:bg-accent/30 transition-colors">
      <td className="py-3 px-4 text-foreground font-medium">{displayId}</td>
      <td className="py-3 px-4 text-muted-foreground">{t.subject}</td>
      <td className="py-3 px-4 text-muted-foreground">{t.department || t.dept || 'General'}</td>
      <td className="py-3 px-4"><Badge variant={getPriorityBadge(t.priority)}>{t.priority}</Badge></td>
      <td className="py-3 px-4"><Badge variant={getStatusBadge(t.status)}>{t.status.replace('_', ' ')}</Badge></td>
    </tr>
  )
}

export default function AdminTickets() {
  return <AppShell><AdminTicketsContent /></AppShell>
}

function AdminTicketsContent() {
  const [tickets, setTickets] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    async function load() {
      try {
        const token = localStorage.getItem('token')
        const res = await fetch(`${API_BASE}/tickets/`, {
          headers: { Authorization: `Bearer ${token}` }
        })
        if (res.ok) {
          setTickets(await res.json())
        }
      } catch (e) {
        console.error('Failed to load tickets', e)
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
        <span className="ml-2 text-muted-foreground">Loading support tickets...</span>
      </div>
    )
  }

  const openCount = tickets.filter(t => t.status === 'open' || t.status === 'assigned').length
  const progressCount = tickets.filter(t => t.status === 'in_progress').length
  const resolvedCount = tickets.filter(t => t.status === 'resolved' || t.status === 'closed').length

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-foreground">Support Tickets</h1>
        <p className="text-sm text-muted-foreground">Manage student support requests</p>
      </div>

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-3">
        <Card><CardContent className="p-6 text-center">
          <p className="text-3xl font-bold text-warning">{openCount}</p>
          <p className="text-sm text-muted-foreground mt-1">Open</p>
        </CardContent></Card>
        <Card><CardContent className="p-6 text-center">
          <p className="text-3xl font-bold text-info">{progressCount}</p>
          <p className="text-sm text-muted-foreground mt-1">In Progress</p>
        </CardContent></Card>
        <Card><CardContent className="p-6 text-center">
          <p className="text-3xl font-bold text-success">{resolvedCount}</p>
          <p className="text-sm text-muted-foreground mt-1">Resolved / Closed</p>
        </CardContent></Card>
      </div>

      {/* Mobile card list */}
      <div className="md:hidden space-y-3">
        {tickets.length === 0 ? (
          <p className="text-center text-sm text-muted-foreground py-6">No support tickets found</p>
        ) : tickets.map(t => <TicketCard key={t.id} t={t} />)}
      </div>

      {/* Desktop table */}
      <Card className="hidden md:block">
        <CardHeader><CardTitle>Recent Tickets</CardTitle></CardHeader>
        <CardContent className="p-0">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border bg-muted/50">
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">ID</th>
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Subject</th>
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Department</th>
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Priority</th>
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Status</th>
                </tr>
              </thead>
              <tbody>
                {tickets.map(t => <TicketTableRow key={t.id} t={t} />)}
                {tickets.length === 0 && (
                  <tr>
                    <td colSpan={5} className="py-12 text-center text-muted-foreground">No support tickets found</td>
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
