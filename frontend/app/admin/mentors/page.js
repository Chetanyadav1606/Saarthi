'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Users, Plus, Loader2, UserPlus } from 'lucide-react'
import AppShell from '@/components/AppShell'
import { withAdminRoute } from '@/lib/protected-route'
import { admin as adminApi } from '@/lib/api'

function AdminMentors() {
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

  async function loadData() {
    try {
      const [mentorsData, studentsData] = await Promise.all([
        adminApi.listMentors(),
        adminApi.listUsers({ role: 'student' }),
      ])
      setMentors(mentorsData)
      setStudents(studentsData)
    } catch (e) { console.error(e) }
  }

  useEffect(() => {
    async function init() {
      await loadData()
      setLoading(false)
    }
    init()
  }, [])

  async function handleAssign() {
    if (assignMode === 'student' && selectedStudent && selectedMentor) {
      setAssigning(true)
      try {
        await adminApi.assignMentor(selectedStudent, selectedMentor)
        setShowModal(false)
        setSelectedStudent('')
        setSelectedMentor('')
        await loadData()
      } catch (e) { console.error(e) } finally {
        setAssigning(false)
      }
    } else if (assignMode === 'bulk' && selectedMentor) {
      setAssigning(true)
      try {
        const unassigned = students.filter(s => !s.mentor_id)
        await Promise.all(unassigned.map(student =>
          adminApi.assignMentor(student.id, selectedMentor).catch(e => console.error(e))
        ))
        setShowModal(false)
        setSelectedMentor('')
        await loadData()
      } catch (e) { console.error(e) } finally {
        setAssigning(false)
      }
    }
  }

  const unassignedCount = students.filter(s => !s.mentor_id).length

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Mentors</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">Manage faculty mentors</p>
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

export default withAdminRoute(AdminMentors)
