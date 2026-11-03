'use client'

import { useState, useEffect, Suspense } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import { Card, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter, DialogDescription } from '@/components/ui/dialog'
import { Search, MessageCircle, Trash2, Lock, Send, Megaphone } from 'lucide-react'
import AppShell from '@/components/AppShell'
import { api, messages as messagesApi } from '@/lib/api'
import { withMentorRoute } from '@/lib/protected-route'

function MentorStudents() {
  return (
    <AppShell>
      <Suspense fallback={<div className="p-8 text-center text-sm text-muted-foreground">Loading assigned students...</div>}>
        <MentorStudentsContent />
      </Suspense>
    </AppShell>
  )
}

function MentorStudentsContent() {
  const router = useRouter()
  const searchParams = useSearchParams()
  const [students, setStudents] = useState([])
  const [stats, setStats] = useState(null)
  const [search, setSearch] = useState('')
  const [messageModalOpen, setMessageModalOpen] = useState(false)
  const [selectedStudent, setSelectedStudent] = useState(null)
  const [message, setMessage] = useState('')
  const [broadcastModalOpen, setBroadcastModalOpen] = useState(false)
  const [broadcastMessage, setBroadcastMessage] = useState('')
  const [broadcastError, setBroadcastError] = useState(null)
  const [broadcasting, setBroadcasting] = useState(false)
  const [broadcastResult, setBroadcastResult] = useState(null)

  useEffect(() => {
    async function load() {
      try {
        const data = await api.get('/mentor/students')
        setStudents(data || [])
        const stats = await api.get('/mentor/stats')
        setStats(stats || {})
      } catch (e) { console.error(e) }
    }
    load()
  }, [])

  const statusFilter = searchParams.get('status')

  const filtered = students.filter(s => {
    const matchesSearch = (s.full_name || '').toLowerCase().includes(search.toLowerCase())
    const matchesStatus = statusFilter ? s.status === statusFilter : true
    return matchesSearch && matchesStatus
  })

  const handleRemove = async (studentId) => {
    if (!confirm('Are you sure you want to remove this student from your assigned list?')) return
    try {
      await api.delete(`/mentor/students/${studentId}`)
      setStudents(students.filter(s => s.id !== studentId))
    } catch (e) {
      console.error(e)
    }
  }

  const [sendError, setSendError] = useState(null)
  const [sending, setSending] = useState(false)

  const handleSendMessage = async () => {
    if (!message.trim() || !selectedStudent || sending) return
    setSending(true)
    setSendError(null)
    try {
      await messagesApi.send(selectedStudent.id, message)
      setMessage('')
      setMessageModalOpen(false)
    } catch (e) {
      console.error(e)
      setSendError(e.message || 'Failed to send message')
    } finally {
      setSending(false)
    }
  }

  const handleBroadcast = async () => {
    if (!broadcastMessage.trim() || broadcasting || students.length === 0) return
    setBroadcasting(true)
    setBroadcastError(null)
    setBroadcastResult(null)
    try {
      const res = await messagesApi.sendBatch(broadcastMessage)
      setBroadcastResult(res)
      setBroadcastMessage('')
    } catch (e) {
      console.error(e)
      setBroadcastError(e.message || 'Failed to send broadcast')
    } finally {
      setBroadcasting(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-border/60">
        <div>
          <h1 className="text-2xl sm:text-3xl font-display font-bold tracking-tight text-foreground">Mentee Candidate Directory</h1>
          <p className="text-sm text-muted-foreground font-sans">Cohort roster, academic pre-scrutiny, and direct candidate communications</p>
        </div>
        {students.length > 0 && (
          <Button onClick={() => { setBroadcastModalOpen(true); setBroadcastResult(null); setBroadcastError(null); }} className="gap-1.5 h-9 text-xs font-semibold">
            <Megaphone className="w-3.5 h-3.5" /> Broadcast to Cohort ({students.length})
          </Button>
        )}
      </div>

      <div className="relative max-w-sm">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
        <Input placeholder="Search candidate by name or email..." value={search} onChange={e => setSearch(e.target.value)} className="pl-9 text-xs rounded-xl" />
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {filtered.map((s) => (
          <Card key={s.id} className="border-border shadow-xs hover:border-primary/40 hover:bg-accent/20 transition-all">
            <CardContent className="p-5">
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-3 min-w-0">
                  <div className="h-10 w-10 rounded-xl bg-primary/10 border border-primary/20 flex items-center justify-center text-primary font-mono text-xs font-bold flex-shrink-0">
                    {(s.full_name || s.name || '?')[0].toUpperCase()}
                  </div>
                  <div className="min-w-0">
                    <p className="text-xs font-semibold text-foreground truncate">{s.full_name || s.name}</p>
                    <p className="text-[11px] text-muted-foreground truncate">{s.email}</p>
                  </div>
                </div>
                <Badge variant={s.status === 'enrolled' ? 'success' : 'warning'} className="text-[10px] capitalize flex-shrink-0">
                  {s.status || 'active'}
                </Badge>
              </div>
              <div className="mt-4 flex items-center justify-between text-xs pt-3.5 border-t border-border/50">
                <span className="text-[11px] text-muted-foreground font-medium truncate max-w-[140px]">{s.department || 'CAP Candidate'}</span>
                <div className="flex gap-1.5 flex-wrap">
                  <Button variant="outline" size="sm" onClick={() => router.push(`/mentor/students/${s.id}`)} className="h-8 text-xs font-semibold">
                    Scrutinize
                  </Button>
                  <Button variant="outline" size="sm" onClick={() => { setSelectedStudent(s); setMessageModalOpen(true); }} className="h-8 text-xs font-semibold">
                    <MessageCircle className="w-3.5 h-3.5 mr-1" /> Message
                  </Button>
                  <Button variant="ghost" size="sm" onClick={() => handleRemove(s.id)} className="h-8 text-xs text-destructive hover:bg-destructive/10">
                    <Trash2 className="w-3.5 h-3.5" />
                  </Button>
                </div>
              </div>
            </CardContent>
          </Card>
        ))}
        {filtered.length === 0 && (
          <div className="col-span-2 text-center py-12 text-muted-foreground text-xs">No mentee candidates match the current query</div>
        )}
      </div>

      {/* Direct Encrypted Message Modal */}
      <Dialog open={messageModalOpen} onOpenChange={setMessageModalOpen}>
        <DialogContent aria-describedby={undefined} className="sm:max-w-md border-border shadow-lg">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2 text-base font-display font-semibold">
              <MessageCircle className="w-4 h-4 text-primary" />
              Direct Message: {selectedStudent?.full_name}
            </DialogTitle>
            <DialogDescription className="sr-only">
              Send a secure message to {selectedStudent?.full_name}
            </DialogDescription>
          </DialogHeader>
          <div className="p-3.5 bg-muted/40 rounded-xl border border-border/50 mt-1 mb-3">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-emerald-600 dark:text-emerald-400 mb-1">
              <Lock className="w-3.5 h-3.5" />
              Authenticated Channel
            </div>
            <p className="text-[11px] text-muted-foreground leading-relaxed">
              Official institutional advisory message delivered directly to the candidate&apos;s notification stream and inbox.
            </p>
          </div>
          <div className="space-y-3">
            <textarea
              className="flex min-h-[110px] w-full rounded-xl border border-input bg-background px-3 py-2 text-xs shadow-2xs placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/30 disabled:cursor-not-allowed disabled:opacity-50 transition-all resize-none"
              placeholder="Enter mentorship advisory or scrutiny inquiry..."
              value={message}
              onChange={(e) => setMessage(e.target.value)}
            />
          </div>
          {sendError && (
            <p className="text-xs text-destructive px-1">{sendError}</p>
          )}
          <DialogFooter className="sm:justify-end gap-2 pt-2">
            <Button variant="outline" size="sm" onClick={() => { setMessageModalOpen(false); setSendError(null) }} className="h-9 text-xs">
              Cancel
            </Button>
            <Button onClick={handleSendMessage} disabled={sending || !message.trim()} size="sm" className="h-9 text-xs font-semibold gap-1.5">
              <Send className="w-3.5 h-3.5" />
              {sending ? 'Dispatching...' : 'Dispatch Message'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Cohort Broadcast Modal */}
      <Dialog open={broadcastModalOpen} onOpenChange={(open) => { setBroadcastModalOpen(open); if (!open) setBroadcastResult(null); }}>
        <DialogContent aria-describedby={undefined} className="sm:max-w-md border-border shadow-lg">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2 text-base font-display font-semibold">
              <Megaphone className="w-4 h-4 text-primary" />
              Cohort Broadcast Dispatch
            </DialogTitle>
            <DialogDescription className="sr-only">
              Send a broadcast message to all {students.length} assigned students
            </DialogDescription>
          </DialogHeader>
          {broadcastResult ? (
            <div className="py-6 text-center">
              <div className="w-12 h-12 rounded-full bg-emerald-500/10 flex items-center justify-center mx-auto mb-3">
                <Send className="w-5 h-5 text-emerald-600 dark:text-emerald-400" />
              </div>
              <p className="text-sm font-semibold text-foreground">Cohort Broadcast Dispatched</p>
              <p className="text-xs text-muted-foreground mt-1">
                Your circular was delivered to {broadcastResult.sent_count || students.length} candidate dossier stream(s).
              </p>
              <Button className="mt-4 h-9 text-xs font-semibold" onClick={() => setBroadcastModalOpen(false)}>Done</Button>
            </div>
          ) : (
            <>
              <div className="space-y-3">
                <p className="text-xs text-muted-foreground leading-relaxed">
                  Broadcasts an official guidance advisory to all <span className="font-semibold text-foreground">{students.length} candidates</span> allocated to your scrutiny desk.
                </p>
                <textarea
                  className="flex min-h-[110px] w-full rounded-xl border border-input bg-background px-3 py-2 text-xs shadow-2xs placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/30 disabled:cursor-not-allowed disabled:opacity-50 transition-all resize-none"
                  placeholder="Enter deadline announcement, document guidance notice, or cohort update..."
                  value={broadcastMessage}
                  onChange={(e) => setBroadcastMessage(e.target.value)}
                />
              </div>
              {broadcastError && (
                <p className="text-xs text-destructive px-1">{broadcastError}</p>
              )}
              <DialogFooter className="sm:justify-end gap-2 pt-2">
                <Button variant="outline" size="sm" onClick={() => { setBroadcastModalOpen(false); setBroadcastError(null) }} className="h-9 text-xs">
                  Cancel
                </Button>
                <Button onClick={handleBroadcast} disabled={broadcasting || !broadcastMessage.trim()} size="sm" className="h-9 text-xs font-semibold gap-1.5">
                  <Send className="w-3.5 h-3.5" />
                  {broadcasting ? 'Broadcasting...' : `Send to ${students.length} Candidates`}
                </Button>
              </DialogFooter>
            </>
          )}
        </DialogContent>
      </Dialog>
    </div>
  )
}

export default withMentorRoute(MentorStudents)
