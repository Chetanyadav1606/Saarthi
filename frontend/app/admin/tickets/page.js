'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Ticket, CheckCircle, Loader2, Zap, MessageSquare, Users, Trash2 } from 'lucide-react'
import AppShell from '@/components/AppShell'
import { withAdminRoute } from '@/lib/protected-route'
import { useToast } from '@/components/ui/Toast'
import { tickets as ticketsApi, admin as adminApi } from '@/lib/api'
import TicketActionsMenu from '@/components/TicketActionsMenu'
import MessageUserDialog from '@/components/MessageUserDialog'
import ConfirmDialog from '@/components/ConfirmDialog'

function getPriorityBadge(p) {
  const clean = String(p).toLowerCase()
  return clean === 'high' || clean === 'urgent' ? 'destructive' : clean === 'medium' ? 'warning' : 'secondary'
}

function getStatusBadge(s) {
  const clean = String(s).toLowerCase()
  return clean === 'resolved' || clean === 'closed' ? 'success' : clean === 'in_progress' ? 'info' : 'warning'
}

function TicketCard({ t, actions }) {
  const displayId = String(t.id).includes('-') ? `TKT-${String(t.id).substring(0, 8)}` : t.id
  return (
    <Card>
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
        <div className="flex items-center justify-between mt-2">
          <p className="text-xs text-muted-foreground">
            Mentor: <span className="text-foreground">{t.assigned_mentor_name || 'Unassigned'}</span>
          </p>
          {actions}
        </div>
      </CardContent>
    </Card>
  )
}

function TicketTableRow({ t, actions }) {
  const displayId = String(t.id).includes('-') ? `TKT-${String(t.id).substring(0, 8)}` : t.id
  return (
    <tr className="border-b border-border hover:bg-accent/30 transition-colors">
      <td className="py-3 px-4 text-foreground font-medium">{displayId}</td>
      <td className="py-3 px-4 text-muted-foreground">{t.subject}</td>
      <td className="py-3 px-4 text-muted-foreground">{t.department || t.dept || 'General'}</td>
      <td className="py-3 px-4 text-muted-foreground">{t.assigned_mentor_name || 'Unassigned'}</td>
      <td className="py-3 px-4"><Badge variant={getPriorityBadge(t.priority)}>{t.priority}</Badge></td>
      <td className="py-3 px-4"><Badge variant={getStatusBadge(t.status)}>{t.status.replace('_', ' ')}</Badge></td>
      <td className="py-3 px-4 text-right">{actions}</td>
    </tr>
  )
}

function AdminTickets() {
  return <AppShell><AdminTicketsContent /></AppShell>
}

function AdminTicketsContent() {
  const { addToast } = useToast()
  const [tickets, setTickets] = useState([])
  const [loading, setLoading] = useState(true)
  const [autoAlloting, setAutoAlloting] = useState(false)
  const [msgTarget, setMsgTarget] = useState(null)
  const [deleteTarget, setDeleteTarget] = useState(null)
  const [deleting, setDeleting] = useState(false)

  async function loadTickets() {
    try {
      const data = await ticketsApi.listAll()
      setTickets(Array.isArray(data) ? data : [])
    } catch (e) {
      console.error('Failed to load tickets', e)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadTickets() // eslint-disable-line react-hooks/set-state-in-effect
  }, [])

  async function handleResolve(t) {
    try {
      await ticketsApi.update(t.id, { status: 'resolved' })
      addToast({ title: 'Ticket resolved', message: `Ticket "${t.subject}" marked as resolved.`, type: 'success' })
      await loadTickets()
    } catch (e) {
      addToast({ title: 'Failed to resolve ticket', message: e.message || 'Something went wrong', type: 'error' })
    }
  }

  async function handleDelete() {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await ticketsApi.remove(deleteTarget.id)
      addToast({ title: 'Ticket deleted', message: 'The ticket has been deleted.', type: 'success' })
      setDeleteTarget(null)
      await loadTickets()
    } catch (e) {
      addToast({ title: 'Failed to delete ticket', message: e.message || 'Something went wrong', type: 'error' })
    } finally {
      setDeleting(false)
    }
  }

  async function handleAutoAllot() {
    setAutoAlloting(true)
    try {
      const data = await adminApi.autoAllotTickets()
      if (data.total_assigned === 0) {
        addToast({ title: 'Auto-Allot', message: data.message || 'No unassigned tickets', type: 'info' })
      } else {
        const parts = Object.entries(data.assigned || {}).map(([, v]) => `${v.mentor_name} (${v.count})`)
        addToast({
          title: `Auto-allotted ${data.total_assigned} ticket(s)`,
          message: parts.join(', '),
          type: 'success',
          duration: 6000,
        })
      }
      await loadTickets()
    } catch (e) {
      addToast({ title: 'Auto-allot failed', message: e.message || 'Network error', type: 'error' })
    } finally {
      setAutoAlloting(false)
    }
  }

  function buildActions(t) {
    return (
      <TicketActionsMenu
        items={[
          { label: 'Mark as Resolved', icon: <CheckCircle className="w-4 h-4" />, onClick: () => handleResolve(t) },
          ...(t.assigned_to
            ? [{
                label: 'Message Mentor',
                icon: <MessageSquare className="w-4 h-4" />,
                onClick: () => setMsgTarget({ id: t.assigned_to, name: t.assigned_mentor_name || 'Mentor' }),
              }]
            : []),
          { label: 'Message Student', icon: <Users className="w-4 h-4" />, onClick: () => setMsgTarget({ id: t.user_id, name: t.student_name || 'Student' }) },
          { label: 'Delete Ticket', icon: <Trash2 className="w-4 h-4" />, danger: true, onClick: () => setDeleteTarget(t) },
        ]}
      />
    )
  }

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
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-foreground">Support Tickets</h1>
          <p className="text-sm text-muted-foreground">Manage student support requests</p>
        </div>
        <Button size="sm" onClick={handleAutoAllot} disabled={autoAlloting}>
          {autoAlloting ? <Loader2 className="w-4 h-4 mr-1 animate-spin" /> : <Zap className="w-4 h-4 mr-1" />}
          Auto-Allot
        </Button>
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
        ) : tickets.map(t => <TicketCard key={t.id} t={t} actions={buildActions(t)} />)}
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
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Assigned Mentor</th>
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Priority</th>
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Status</th>
                  <th className="text-right py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Actions</th>
                </tr>
              </thead>
              <tbody>
                {tickets.map(t => <TicketTableRow key={t.id} t={t} actions={buildActions(t)} />)}
                {tickets.length === 0 && (
                  <tr>
                    <td colSpan={7} className="py-12 text-center text-muted-foreground">No support tickets found</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      <MessageUserDialog
        open={!!msgTarget}
        onOpenChange={(o) => !o && setMsgTarget(null)}
        receiverId={msgTarget?.id}
        receiverName={msgTarget?.name}
      />
      <ConfirmDialog
        open={!!deleteTarget}
        onOpenChange={(o) => !o && setDeleteTarget(null)}
        title="Delete ticket?"
        message={deleteTarget ? `This will permanently delete "${deleteTarget.subject}". This action cannot be undone.` : ''}
        confirmLabel="Delete Ticket"
        onConfirm={handleDelete}
        loading={deleting}
      />
    </div>
  )
}

export default withAdminRoute(AdminTickets)
