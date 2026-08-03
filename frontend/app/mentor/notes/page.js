'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { FileText, Plus, Loader2 } from 'lucide-react'
import AppShell from '@/components/AppShell'
import BackButton from '@/components/BackButton'

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'

export default function MentorNotes() {
  const [notes, setNotes] = useState([])
  const [students, setStudents] = useState([])
  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(true)
  const [showModal, setShowModal] = useState(false)
  const [selectedStudent, setSelectedStudent] = useState('')
  const [noteContent, setNoteContent] = useState('')
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    async function load() {
      try {
        const token = localStorage.getItem('token')
        const headers = { Authorization: `Bearer ${token}` }
        const [notesRes, studentsRes, statsRes] = await Promise.all([
          fetch(`${API_BASE}/mentor/notes`, { headers }),
          fetch(`${API_BASE}/mentor/students`, { headers }),
          fetch(`${API_BASE}/mentor/stats`, { headers }),
        ])
        if (notesRes.ok) setNotes(await notesRes.json())
        if (studentsRes.ok) setStudents(await studentsRes.json())
        if (statsRes.ok) setStats(await statsRes.json())
      } catch (e) {
        console.error('Failed to load data', e)
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [])

  async function handleAddNote() {
    if (!selectedStudent || !noteContent.trim()) return
    setSubmitting(true)
    try {
      const token = localStorage.getItem('token')
      const res = await fetch(`${API_BASE}/mentor/students/${selectedStudent}/notes`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
        body: JSON.stringify(noteContent),
      })
      if (res.ok) {
        setNoteContent('')
        setSelectedStudent('')
        setShowModal(false)
        const notesRes = await fetch(`${API_BASE}/mentor/notes`, {
          headers: { Authorization: `Bearer ${token}` },
        })
        if (notesRes.ok) setNotes(await notesRes.json())
      }
    } catch (e) {
      console.error('Failed to add note', e)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AppShell>
      <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <BackButton />
          <div>
            <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Mentoring Notes</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">Track student interactions and progress</p>
          </div>
        </div>
        <Button size="sm" onClick={() => setShowModal(true)}><Plus className="w-4 h-4 mr-1" /> Add Note</Button>
      </div>

      <Dialog open={showModal} onOpenChange={setShowModal}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add Mentor Note</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div>
              <label className="text-sm font-medium mb-1 block">Student</label>
              <Select value={selectedStudent} onValueChange={setSelectedStudent}>
                <SelectTrigger><SelectValue placeholder="Select a student" /></SelectTrigger>
                <SelectContent>
                  {students.map((s) => (
                    <SelectItem key={s.id} value={s.id}>{s.full_name || s.name} ({s.email})</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div>
              <label className="text-sm font-medium mb-1 block">Note</label>
              <Textarea
                value={noteContent}
                onChange={(e) => setNoteContent(e.target.value)}
                placeholder="Write your note about this student..."
                rows={4}
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setShowModal(false)}>Cancel</Button>
            <Button onClick={handleAddNote} disabled={!selectedStudent || !noteContent.trim() || submitting}>
              {submitting && <Loader2 className="w-4 h-4 mr-1 animate-spin" />}
              Save Note
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {loading ? (
        <div className="text-center py-12 text-slate-500">Loading notes...</div>
      ) : notes.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center">
            <FileText className="w-12 h-12 text-slate-300 dark:text-slate-600 mx-auto mb-3" />
            <p className="text-slate-500">No notes yet. Click &quot;Add Note&quot; to get started.</p>
          </CardContent>
        </Card>
      ) : (
          <div className="space-y-3">
            {notes.map((note) => (
              <Card key={note.id}>
                <CardContent className="p-4">
                  <div className="flex items-start justify-between">
                    <div className="flex items-start gap-3">
                      <FileText className="w-5 h-5 text-indigo-600 dark:text-indigo-400 mt-0.5" />
                      <div>
                        <p className="font-medium text-slate-900 dark:text-white">{note.student_name}</p>
                        <p className="text-xs text-slate-400">{note.student_email}</p>
                        <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">{note.content}</p>
                      </div>
                    </div>
                    <span className="text-xs text-slate-400">{note.created_at?.slice(0, 10)}</span>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  )
}
