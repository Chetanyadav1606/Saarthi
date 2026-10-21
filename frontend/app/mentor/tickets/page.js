'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Ticket, Loader2, MessageSquare, PlayCircle, CheckCircle } from 'lucide-react'
import AppShell from '@/components/AppShell'
import { useToast } from '@/components/ui/Toast'
import { tickets as ticketsApi } from '@/lib/api'
import { withMentorRoute } from '@/lib/protected-route'
import TicketActionsMenu from '@/components/TicketActionsMenu'
import MessageUserDialog from '@/components/MessageUserDialog'
import { formatRelativeTime } from '@/lib/time'

function getPriorityBadge(p) {
  const clean = String(p).toLowerCase()
  return clean === 'high' || clean === 'urgent' ? 'destructive' : clean === 'medium' ? 'warning' : 'secondary'
}

function getStatusBadge(s) {
  const clean = String(s).toLowerCase()
  return clean === 'resolved' || clean === 'closed' ? 'success' : clean === 'in_progress' ? 'info' : clean === 'assigned' ? 'info' : 'warning'
}

function statusLabel(s) {
  return String(s).replace(/_/g, ' ')
}

const FILTERS = [
  { key: 'all', label: 'All' },
  { key: 'active', label: 'Active' },
  { key: 'in_progress', label: 'In Progress' },
  { key: 'resolved', label: 'Resolved' },
]

function MentorTickets() {
  return <AppShell><MentorTicketsContent /></AppShell>
}

function MentorTicketsContent() {
  const { addToast } = useToast()
  const [tickets, setTickets] = useState([])
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState('all')
  const [msgTarget, setMsgTarget] = useState(null)

  async function loadTickets() {
    try {
      const data = await ticketsApi.myAssigned()
      setTickets(Array.isArray(data) ? data : [])
    } catch (e) {
      console.error('Failed to load assigned tickets', e)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadTickets() // eslint-disable-line react-hooks/set-state-in-effect
  }, [])

  async function handleStatus(t, status, label) {
    try {
      await ticketsApi.update(t.id, { status })
      addToast({ title: `Ticket ${label.toLowerCase()}`, message: `Ticket "${t.subject}" marked as ${label.toLowerCase()}.`, type: 'success' })
      await loadTickets()
    } catch (e) {
      addToast({ title: `Failed to ${label.toLowerCase()} ticket`, message: e.message || 'Something went wrong', type: 'error' })
    }
  }

  function buildActions(t) {
    return (
      <TicketActionsMenu
        items={[
          { label: 'Message Student', icon: <MessageSquare className="w-4 h-4" />, onClick: () => setMsgTarget({ id: t.user_id, name: t.student_name || 'Student' }) },
          ...(t.status !== 'in_progress' ? [{ label: 'Mark In Progress', icon: <PlayCircle className="w-4 h-4" />, onClick: () => handleStatus(t, 'in_progress', 'In Progress') }] : []),
          ...(t.status !== 'resolved' && t.status !== 'closed' ? [{ label: 'Mark as Resolved', icon: <CheckCircle className="w-4 h-4" />, onClick: () => handleStatus(t, 'resolved', 'Resolved') }] : []),
        ]}
      />
    )
  }

  const filtered = tickets.filter((t) => {
    if (filter === 'all') return true
    if (filter === 'active') return t.status === 'open' || t.status === 'assigned' || t.status === 'in_progress'
    return t.status === filter
  })

  const activeCount = tickets.filter(t => t.status === 'open' || t.status === 'assigned').length
  const progressCount = tickets.filter(t => t.status === 'in_progress').length
  const resolvedCount = tickets.filter(t => t.status === 'resolved' || t.status === 'closed').length

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-foreground">Active Tickets</h1>
        <p className="text-sm text-muted-foreground">Tickets assigned to you and their current status</p>
      </div>

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-3">
        <Card><CardContent className="p-6 text-center">
          <p className="text-3xl font-bold text-warning">{activeCount}</p>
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

      <div className="flex flex-wrap gap-2">
        {FILTERS.map((f) => (
          <button
            key={f.key}
            onClick={() => setFilter(f.key)}
            className={`px-3 py-1.5 rounded-full text-xs font-medium transition-all ${
              filter === f.key
                ? 'bg-primary text-primary-foreground shadow-sm'
                : 'bg-muted text-muted-foreground hover:bg-accent'
            }`}
          >
            {f.label}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="flex items-center justify-center py-16">
          <Loader2 className="w-8 h-8 animate-spin text-muted-foreground" />
          <span className="ml-2 text-muted-foreground">Loading tickets...</span>
        </div>
      ) : filtered.length === 0 ? (
        <Card>
          <CardContent className="py-16 text-center">
            <Ticket className="w-12 h-12 text-muted-foreground/40 mx-auto mb-3" />
            <p className="text-foreground font-medium">No tickets here</p>
            <p className="text-sm text-muted-foreground mt-1">Tickets assigned to you will appear here.</p>
          </CardContent>
        </Card>
      ) : (
        <Card>
          <CardHeader><CardTitle>Tickets</CardTitle></CardHeader>
          <CardContent className="p-0">
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border bg-muted/50">
                    <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Subject</th>
                    <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Student</th>
                    <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Department</th>
                    <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Priority</th>
                    <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Status</th>
                    <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Created</th>
                    <th className="text-right py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {filtered.map((t) => (
                    <tr key={t.id} className="border-b border-border hover:bg-accent/30 transition-colors">
                      <td className="py-3 px-4">
                        <p className="text-foreground font-medium">{t.subject}</p>
                        <p className="text-xs text-muted-foreground truncate max-w-xs">{t.description}</p>
                      </td>
                      <td className="py-3 px-4 text-muted-foreground">{t.student_name || 'Student'}</td>
                      <td className="py-3 px-4 text-muted-foreground">{t.department || 'General'}</td>
                      <td className="py-3 px-4"><Badge variant={getPriorityBadge(t.priority)}>{t.priority}</Badge></td>
                      <td className="py-3 px-4"><Badge variant={getStatusBadge(t.status)}>{statusLabel(t.status)}</Badge></td>
                      <td className="py-3 px-4 text-muted-foreground">
                        {t.created_at ? formatRelativeTime(t.created_at) : '-'}
                      </td>
                      <td className="py-3 px-4 text-right">{buildActions(t)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>
      )}

      <MessageUserDialog
        open={!!msgTarget}
        onOpenChange={(o) => !o && setMsgTarget(null)}
        receiverId={msgTarget?.id}
        receiverName={msgTarget?.name}
      />
    </div>
  )
}

export default withMentorRoute(MentorTickets)
