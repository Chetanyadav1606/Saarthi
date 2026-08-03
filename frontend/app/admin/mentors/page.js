'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Users, Plus, Loader2, UserPlus } from 'lucide-react'
import BackButton from '@/components/BackButton'
import AppShell from '@/components/AppShell'

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'

export default function AdminMentors() {
  return <AppShell><AdminMentorsContent /></AppShell>
}

function AdminMentorsContent() {
  const [mentors, setMentors] = useState([])
  const [students, setStudents] = useState([])
  const [loading, setLoading] = useState(true)
  const [showModal, setShowModal] = useState(false)
  const [selectedStudent, setSelectedStudent] = useState('')
  const [selectedMentor, setSelectedMentor] = useState('')
  const [assigning, setAssigning] = useState(false)
  const [assignMode, setAssignMode] = useState('student')

  useEffect(() => {
    async function load() {
      try {
        const token = localStorage.getItem('token')
        const headers = { Authorization: `Bearer ${token}` }
        const [mentorsRes, studentsRes] = await Promise.all([
          fetch(`${API_BASE}/admin/mentors`, { headers }),
          fetch(`${API_BASE}/admin/users?role=student`, { headers }),
        ])
        if (mentorsRes.ok) setMentors(await mentorsRes.json())
        if (studentsRes.ok) setStudents(await studentsRes.json())
      } catch (e) { console.error(e) } finally {
        setLoading(false)
      }
    }
    load()
  }, [])

  async function handleAssign() {
    if (assignMode === 'student' && selectedStudent && selectedMentor) {
      setAssigning(true)
      try {
        const token = localStorage.getItem('token')
        const res = await fetch(`${API_BASE}/admin/users/${selectedStudent}/assign-mentor?mentor_id=${selectedMentor}`, {
          method: 'POST',
          headers: { Authorization: `Bearer ${token}` },
        })
        if (res.ok) {
          setShowModal(false)
          setSelectedStudent('')
          setSelectedMentor('')
          const [mentorsRes, studentsRes] = await Promise.all([
            fetch(`${API_BASE}/admin/mentors`, { headers: { Authorization: `Bearer ${token}` } }),
            fetch(`${API_BASE}/admin/users?role=student`, { headers: { Authorization: `Bearer ${token}` } }),
          ])
          if (mentorsRes.ok) setMentors(await mentorsRes.json())
          if (studentsRes.ok) setStudents(await studentsRes.json())
        }
      } catch (e) { console.error(e) } finally {
        setAssigning(false)
      }
    } else if (assignMode === 'bulk' && selectedMentor) {
      setAssigning(true)
      try {
        const token = localStorage.getItem('token')
        const unassigned = students.filter(s => !s.mentor_id)
        let success = 0
        for (const student of unassigned) {
          const res = await fetch(`${API_BASE}/admin/users/${student.id}/assign-mentor?mentor_id=${selectedMentor}`, {
            method: 'POST',
            headers: { Authorization: `Bearer ${token}` },
          })
          if (res.ok) success++
        }
        setShowModal(false)
        setSelectedMentor('')
        const [mentorsRes, studentsRes] = await Promise.all([
          fetch(`${API_BASE}/admin/mentors`, { headers: { Authorization: `Bearer ${token}` } }),
          fetch(`${API_BASE}/admin/users?role=student`, { headers: { Authorization: `Bearer ${token}` } }),
        ])
        if (mentorsRes.ok) setMentors(await mentorsRes.json())
        if (studentsRes.ok) setStudents(await studentsRes.json())
      } catch (e) { console.error(e) } finally {
        setAssigning(false)
      }
    }
  }

  const unassignedCount = students.filter(s => !s.mentor_id).length

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <BackButton />
          <div>
            <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Mentors</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">Manage faculty mentors</p>
          </div>
        </div>
        <Button size="sm" onClick={() => setShowModal(true)}><Plus className="w-4 h-4 mr-1" /> Assign Mentor</Button>
      </div>

      <Dialog open={showModal} onOpenChange={setShowModal}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Assign Mentor</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div>
              <label className="text-sm font-medium mb-1 block">Assignment Mode</label>
              <Select value={assignMode} onValueChange={(v) => { setAssignMode(v); setSelectedStudent(''); }}>
                <SelectTrigger><SelectValue placeholder="Select mode" /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="student">Assign to single student</SelectItem>
                  <SelectItem value="bulk">Assign all unassigned ({unassignedCount})</SelectItem>
                </SelectContent>
              </Select>
            </div>
            {assignMode === 'student' && (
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
            )}
            <div>
              <label className="text-sm font-medium mb-1 block">Mentor</label>
              <Select value={selectedMentor} onValueChange={setSelectedMentor}>
                <SelectTrigger><SelectValue placeholder="Select a mentor" /></SelectTrigger>
                <SelectContent>
                  {mentors.map((m) => (
                    <SelectItem key={m.id} value={m.id}>{m.full_name || m.name} ({m.email})</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setShowModal(false)}>Cancel</Button>
            <Button onClick={handleAssign} disabled={assignMode === 'student' ? (!selectedStudent || !selectedMentor) : !selectedMentor || assigning}>
              {assigning && <Loader2 className="w-4 h-4 mr-1 animate-spin" />}
              <UserPlus className="w-4 h-4 mr-1" />
              Assign
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {mentors.map((m) => (
          <Card key={m.id}>
            <CardContent className="p-6">
              <div className="flex items-center gap-4">
                <div className="h-12 w-12 rounded-full bg-indigo-100 dark:bg-indigo-900/30 flex items-center justify-center text-indigo-600 dark:text-indigo-400 font-bold text-lg">
                  {(m.full_name || m.name || '?')[0]}
                </div>
                <div>
                  <p className="font-medium text-slate-900 dark:text-white">{m.full_name || m.name}</p>
                  <p className="text-xs text-slate-500 dark:text-slate-400">{m.email}</p>
                  {m.department && <Badge variant="secondary" className="mt-1 text-[10px]">{m.department}</Badge>}
                </div>
              </div>
              <div className="mt-4 pt-4 border-t border-slate-100 dark:border-slate-800">
                <div className="flex items-center justify-between text-sm">
                  <span className="text-slate-500">Students</span>
                  <span className="font-semibold text-slate-900 dark:text-white">{m.student_count || 0}</span>
                </div>
              </div>
            </CardContent>
          </Card>
        ))}
        {mentors.length === 0 && !loading && (
          <div className="col-span-full text-center py-12">
            <Users className="w-12 h-12 text-slate-300 dark:text-slate-600 mx-auto mb-3" />
            <p className="text-slate-500">No mentors found</p>
          </div>
        )}
        {loading && (
          <div className="col-span-full text-center py-12 text-slate-500">Loading mentors...</div>
        )}
      </div>
    </div>
  )
}
