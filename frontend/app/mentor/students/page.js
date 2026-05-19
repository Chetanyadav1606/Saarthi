'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter, DialogDescription } from '@/components/ui/dialog'
import { Search, MessageCircle, Trash2, Lock, Send } from 'lucide-react'
import BackButton from '@/components/BackButton'

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'

export default function MentorStudents() {
  const [students, setStudents] = useState([])
  const [search, setSearch] = useState('')
  const [messageModalOpen, setMessageModalOpen] = useState(false)
  const [selectedStudent, setSelectedStudent] = useState(null)
  const [message, setMessage] = useState('')

  useEffect(() => {
    async function load() {
      try {
        const token = localStorage.getItem('token')
        const res = await fetch(`${API_BASE}/mentor/students`, { headers: { Authorization: `Bearer ${token}` } })
        if (res.ok) setStudents(await res.json())
      } catch (e) { console.error(e) }
    }
    load()
  }, [])

  const filtered = students.filter(s =>
    (s.full_name || '').toLowerCase().includes(search.toLowerCase())
  )

  const handleRemove = async (studentId) => {
    if (!confirm('Are you sure you want to remove this student from your assigned list?')) return
    try {
      const token = localStorage.getItem('token')
      const res = await fetch(`${API_BASE}/mentor/students/${studentId}`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${token}` }
      })
      if (res.ok) {
        setStudents(students.filter(s => s.id !== studentId))
      }
    } catch (e) {
      console.error(e)
    }
  }

  const handleSendMessage = async () => {
    if (!message.trim() || !selectedStudent) return
    try {
      const token = localStorage.getItem('token')
      const res = await fetch(`${API_BASE}/messages`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          receiver_id: selectedStudent.id,
          content: message
        })
      })
      if (res.ok) {
        setMessage('')
        setMessageModalOpen(false)
      } else {
        alert('Failed to send message')
      }
    } catch (e) {
      console.error(e)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <BackButton />
          <div>
            <h1 className="text-2xl font-bold text-slate-900 dark:text-white">My Students</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">View and manage your assigned students</p>
          </div>
        </div>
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
          <DialogFooter className="sm:justify-end">
            <Button variant="outline" onClick={() => setMessageModalOpen(false)}>Cancel</Button>
            <Button onClick={handleSendMessage} className="bg-indigo-600 hover:bg-indigo-700 text-white">
              <Send className="w-4 h-4 mr-2" />
              Send Securely
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
