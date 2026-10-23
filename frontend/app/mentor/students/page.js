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
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">My Students</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">View and manage your assigned students</p>
        </div>
        {students.length > 0 && (
          <Button onClick={() => { setBroadcastModalOpen(true); setBroadcastResult(null); setBroadcastError(null); }}>
            <Megaphone className="w-4 h-4 mr-1" /> Message All ({students.length})
          </Button>
        )}
      </div>

      <div className="relative max-w-sm">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
        <Input placeholder="Search students..." value={search} onChange={e => setSearch(e.target.value)} className="pl-9" />
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {filtered.map((s) => (
          <Card key={s.id}>
            <CardContent className="p-6">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="h-10 w-10 rounded-full bg-indigo-100 dark:bg-indigo-900/30 flex items-center justify-center text-indigo-600 dark:text-indigo-400 font-semibold">
                    {(s.full_name || s.name || '?')[0]}
                  </div>
                  <div>
                    <p className="font-medium text-slate-900 dark:text-white">{s.full_name || s.name}</p>
                    <p className="text-xs text-slate-500">{s.email}</p>
                  </div>
                </div>
                <Badge variant={s.status === 'enrolled' ? 'success' : 'warning'}>{s.status || 'active'}</Badge>
              </div>
              <div className="mt-4 flex items-center justify-between text-sm pt-4 border-t border-slate-100 dark:border-slate-800">
                <span className="text-slate-500">{s.department || 'No department'}</span>
                <div className="flex gap-2">
                  <Button variant="outline" size="sm" onClick={() => router.push(`/mentor/students/${s.id}`)}>
                    View
                  </Button>
                  <Button variant="ghost" size="sm" onClick={() => handleRemove(s.id)} className="text-red-500 hover:text-red-600 hover:bg-red-50 dark:hover:bg-red-900/20">
                    <Trash2 className="w-4 h-4 mr-1" /> Remove
                  </Button>
                  <Button variant="outline" size="sm" onClick={() => { setSelectedStudent(s); setMessageModalOpen(true); }}>
                    <MessageCircle className="w-4 h-4 mr-1" /> Message
                  </Button>
                </div>
              </div>
            </CardContent>
          </Card>
        ))}
        {filtered.length === 0 && (
          <div className="col-span-2 text-center py-12 text-slate-500">No students assigned yet</div>
        )}
      </div>

      <Dialog open={messageModalOpen} onOpenChange={setMessageModalOpen}>
        <DialogContent aria-describedby={undefined} className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <MessageCircle className="w-5 h-5 text-indigo-500" />
              Message {selectedStudent?.full_name}
            </DialogTitle>
            <DialogDescription className="sr-only">
              Send a secure message to {selectedStudent?.full_name}
            </DialogDescription>
          </DialogHeader>
          <div className="p-4 bg-slate-50 dark:bg-slate-900 rounded-lg border border-slate-100 dark:border-slate-800 mt-2 mb-4">
            <div className="flex items-center gap-2 text-xs font-medium text-emerald-600 dark:text-emerald-400 mb-2">
              <Lock className="w-3 h-3" />
              End-to-End Encrypted
            </div>
            <p className="text-xs text-slate-500">
              Your messages are secured with end-to-end encryption. No one outside of this chat, not even Saarthi, can read them.
            </p>
          </div>
          <div className="space-y-4">
            <textarea
              className="flex min-h-[120px] w-full rounded-md border border-slate-200 bg-transparent px-3 py-2 text-sm shadow-sm placeholder:text-slate-500 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-indigo-500 disabled:cursor-not-allowed disabled:opacity-50 dark:border-slate-800 dark:placeholder:text-slate-400"
              placeholder="Type your secure message here..."
              value={message}
              onChange={(e) => setMessage(e.target.value)}
            />
          </div>
          {sendError && (
            <p className="text-xs text-red-500 px-1 -mt-2">{sendError}</p>
          )}
          <DialogFooter className="sm:justify-end">
            <Button variant="outline" onClick={() => { setMessageModalOpen(false); setSendError(null) }}>Cancel</Button>
            <Button onClick={handleSendMessage} disabled={sending} className="bg-indigo-600 hover:bg-indigo-700 text-white disabled:opacity-50">
              <Send className="w-4 h-4 mr-2" />
              {sending ? 'Sending...' : 'Send Securely'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={broadcastModalOpen} onOpenChange={(open) => { setBroadcastModalOpen(open); if (!open) setBroadcastResult(null); }}>
        <DialogContent aria-describedby={undefined} className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <Megaphone className="w-5 h-5 text-indigo-500" />
              Message All Students
            </DialogTitle>
            <DialogDescription className="sr-only">
              Send a broadcast message to all {students.length} assigned students
            </DialogDescription>
          </DialogHeader>
          {broadcastResult ? (
            <div className="py-6 text-center">
              <div className="w-12 h-12 rounded-full bg-emerald-100 dark:bg-emerald-900/30 flex items-center justify-center mx-auto mb-3">
                <Send className="w-5 h-5 text-emerald-600 dark:text-emerald-400" />
              </div>
              <p className="font-medium text-slate-900 dark:text-white">Broadcast sent</p>
              <p className="text-xs text-slate-500 mt-1">
                Your message was delivered to {broadcastResult.sent_count || 0} student(s).
              </p>
              <Button className="mt-4" onClick={() => setBroadcastModalOpen(false)}>Done</Button>
            </div>
          ) : (
            <>
              <div className="space-y-4">
                <p className="text-xs text-slate-500">
                  This will send a message to all {students.length} student(s) assigned to you. Each student receives a private copy in their own conversation.
                </p>
                <textarea
                  className="flex min-h-[120px] w-full rounded-md border border-slate-200 bg-transparent px-3 py-2 text-sm shadow-sm placeholder:text-slate-500 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-indigo-500 disabled:cursor-not-allowed disabled:opacity-50 dark:border-slate-800 dark:placeholder:text-slate-400"
                  placeholder="Type your broadcast message here..."
                  value={broadcastMessage}
                  onChange={(e) => setBroadcastMessage(e.target.value)}
                />
              </div>
              {broadcastError && (
                <p className="text-xs text-red-500 px-1 -mt-2">{broadcastError}</p>
              )}
              <DialogFooter className="sm:justify-end">
                <Button variant="outline" onClick={() => { setBroadcastModalOpen(false); setBroadcastError(null) }}>Cancel</Button>
                <Button onClick={handleBroadcast} disabled={broadcasting || !broadcastMessage.trim()} className="bg-indigo-600 hover:bg-indigo-700 text-white disabled:opacity-50">
                  <Send className="w-4 h-4 mr-2" />
                  {broadcasting ? 'Sending...' : `Send to ${students.length} Student(s)`}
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
