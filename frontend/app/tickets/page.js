'use client'
import { withStudentRoute } from '@/lib/protected-route'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Ticket, Loader2, Plus, Pencil, MessageSquare, XCircle } from 'lucide-react'
import AppShell from '@/components/AppShell'
import { useToast } from '@/components/ui/Toast'
import { tickets as ticketsApi } from '@/lib/api'
import TicketActionsMenu from '@/components/TicketActionsMenu'
import MessageUserDialog from '@/components/MessageUserDialog'
import ConfirmDialog from '@/components/ConfirmDialog'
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

function StudentTickets() {
  return <AppShell><StudentTicketsContent /></AppShell>
}

function StudentTicketsContent() {
  const { addToast } = useToast()
  const [tickets, setTickets] = useState([])
  const [loading, setLoading] = useState(true)
  const [showModal, setShowModal] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [form, setForm] = useState({ subject: '', description: '', priority: 'medium', department: '' })

  const [editTicket, setEditTicket] = useState(null)
  const [editForm, setEditForm] = useState({ subject: '', description: '', priority: 'medium', department: '' })
  const [editSaving, setEditSaving] = useState(false)

  const [msgTarget, setMsgTarget] = useState(null)
  const [revokeTarget, setRevokeTarget] = useState(null)
  const [revoking, setRevoking] = useState(false)

  async function loadTickets() {
    try {
      const data = await ticketsApi.myTickets()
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

  function resetForm() {
    setForm({ subject: '', description: '', priority: 'medium', department: '' })
  }

  async function handleSubmit() {
    if (!form.subject.trim() || !form.description.trim()) {
      addToast({ title: 'Missing fields', message: 'Subject and description are required', type: 'error' })
      return
    }
    setSubmitting(true)
    try {
      await ticketsApi.create({
        subject: form.subject.trim(),
        description: form.description.trim(),
        priority: form.priority,
        department: form.department.trim() || null,
      })
      setShowModal(false)
      resetForm()
      addToast({ title: 'Ticket raised', message: 'Your support ticket was submitted. An admin will respond shortly.', type: 'success' })
      await loadTickets()
    } catch (e) {
      addToast({ title: 'Failed to raise ticket', message: e.message || 'Something went wrong', type: 'error' })
    } finally {
      setSubmitting(false)
    }
  }

  function openEdit(t) {
    setEditTicket(t)
    setEditForm({
      subject: t.subject,
      description: t.description,
      priority: t.priority || 'medium',
      department: t.department || '',
    })
  }

  async function handleSaveEdit() {
    if (!editTicket) return
    if (!editForm.subject.trim() || !editForm.description.trim()) {
      addToast({ title: 'Missing fields', message: 'Subject and description are required', type: 'error' })
      return
    }
    setEditSaving(true)
    try {
      await ticketsApi.update(editTicket.id, {
        subject: editForm.subject.trim(),
        description: editForm.description.trim(),
        priority: editForm.priority,
        department: editForm.department.trim() || null,
      })
      setEditTicket(null)
      addToast({ title: 'Ticket updated', message: 'Your ticket was updated successfully.', type: 'success' })
      await loadTickets()
    } catch (e) {
      addToast({ title: 'Failed to update ticket', message: e.message || 'Something went wrong', type: 'error' })
    } finally {
      setEditSaving(false)
    }
  }

  async function handleRevoke() {
    if (!revokeTarget) return
    setRevoking(true)
    try {
      await ticketsApi.remove(revokeTarget.id)
      addToast({ title: 'Ticket revoked', message: 'Your ticket has been revoked.', type: 'success' })
      setRevokeTarget(null)
      await loadTickets()
    } catch (e) {
      addToast({ title: 'Failed to revoke ticket', message: e.message || 'Something went wrong', type: 'error' })
    } finally {
      setRevoking(false)
    }
  }

  const openCount = tickets.filter(t => t.status === 'open' || t.status === 'assigned').length
  const progressCount = tickets.filter(t => t.status === 'in_progress').length
  const resolvedCount = tickets.filter(t => t.status === 'resolved' || t.status === 'closed').length

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-foreground">Support Tickets</h1>
          <p className="text-sm text-muted-foreground">Raise a query or track your existing tickets</p>
        </div>
        <Button size="sm" onClick={() => setShowModal(true)}><Plus className="w-4 h-4 mr-1" /> Raise Ticket</Button>
      </div>

      <Dialog open={showModal} onOpenChange={setShowModal}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Raise a Ticket</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div>
              <label className="text-sm font-medium mb-1 block">Subject</label>
              <Input
                value={form.subject}
                onChange={(e) => setForm({ ...form, subject: e.target.value })}
                placeholder="What is your query about?"
                maxLength={255}
              />
            </div>
            <div>
              <label className="text-sm font-medium mb-1 block">Describe your query</label>
              <Textarea
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                placeholder="Provide details so we can help you faster..."
                rows={4}
              />
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="text-sm font-medium mb-1 block">Priority</label>
                <Select value={form.priority} onValueChange={(v) => setForm({ ...form, priority: v })}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="low">Low</SelectItem>
                    <SelectItem value="medium">Medium</SelectItem>
                    <SelectItem value="high">High</SelectItem>
                    <SelectItem value="urgent">Urgent</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div>
                <label className="text-sm font-medium mb-1 block">Department (optional)</label>
                <Input
                  value={form.department}
                  onChange={(e) => setForm({ ...form, department: e.target.value })}
                  placeholder="e.g. Admissions"
                  maxLength={100}
                />
              </div>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setShowModal(false)}>Cancel</Button>
            <Button onClick={handleSubmit} disabled={submitting}>
              {submitting && <Loader2 className="w-4 h-4 mr-1 animate-spin" />}
              Submit Ticket
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={!!editTicket} onOpenChange={(open) => !open && setEditTicket(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Edit Ticket</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div>
              <label className="text-sm font-medium mb-1 block">Subject</label>
              <Input
                value={editForm.subject}
                onChange={(e) => setEditForm({ ...editForm, subject: e.target.value })}
                maxLength={255}
              />
            </div>
            <div>
              <label className="text-sm font-medium mb-1 block">Describe your query</label>
              <Textarea
                value={editForm.description}
                onChange={(e) => setEditForm({ ...editForm, description: e.target.value })}
                rows={4}
              />
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="text-sm font-medium mb-1 block">Priority</label>
                <Select value={editForm.priority} onValueChange={(v) => setEditForm({ ...editForm, priority: v })}>
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="low">Low</SelectItem>
                    <SelectItem value="medium">Medium</SelectItem>
                    <SelectItem value="high">High</SelectItem>
                    <SelectItem value="urgent">Urgent</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div>
                <label className="text-sm font-medium mb-1 block">Department (optional)</label>
                <Input
                  value={editForm.department}
                  onChange={(e) => setEditForm({ ...editForm, department: e.target.value })}
                  maxLength={100}
                />
              </div>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setEditTicket(null)}>Cancel</Button>
            <Button onClick={handleSaveEdit} disabled={editSaving}>
              {editSaving && <Loader2 className="w-4 h-4 mr-1 animate-spin" />}
              Save Changes
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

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

      {loading ? (
        <div className="flex items-center justify-center py-16">
          <Loader2 className="w-8 h-8 animate-spin text-muted-foreground" />
          <span className="ml-2 text-muted-foreground">Loading your tickets...</span>
        </div>
      ) : tickets.length === 0 ? (
        <Card>
          <CardContent className="py-16 text-center">
            <Ticket className="w-12 h-12 text-muted-foreground/40 mx-auto mb-3" />
            <p className="text-foreground font-medium">No tickets yet</p>
            <p className="text-sm text-muted-foreground mt-1">Raise your first query using the Raise Ticket button.</p>
          </CardContent>
        </Card>
      ) : (
        <Card>
          <CardHeader><CardTitle>My Tickets</CardTitle></CardHeader>
          <CardContent className="p-0">
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border bg-muted/50">
                    <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Subject</th>
                    <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Department</th>
                    <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Mentor</th>
                    <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Priority</th>
                    <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Status</th>
                    <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Created</th>
                    <th className="text-right py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {tickets.map((t) => (
                    <tr key={t.id} className="border-b border-border hover:bg-accent/30 transition-colors">
                      <td className="py-3 px-4">
                        <p className="text-foreground font-medium">{t.subject}</p>
                        <p className="text-xs text-muted-foreground truncate max-w-xs">{t.description}</p>
                      </td>
                      <td className="py-3 px-4 text-muted-foreground">{t.department || 'General'}</td>
                      <td className="py-3 px-4">
                        {t.assigned_mentor_name ? (
                          <span className="text-foreground">{t.assigned_mentor_name}</span>
                        ) : (
                          <span className="text-muted-foreground italic">Unassigned</span>
                        )}
                      </td>
                      <td className="py-3 px-4"><Badge variant={getPriorityBadge(t.priority)}>{t.priority}</Badge></td>
                      <td className="py-3 px-4"><Badge variant={getStatusBadge(t.status)}>{statusLabel(t.status)}</Badge></td>
                      <td className="py-3 px-4 text-muted-foreground">
                        {t.created_at ? formatRelativeTime(t.created_at) : '-'}
                      </td>
                      <td className="py-3 px-4 text-right">
                        <TicketActionsMenu
                          items={[
                            { label: 'Edit Ticket', icon: <Pencil className="w-4 h-4" />, onClick: () => openEdit(t) },
                            ...(t.assigned_to
                              ? [{
                                  label: 'Message Mentor',
                                  icon: <MessageSquare className="w-4 h-4" />,
                                  onClick: () => setMsgTarget({ id: t.assigned_to, name: t.assigned_mentor_name || 'Mentor' }),
                                }]
                              : []),
                            { label: 'Revoke Ticket', icon: <XCircle className="w-4 h-4" />, danger: true, onClick: () => setRevokeTarget(t) },
                          ]}
                        />
                      </td>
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
      <ConfirmDialog
        open={!!revokeTarget}
        onOpenChange={(o) => !o && setRevokeTarget(null)}
        title="Revoke ticket?"
        message={revokeTarget ? `This will permanently remove "${revokeTarget.subject}". This action cannot be undone.` : ''}
        confirmLabel="Revoke Ticket"
        onConfirm={handleRevoke}
        loading={revoking}
      />
    </div>
  )
}

export default withStudentRoute(StudentTickets)
